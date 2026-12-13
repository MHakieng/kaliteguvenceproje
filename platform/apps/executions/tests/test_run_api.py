from unittest.mock import patch
from uuid import UUID

import pytest
from apps.executions.models import ExecutionState, RunStep
from apps.executions.models import TestRun as Run
from apps.policies.models import LifecyclePolicy
from apps.policies.services.snapshot import create_revision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.catalog import load_catalog, read_catalog
from apps.scenarios.services.snapshot import create_revision as create_scenario_revision
from apps.targets.models import TargetCapabilitySnapshot
from apps.targets.models import TestTarget as Target
from django.utils import timezone
from rest_framework.test import APIClient

RUNS = "/api/v1/runs/"
pytestmark = pytest.mark.django_db


@pytest.fixture
def setup_run(django_user_model, monkeypatch):
    monkeypatch.setenv("SUT_SECONDARY_PORT", "8002")
    monkeypatch.setenv("SUT_REFERENCE_PORT", "8001")
    monkeypatch.setenv("G030_TEST_TOKEN", "private-synthetic-token")
    owner = django_user_model.objects.create_user(username="run-owner")
    client = APIClient()
    client.force_login(owner)
    load_catalog()
    target = Target.objects.create(
        owner=owner, name="Secondary", kind="SECONDARY", mode="BLACK_BOX",
        base_url="http://127.0.0.1:8002", adapter_key="secondary", auth_env_key="",
        last_health_status=Target.Health.HEALTHY, last_health_at=timezone.now(),
    )
    TargetCapabilitySnapshot.objects.create(
        target=target, capabilities_json={"capabilities": ["CREATE", "READ", "DELETE"]},
        source=TargetCapabilitySnapshot.Source.MANUAL, is_valid=True,
    )
    definition = next(entry["definition"] for entry in read_catalog() if entry["definition"]["code"] == "T16")
    policy = LifecyclePolicy.objects.create(name="Lifecycle", created_by=owner)
    revision = create_revision(policy.pk, definition["policy"])
    return client, owner, target, revision


def _body(target, revision, **kwargs):
    return {"target_id": str(target.pk), "scenario_code": "T16", "policy_revision_id": revision.pk, "seed": 42} | kwargs


def test_start_queues_frozen_run_and_steps_without_executing(setup_run):
    client, owner, target, revision = setup_run
    scenario = Scenario.objects.get(code="T16")
    original_id = scenario.active_revision_id
    original_definition = scenario.active_revision.definition_json
    with patch("common.http.LocalHTTPClient.request", side_effect=AssertionError("Unexpected target HTTP request")):
        response = client.post(RUNS, _body(target, revision), format="json")
    assert response.status_code == 202
    run_id = UUID(response.json()["run_id"])
    assert response.json() == {
        "run_id": str(run_id), "execution_state": "QUEUED", "status_url": f"{RUNS}{run_id}/status/",
    }
    run = Run.objects.get(pk=run_id)
    assert run.requested_by == owner and run.execution_state == ExecutionState.QUEUED
    assert run.test_outcome is None and run.started_at is None and not hasattr(run, "lease")
    assert run.requested_seed == 42 and run.policy_revision_id == revision.pk
    assert run.scenario_revision_id == original_id
    assert run.policy_snapshot == revision.definition_json and run.scenario_snapshot == original_definition
    assert run.target_snapshot["base_url"] == target.base_url
    steps = list(run.steps.all())
    assert [step.index for step in steps] == list(range(len(original_definition["steps"])))
    assert [step.action for step in steps] == [step["action"] for step in original_definition["steps"]]
    assert all(step.status == RunStep.Status.PENDING and step.started_at is None for step in steps)
    assert steps[3].input_snapshot["alias"] == "u"
    changed = revision.definition_json | {
        "rules": [{"code": "DELETE_PROPAGATION", "enabled": True, "deadline_ms": 999}],
    }
    create_revision(revision.policy_id, changed)
    create_scenario_revision(scenario.pk, original_definition | {"steps": original_definition["steps"][:-1]})
    Target.objects.filter(pk=target.pk).update(base_url="http://127.0.0.1:8999")
    run.refresh_from_db()
    assert run.target_snapshot["base_url"] == "http://127.0.0.1:8002"
    assert run.scenario_revision_id == original_id and run.policy_revision_id == revision.pk
    assert run.scenario_snapshot == original_definition and run.policy_snapshot == revision.definition_json


def test_authentication_csrf_and_resource_ownership(setup_run, django_user_model):
    client, owner, target, revision = setup_run
    body = _body(target, revision)
    assert APIClient().post(RUNS, body, format="json").status_code == 403
    strict = APIClient(enforce_csrf_checks=True)
    strict.force_login(owner)
    assert strict.post(RUNS, body, format="json").status_code == 403
    other = django_user_model.objects.create_user(username="other")
    other_policy = LifecyclePolicy.objects.create(name="Other policy", created_by=other)
    other_revision = create_revision(other_policy.pk, revision.definition_json)
    assert client.post(RUNS, _body(target, other_revision), format="json").status_code == 404
    foreign = APIClient()
    foreign.force_login(other)
    assert foreign.post(RUNS, _body(target, other_revision), format="json").status_code == 404
    assert not Run.objects.exists()


