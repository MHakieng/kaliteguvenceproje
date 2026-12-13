from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
from threading import Barrier
from time import monotonic, sleep
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from apps.executions.management.commands import run_test_worker
from apps.executions.models import (
    ExecutionState,
    FaultAction,
    Observation,
    RunLease,
    RunStep,
)
from apps.executions.models import TestRun as Run
from apps.executions.services.recovery import begin_cleanup, finish_after_cleanup
from apps.executions.services.scheduler import claim_next_run
from apps.policies.models import LifecyclePolicy
from apps.policies.services.snapshot import create_revision as create_policy_revision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.snapshot import create_revision as create_scenario_revision
from apps.targets.models import TestTarget as Target
from common.schemas import Availability, EntityState, VerdictStatus
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.db import IntegrityError, OperationalError, connections, transaction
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
        target_snapshot={
            "base_url": target.base_url, "adapter_key": target.adapter_key,
            "endpoint_paths": {}, "response_mapping": {}, "auth_env_key": "",
        },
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


def _another_run(run):
    queued = Run.objects.create(
        target=run.target, requested_by=run.requested_by, mode=run.mode, environment_label=run.environment_label,
        scenario_revision=run.scenario_revision, policy_revision=run.policy_revision,
        target_snapshot=run.target_snapshot, target_capability_snapshot=run.target_capability_snapshot,
        policy_snapshot=run.policy_snapshot, scenario_snapshot=run.scenario_snapshot, timeout_budget_ms=run.timeout_budget_ms,
    )

    Run.objects.filter(pk=queued.pk).update(created_at=run.created_at + timedelta(seconds=1))
    return queued


@pytest.mark.django_db(transaction=True)
def test_concurrent_claims_cannot_overlap_on_the_same_target(run):
    next_run = _another_run(run)
    start = Barrier(2, timeout=5)

    def claim(worker):
        try:
            start.wait()
            deadline = monotonic() + 5
            while True:
                try:
                    return claim_next_run(worker)[0]
                except OperationalError as exc:
                    # Shared in-memory SQLite can raise SQLITE_LOCKED immediately.
                    if "locked" not in str(exc).lower() or monotonic() >= deadline:
                        raise
                    sleep(0.01)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.map(claim, ("worker-1", "worker-2"))
    assert {item.pk for item in (first, second) if item is not None} == {run.pk}
    assert RunLease.objects.count() == 1
    run.refresh_from_db()
    next_run.refresh_from_db()
    assert run.execution_state == ExecutionState.PREPARING and next_run.execution_state == ExecutionState.QUEUED
    assert not begin_cleanup(run.pk, "different-worker")
    assert begin_cleanup(run.pk, run.lease.worker_id)
    assert finish_after_cleanup(run.pk, run.lease.worker_id, "TEST_ABORT", "SKIPPED", {})
    assert claim_next_run("new-worker")[0].pk == next_run.pk


def test_expired_lease_is_recovered_without_replaying_interrupted_run(run):
    next_run = _another_run(run)
    claimed, recovered = claim_next_run("old-worker")
    assert claimed.pk == run.pk and recovered == 0
    now = timezone.now()
    RunLease.objects.filter(run=run).update(leased_at=now - timedelta(seconds=40), expires_at=now - timedelta(seconds=1))
    assert not begin_cleanup(run.pk, "old-worker")
    claimed, recovered = claim_next_run("replacement")
    run.refresh_from_db()
    assert claimed.pk == next_run.pk and recovered == 1
    assert run.execution_state == ExecutionState.ERROR and run.terminal_reason == "WORKER_LEASE_EXPIRED"
    assert run.test_outcome is None and run.finished_at and not RunLease.objects.filter(run=run).exists()


def test_worker_once_marks_unimplemented_evaluation_without_making_http_requests(run, monkeypatch):
    def unexpected_http(*args, **kwargs):
        pytest.fail("Unsupported plan must not contact the target.")

    monkeypatch.setattr("common.http.LocalHTTPClient.request", unexpected_http)
    RunStep.objects.create(run=run, index=0, action="EVALUATE")
    output = StringIO()
    call_command("run_test_worker", "--once", stdout=output)
    run.refresh_from_db()
    assert f"Run {run.pk}: PREPARING" in output.getvalue()
    assert "ERROR (EVALUATION_NOT_IMPLEMENTED)" in output.getvalue()
    assert run.execution_state == ExecutionState.ERROR and run.test_outcome is None
    assert run.steps.get().status == RunStep.Status.SKIPPED
    assert not RunLease.objects.filter(run=run).exists()


def test_worker_file_lock_excludes_a_second_worker_and_can_be_reopened(monkeypatch, tmp_path):
    database = tmp_path / "worker.sqlite3"
    fake_connection = SimpleNamespace(
        settings_dict={"NAME": database}, creation=SimpleNamespace(is_in_memory_db=lambda value: False),
    )
    monkeypatch.setattr(run_test_worker, "connection", fake_connection)
    with (
        run_test_worker.worker_lock(),
        pytest.raises(CommandError, match="already holds the lock"),
        run_test_worker.worker_lock(),
    ):
        pytest.fail("Second worker acquired the lock.")
    with run_test_worker.worker_lock():
        assert (tmp_path / "worker.sqlite3-worker.lock").exists()


