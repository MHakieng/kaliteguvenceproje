import pytest
from common.schemas import VerdictStatus
from django.utils import timezone
from rest_framework.test import APIClient

from apps.evidence.models import ReplayRequest
from apps.evidence.services.replay import ReplayNotReady, queue_replay
from apps.executions.models import CleanupState, ExecutionState, RunStep
from apps.executions.models import TestRun as Run
from apps.executions.services.run_service import queue_run
from apps.policies.models import LifecyclePolicy
from apps.policies.services.snapshot import create_revision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.catalog import load_catalog
from apps.targets.models import TargetCapabilitySnapshot
from apps.targets.models import TestTarget as Target

pytestmark = pytest.mark.django_db


@pytest.fixture
def source_run(django_user_model, monkeypatch):
    monkeypatch.setenv("SUT_REFERENCE_PORT", "8001")
    owner = django_user_model.objects.create_user(username="replay-owner")
    load_catalog()
    scenario = Scenario.objects.get(code="T08")
    target = Target.objects.create(
        owner=owner, name="Replay reference", kind="REFERENCE", mode="INSTRUMENTED",
        base_url="http://127.0.0.1:8001", adapter_key="reference", auth_env_key="G021_TEST_TOKEN",
        last_health_status=Target.Health.HEALTHY, last_health_at=timezone.now(),
    )
    TargetCapabilitySnapshot.objects.create(
        target=target, source=TargetCapabilitySnapshot.Source.DISCOVERED, is_valid=True,
        capabilities_json={"capabilities": scenario.active_revision.definition_json["requires"]},
    )
    policy = LifecyclePolicy.objects.create(created_by=owner, name="Replay lifecycle")
    revision = create_revision(policy.pk, scenario.active_revision.definition_json["policy"])
    source = queue_run(
        requested_by=owner, target_id=target.pk, policy_revision_id=revision.pk,
        scenario_code="T08", variant="faulty", seed=73,
    )
    Run.objects.filter(pk=source.pk).update(
        execution_state=ExecutionState.COMPLETED, test_outcome=VerdictStatus.FAIL,
        cleanup_state=CleanupState.COMPLETED, finished_at=timezone.now(),
    )
    return Run.objects.get(pk=source.pk)


def test_replay_queues_new_run_from_frozen_source_configuration(source_run):
    request = queue_replay(source_run.pk, source_run.requested_by)
    replay = request.new_run

    assert request.status == ReplayRequest.Status.COMPLETED
    assert replay.pk != source_run.pk
    assert replay.execution_state == ExecutionState.QUEUED
    assert replay.requested_by == source_run.requested_by
    assert replay.scenario_revision_id == source_run.scenario_revision_id
    assert replay.policy_revision_id == source_run.policy_revision_id
    assert replay.variant == source_run.variant and replay.requested_seed == source_run.requested_seed
    assert replay.target_snapshot == source_run.target_snapshot
    assert replay.target_capability_snapshot == source_run.target_capability_snapshot
    assert replay.policy_snapshot == source_run.policy_snapshot
    assert replay.scenario_snapshot == source_run.scenario_snapshot
    assert list(replay.steps.values_list("action", "input_snapshot")) == list(source_run.steps.values_list("action", "input_snapshot"))
    assert replay.steps.first().action == "RESET"
    assert replay.steps.filter(status=RunStep.Status.PENDING).count() == replay.steps.count()
    assert not replay.observations.exists()
    assert not replay.rule_evaluations.exists()
    assert not replay.event_traces.exists()


def test_replay_endpoint_is_owner_scoped_and_returns_new_queued_id(source_run, django_user_model):
    client = APIClient()
    client.force_login(source_run.requested_by)

    response = client.post(f"/api/v1/runs/{source_run.pk}/replay/")

    assert response.status_code == 202
    body = response.json()
    assert body["source_run_id"] == str(source_run.pk)
    assert body["run_id"] != str(source_run.pk)
    assert body["execution_state"] == ExecutionState.QUEUED
    assert str(ReplayRequest.objects.get(pk=body["replay_id"]).new_run_id) == body["run_id"]
    other = APIClient()
    other.force_login(django_user_model.objects.create_user(username="replay-other"))
    assert other.post(f"/api/v1/runs/{source_run.pk}/replay/").status_code == 404


def test_replay_refuses_nonterminal_or_dirty_source_runs(source_run):
    Run.objects.filter(pk=source_run.pk).update(execution_state=ExecutionState.RUNNING)
    with pytest.raises(ReplayNotReady, match="terminal"):
        queue_replay(source_run.pk, source_run.requested_by)

    Run.objects.filter(pk=source_run.pk).update(execution_state=ExecutionState.COMPLETED, cleanup_state=CleanupState.FAILED)
    with pytest.raises(ReplayNotReady, match="cleanup"):
        queue_replay(source_run.pk, source_run.requested_by)

    assert ReplayRequest.objects.count() == 0