@pytest.mark.parametrize("fields", [
    {"target_id": "bad-uuid"}, {"policy_revision_id": 0}, {"scenario_code": "T17"},
    {"seed": 2**63}, {"variant": "unknown"}, {"request_token": "unexpected"},
])
def test_invalid_parameters_create_no_initial_records(setup_run, fields):
    client, _, target, revision = setup_run
    response = client.post(RUNS, _body(target, revision, **fields), format="json")
    assert response.status_code == 400 and response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert not Run.objects.exists() and not RunStep.objects.exists()


def test_rejects_incompatible_policy_target_and_stale_capabilities(setup_run):
    client, _, target, revision = setup_run
    wrong_policy = create_revision(revision.policy_id, revision.definition_json | {
        "rules": [{"code": "NO_STALE_OVERWRITE", "enabled": True}],
    })
    assert client.post(RUNS, _body(target, wrong_policy), format="json").status_code == 400
    response = client.post(RUNS, _body(target, revision, scenario_code="T08"), format="json")
    # The T16 policy cannot evaluate the T08 rule even before capability negotiation.
    assert response.status_code == 400
    t08 = next(entry["definition"] for entry in read_catalog() if entry["definition"]["code"] == "T08")
    t08_policy = create_revision(revision.policy_id, t08["policy"])
    skipped = client.post(RUNS, _body(target, t08_policy, scenario_code="T08"), format="json")
    assert skipped.status_code == 422 and skipped.json()["error"]["code"] == "SKIPPED_UNSUPPORTED_CAPABILITY"
    assert "EVENT_HOLD" in skipped.json()["error"]["details"]["missing_capabilities"]
    Target.objects.filter(pk=target.pk).update(last_health_at=timezone.now() + timezone.timedelta(seconds=1))
    stale = client.post(RUNS, _body(target, revision), format="json")
    assert stale.status_code == 503 and stale.json()["error"]["code"] == "TARGET_CAPABILITIES_UNAVAILABLE"
    assert not Run.objects.exists()


def test_t08_fixture_is_frozen_with_token_reference_only(setup_run):
    client, owner, _, revision = setup_run
    scenario = Scenario.objects.get(code="T08")
    t08_policy = create_revision(revision.policy_id, scenario.active_revision.definition_json["policy"])
    target = Target.objects.create(
        owner=owner, name="Reference", kind="REFERENCE", mode="INSTRUMENTED", base_url="http://127.0.0.1:8001",
        adapter_key="reference", auth_env_key="G030_TEST_TOKEN",
        last_health_status=Target.Health.HEALTHY, last_health_at=timezone.now(),
    )
    TargetCapabilitySnapshot.objects.create(
        target=target, capabilities_json={"capabilities": scenario.active_revision.definition_json["requires"]},
        source=TargetCapabilitySnapshot.Source.DISCOVERED, is_valid=True,
    )
    response = client.post(
        RUNS, _body(target, t08_policy, scenario_code="T08", variant="faulty_stale_update"), format="json",
    )
    assert response.status_code == 202
    run = Run.objects.get(pk=response.json()["run_id"])
    assert run.variant == "faulty"
    dispatch = run.steps.get(action="DISPATCH", input_snapshot__fixture__isnull=False)
    assert dispatch.input_snapshot["fixture"] == "stale_update_after_delete"
    assert run.target_snapshot["auth_env_key"] == "G030_TEST_TOKEN"
    assert "private-synthetic-token" not in str(run.target_snapshot)


def test_step_creation_failure_rolls_back_the_run(setup_run):
    client, _, target, revision = setup_run
    with (
        patch("apps.executions.services.run_service.RunStep.objects.bulk_create", side_effect=RuntimeError("step write")),
        pytest.raises(RuntimeError, match="step write"),
    ):
        client.post(RUNS, _body(target, revision), format="json")
    assert not Run.objects.exists() and not RunStep.objects.exists()


def test_cancel_and_status_are_owner_scoped_and_queued_cancel_is_repeatable(setup_run, django_user_model):
    client, _, target, revision = setup_run
    queued = client.post(RUNS, _body(target, revision), format="json").json()
    url = f"{RUNS}{queued['run_id']}/cancel/"
    assert APIClient().post(url).status_code == 403
    other = APIClient()
    other.force_login(django_user_model.objects.create_user(username="other-canceller"))
    assert other.post(url).status_code == 404
    assert other.get(queued["status_url"]).status_code == 404
    assert client.post(f"{RUNS}not-a-uuid/cancel/").status_code == 404
    cancelled = client.post(url)
    assert cancelled.status_code == 200 and cancelled.json()["execution_state"] == "CANCELLED"
    assert cancelled.json()["cleanup_state"] == "SKIPPED"
    assert client.post(url).json() == cancelled.json() == client.get(queued["status_url"]).json()
    assert set(RunStep.objects.values_list("status", flat=True)) == {"CANCELLED"}


def test_cleanup_failure_blocks_new_runs_on_same_origin(setup_run):
    client, owner, target, revision = setup_run
    queued = client.post(RUNS, _body(target, revision), format="json").json()
    Run.objects.filter(pk=queued["run_id"]).update(
        execution_state=ExecutionState.ERROR, cleanup_state="FAILED", cleanup_result={"reason": "CLEANUP_UNVERIFIED"},
    )
    alias = Target.objects.create(
        owner=owner, name="Same origin", kind=target.kind, mode=target.mode,
        base_url=target.base_url, adapter_key=target.adapter_key,
    )
    for selected in (target, alias):
        blocked = client.post(RUNS, _body(selected, revision), format="json")
        assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "TARGET_CLEANUP_BLOCKED"
    assert Run.objects.count() == 1