def test_read_timeout_records_unavailable_and_keeps_product_verdict_empty(run, monkeypatch):
    from apps.executions.services.orchestrator import execute_run
    from common.errors import DataJourneyError, ErrorCode
    from common.schemas import EntityId, EntityRef

    class OfflineReader:
        def healthcheck(self):
            pass

        def create_entity(self, payload, correlation_id, *, run_id):
            return EntityRef(EntityId("external-id"))

        def read_entity(self, entity, *, run_id):
            raise DataJourneyError(ErrorCode.TIMEOUT, "private wire details")

    monkeypatch.setattr("apps.executions.services.orchestrator.registry.build", lambda *args: OfflineReader())
    RunStep.objects.create(run=run, index=0, action="CREATE", input_snapshot={"alias": "u"})
    read = RunStep.objects.create(run=run, index=1, action="READ", input_snapshot={"alias": "u"})
    remaining = RunStep.objects.create(run=run, index=2, action="DELETE", input_snapshot={"alias": "u"})

    claimed, _ = claim_next_run("worker")
    execute_run(claimed, "worker")
    run.refresh_from_db()
    read.refresh_from_db()
    remaining.refresh_from_db()
    assert run.execution_state == ExecutionState.ERROR and run.test_outcome is None
    assert run.terminal_reason == read.error_code == "TIMEOUT"
    assert read.status == RunStep.Status.ERROR and remaining.status == RunStep.Status.PENDING
    observation = run.observations.get()
    assert (observation.availability, observation.state) == (Availability.UNAVAILABLE, EntityState.UNKNOWN)
    assert "private wire details" not in str(read.output_snapshot)


@pytest.mark.parametrize("instrumented", [False, True])
def test_worker_skips_fault_when_target_cannot_authorize_it(run, monkeypatch, instrumented):
    from apps.executions.services.orchestrator import execute_run
    from common.adapters.base import CapabilitySet

    calls = []

    class TargetWithoutHooks:
        def healthcheck(self):
            calls.append("health")

        def capabilities(self):
            calls.append("capabilities")
            return CapabilitySet(frozenset())

        def inject_fault(self, *args, **kwargs):
            pytest.fail("Unsupported target must never receive a fault request.")

    if instrumented:
        data = {field.attname: getattr(run, field.attname) for field in Run._meta.concrete_fields if not field.primary_key}
        data["mode"] = "INSTRUMENTED"
        data["target_capability_snapshot"] = {"capabilities": ["EVENT_TRACE", "EVENT_HOLD"]}
        Run.objects.filter(pk=run.pk).update(execution_state=ExecutionState.CANCELLED)
        run = Run.objects.create(**data)
    monkeypatch.setattr(
        "apps.executions.services.orchestrator.registry.build", lambda *args: TargetWithoutHooks(),
    )
    step = RunStep.objects.create(run=run, index=0, action="HOLD_DELIVERY", input_snapshot={"consumer": "search"})
    claimed, _ = claim_next_run("worker")
    execute_run(claimed, "worker")
    run.refresh_from_db()
    step.refresh_from_db()
    assert calls == (["health", "capabilities"] if instrumented else [])
    assert step.status == RunStep.Status.SKIPPED
    assert step.error_code == run.terminal_reason == "SKIPPED_UNSUPPORTED_CAPABILITY"
    assert run.test_outcome is None
    fault = run.fault_actions.get()
    assert fault.status == FaultAction.Status.SKIPPED and fault.ack_json == {}


def test_worker_honors_cancel_after_inflight_create_and_cleans_only_returned_id(run, monkeypatch):
    from apps.executions.services.orchestrator import execute_run
    from apps.executions.services.recovery import request_cancel
    from common.errors import DataJourneyError, ErrorCode
    from common.schemas import EntityId, EntityRef

    deleted = []
    entity = EntityRef(EntityId("owned-by-run"))

    class Secondary:
        def healthcheck(self):
            pass

        def create_entity(self, payload, correlation_id, *, run_id):
            pending = request_cancel(run_id, run.requested_by)
            assert pending.execution_state == ExecutionState.RUNNING
            assert RunLease.objects.filter(run_id=run_id).exists()
            return entity

        def read_entity(self, entity, *, run_id):
            return SimpleNamespace(
                availability=Availability.AVAILABLE,
                state=EntityState.ABSENT if deleted else EntityState.ACTIVE,
            )

        def delete_entity(self, selected, correlation_id, *, run_id):
            deleted.append(selected)
            raise DataJourneyError(ErrorCode.TIMEOUT, "The delete reply was lost.")

    monkeypatch.setattr("apps.executions.services.orchestrator.registry.build", lambda *args: Secondary())
    RunStep.objects.create(run=run, index=0, action="CREATE", input_snapshot={"alias": "u"})
    RunStep.objects.create(run=run, index=1, action="UPDATE", input_snapshot={"alias": "u", "profile": {}})
    claimed, _ = claim_next_run("worker")
    execute_run(claimed, "worker")
    run.refresh_from_db()
    assert run.execution_state == ExecutionState.CANCELLED and run.terminal_reason == "CANCEL_REQUESTED"
    assert run.cleanup_state == "COMPLETED" and deleted == [entity]
    assert list(run.steps.values_list("status", flat=True)) == ["COMPLETED", "CANCELLED"]
    assert not RunLease.objects.filter(run=run).exists()


