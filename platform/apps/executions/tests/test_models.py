from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from apps.executions.models import (
    ExecutionState,
    FaultAction,
    Observation,
    RunLease,
    RunStep,
)
from apps.executions.models import TestRun as Run
from apps.policies.models import LifecyclePolicy
from apps.policies.services.snapshot import create_revision as create_policy_revision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.snapshot import create_revision as create_scenario_revision
from apps.targets.models import TestTarget as Target
from common.schemas import Availability, EntityState, VerdictStatus
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.utils import timezone

pytestmark = pytest.mark.django_db

POLICY = {
    "schema_version": "1.0", "domain": "USER_PROFILE", "components": ["primary"],
    "rules": [{"code": "DELETE_PROPAGATION", "enabled": True, "deadline_ms": 1000}],
}
SCENARIO = {"code": "T16", "steps": [{"action": "CREATE", "alias": "u"}]}


@pytest.fixture
def run(django_user_model):
    owner = django_user_model.objects.create_user(username="run-owner")
    target = Target.objects.create(
        owner=owner, name="Secondary", kind="SECONDARY", mode="BLACK_BOX",
        base_url="http://127.0.0.1:8002", adapter_key="secondary",
    )
    policy = LifecyclePolicy.objects.create(name="Policy", created_by=owner)
    scenario = Scenario.objects.create(code="T16", name="Scenario", priority="P0", required_mode="BLACK_BOX")
    policy_revision = create_policy_revision(policy.pk, POLICY)
    scenario_revision = create_scenario_revision(scenario.pk, SCENARIO)
    return Run.objects.create(
        target=target, policy_revision=policy_revision, scenario_revision=scenario_revision, requested_by=owner,
        mode=target.mode, environment_label=target.environment_label, requested_seed=42, timeout_budget_ms=5000,
        target_snapshot={"base_url": target.base_url, "adapter_key": target.adapter_key},
        target_capability_snapshot={"capabilities": ["CREATE", "READ", "DELETE"]},
        policy_snapshot=policy_revision.definition_json, scenario_snapshot=scenario_revision.definition_json,
    )


def test_run_state_can_change_without_creating_a_product_verdict(run):
    assert isinstance(run.pk, UUID)
    assert run.execution_state == ExecutionState.QUEUED and run.test_outcome is None
    Run.objects.filter(pk=run.pk).update(execution_state=ExecutionState.RUNNING, started_at=timezone.now())
    run.refresh_from_db()
    run.execution_state = ExecutionState.ERROR
    run.finished_at = timezone.now()
    run.terminal_reason = "CONNECTION_ERROR"
    run.save()
    run.refresh_from_db()
    assert run.execution_state == ExecutionState.ERROR and run.test_outcome is None
    with pytest.raises(IntegrityError), transaction.atomic():
        Run.objects.filter(pk=run.pk).update(test_outcome=ExecutionState.ERROR)
    with pytest.raises(IntegrityError), transaction.atomic():
        Run.objects.filter(pk=run.pk).update(execution_state=VerdictStatus.FAIL)


def test_run_keeps_original_revisions_and_target_snapshots(run):
    policy_new = create_policy_revision(run.policy_revision.policy_id, POLICY | {
        "rules": [{"code": "DELETE_PROPAGATION", "enabled": True, "deadline_ms": 2000}],
    })
    scenario_new = create_scenario_revision(run.scenario_revision.scenario_id, SCENARIO | {
        "steps": [*SCENARIO["steps"], {"action": "DELETE", "alias": "u"}],
    })
    Target.objects.filter(pk=run.target_id).update(base_url="http://127.0.0.1:8102")
    run.refresh_from_db()
    assert run.policy_revision_id != policy_new.id and run.scenario_revision_id != scenario_new.id
    assert run.policy_snapshot == POLICY and run.scenario_snapshot == SCENARIO
    assert run.target_snapshot["base_url"] == "http://127.0.0.1:8002"
    with pytest.raises(IntegrityError, match="configuration is immutable"), transaction.atomic():
        Run.objects.filter(pk=run.pk).update(policy_revision=policy_new)
    with pytest.raises(IntegrityError, match="configuration is immutable"), transaction.atomic():
        Run.objects.filter(pk=run.pk).update(target_capability_snapshot={})
    with pytest.raises(ProtectedError):
        run.target.delete()


def test_steps_faults_and_leases_are_linked_and_constrained(run):
    now = timezone.now()
    step = RunStep.objects.create(run=run, index=0, action="OBSERVE", input_snapshot={"component": "search"})
    with pytest.raises(IntegrityError), transaction.atomic():
        RunStep.objects.create(run=run, index=0, action="DELETE")
    fault = FaultAction.objects.create(
        run=run, fault_kind=FaultAction.Kind.TEMPORARY_FAILURE, target_component="search",
        request_json={"delivery_id": str(uuid4())}, ack_json={"accepted": True},
        applied_at=now, status=FaultAction.Status.APPLIED,
    )
    lease = RunLease.objects.create(run=run, worker_id="worker-1", leased_at=now, expires_at=now + timedelta(seconds=30))
    with pytest.raises(IntegrityError), transaction.atomic():
        RunLease.objects.create(run=run, worker_id="worker-2", leased_at=now, expires_at=lease.expires_at)
    with pytest.raises(IntegrityError), transaction.atomic():
        RunLease.objects.filter(pk=lease.pk).update(expires_at=now)
    run.refresh_from_db()
    assert run.steps.get() == step and run.fault_actions.get() == fault and run.lease == lease


def test_observation_preserves_unavailable_and_absent_as_distinct_states(run):
    step = RunStep.objects.create(run=run, index=0, action="OBSERVE")
    fields = {
        "run": run, "entity_ref": "external-member-id", "component": "search",
        "observed_at": timezone.now(), "elapsed_ms": 10,
    }
    unavailable = Observation.objects.create(step=step, availability=Availability.UNAVAILABLE, state=EntityState.UNKNOWN, **fields)
    absent = Observation.objects.create(availability=Availability.AVAILABLE, state=EntityState.ABSENT, **fields)
    assert unavailable.step_id == step.pk and absent.step_id is None
    assert unavailable.entity_version is None and unavailable.state != absent.state
    with pytest.raises(IntegrityError), transaction.atomic():
        Observation.objects.filter(pk=unavailable.pk).update(state=EntityState.ABSENT)
    unavailable.run_id = uuid4()
    with pytest.raises(ValidationError, match="same run"):
        unavailable.clean()