def test_ambiguous_create_is_not_retried_and_blocks_waiting_runs(run, monkeypatch):
    from apps.executions.services.orchestrator import execute_run
    from common.errors import DataJourneyError, ErrorCode

    create_calls = []

    class Secondary:
        def healthcheck(self):
            pass

        def create_entity(self, payload, correlation_id, *, run_id):
            create_calls.append(run_id)
            raise DataJourneyError(ErrorCode.TIMEOUT, "The create reply was lost.")

    monkeypatch.setattr("apps.executions.services.orchestrator.registry.build", lambda *args: Secondary())
    waiting = _another_run(run)
    RunStep.objects.create(run=run, index=0, action="CREATE", input_snapshot={"alias": "u"})
    claimed, _ = claim_next_run("worker")
    execute_run(claimed, "worker")
    run.refresh_from_db()
    assert create_calls == [str(run.pk)]
    assert run.execution_state == ExecutionState.ERROR and run.terminal_reason == "TIMEOUT"
    assert run.cleanup_state == "FAILED" and run.cleanup_result["unconfirmed_create"]
    assert claim_next_run("worker") == (None, 0)
    waiting.refresh_from_db()
    assert waiting.execution_state == ExecutionState.QUEUED


def test_cleanup_failure_preserves_outcome_and_observations(run):
    observation = Observation.objects.create(
        run=run, entity_ref="synthetic", component="primary", observed_at=timezone.now(),
        elapsed_ms=0, availability=Availability.AVAILABLE, state=EntityState.ACTIVE,
    )
    Run.objects.filter(pk=run.pk).update(test_outcome=VerdictStatus.FAIL)
    claimed, _ = claim_next_run("worker")
    assert begin_cleanup(claimed.pk, "worker")
    assert finish_after_cleanup(claimed.pk, "worker", "", "FAILED", {"reason": "TIMEOUT"})
    run.refresh_from_db()
    assert run.execution_state == ExecutionState.COMPLETED and run.test_outcome == VerdictStatus.FAIL
    assert run.observations.get() == observation and run.cleanup_state == "FAILED"


def test_expired_dirty_run_is_quarantined_and_not_replayed(run):
    waiting = _another_run(run)
    claimed, _ = claim_next_run("old-worker")
    now = timezone.now()
    RunStep.objects.create(run=run, index=0, action="CREATE", started_at=now, status=RunStep.Status.RUNNING)
    RunLease.objects.filter(run=run).update(leased_at=now - timedelta(seconds=40), expires_at=now - timedelta(seconds=1))
    assert claimed.pk == run.pk
    assert claim_next_run("replacement") == (None, 1)
    run.refresh_from_db()
    waiting.refresh_from_db()
    assert run.execution_state == ExecutionState.ERROR and run.cleanup_state == "FAILED"
    assert waiting.execution_state == ExecutionState.QUEUED
    assert not RunLease.objects.filter(run=run).exists()


def test_reference_reset_retries_only_the_scoped_idempotent_operation(run, monkeypatch):
    from apps.executions.services.cleanup import cleanup_run
    from common.errors import DataJourneyError, ErrorCode

    calls = []

    class Reference:
        def read_event_trace(self, run_id):
            return ()

        def reset_fixture(self, run_id):
            calls.append(run_id)
            if len(calls) == 1:
                raise DataJourneyError(ErrorCode.CONNECTION_ERROR, "Lost reset reply.")
            return SimpleNamespace(removed={"primary": 1})

    data = {field.attname: getattr(run, field.attname) for field in Run._meta.concrete_fields if not field.primary_key}
    data["mode"] = "INSTRUMENTED"
    Run.objects.filter(pk=run.pk).update(execution_state=ExecutionState.CANCELLED)
    run = Run.objects.create(**data)
    RunStep.objects.create(run=run, index=0, action="CREATE", started_at=timezone.now())
    monkeypatch.setattr("apps.executions.services.cleanup.registry.build", lambda *args: Reference())
    claim_next_run("worker")
    assert begin_cleanup(run.pk, "worker")
    assert cleanup_run(run, "worker") == ("COMPLETED", {"removed": {"primary": 1}, "event_trace": []})
    assert calls == [str(run.pk), str(run.pk)]
