from functools import partial

from common.adapters.base import SKIPPED_UNSUPPORTED_CAPABILITY, Capability
from common.adapters.mapped import normalize_capabilities
from common.adapters.registry import AdapterConfig
from common.clocks import deadline_ns, deadline_reached, elapsed_ms, monotonic_now_ns
from common.errors import DataJourneyError, ErrorCode
from common.http import LocalHTTPClient
from common.schemas import CorrelationId, RunId
from django.db import DatabaseError, transaction
from django.utils import timezone

from apps.evaluations.services.evaluator import evaluate_run
from apps.evidence.services.collector import collect_run_evidence
from apps.scenarios.services.capabilities import DELIVERY_CAPABILITIES
from apps.targets.connection import registry
from apps.targets.models import TestTarget

from ..models import CleanupState, ExecutionState, Observation, RunStep, TestRun
from .cleanup import cleanup_run
from .faults import execute_delivery, fault_record
from .poller import poll_observations, wait_for_time
from .recovery import begin_cleanup, cancellation_requested, finish_after_cleanup
from .scheduler import renew_lease
from .step_handlers import StepResult, execute_step, unsupported_reason


@transaction.atomic
def _record_step(step, worker_id, status, correlation_id, result):
    if not renew_lease(step.run_id, worker_id):
        return False
    if status == RunStep.Status.RUNNING:
        if step.started_at is None:
            step.started_at = timezone.now()
    else:
        step.finished_at = timezone.now()
    step.status = status
    step.output_snapshot = {**result.output, "correlation_id": correlation_id}
    step.error_code = result.error_code
    step.save(update_fields=("started_at", "finished_at", "status", "output_snapshot", "error_code"))
    Observation.objects.bulk_create([
        Observation(
            run_id=step.run_id, step=step, entity_ref=observation.entity_id, component=observation.component,
            observed_at=observation.observed_at_utc, elapsed_ms=observation.elapsed_ms,
            availability=observation.availability, state=observation.state,
            entity_version=observation.entity_version, digest=observation.payload_digest,
            raw_evidence_ref=observation.raw_evidence_ref or "",
        )
        for observation in result.observations
    ])
    if result.fault_action is not None:
        result.fault_action.save()
    return True


def _publish_poll(step, worker_id, correlation_id, observations, output):
    return _record_step(
        step, worker_id, RunStep.Status.RUNNING, correlation_id, StepResult(output=output, observations=observations)
    )


def _skip_step(step, worker_id, run_id, reason):
    correlation_id = CorrelationId(f"{run_id}:{step.index}")
    result = StepResult(error_code=reason)
    if step.action in DELIVERY_CAPABILITIES:
        result.fault_action = fault_record(step.action, step.input_snapshot, run_id, correlation_id, skipped=True)
    _record_step(step, worker_id, RunStep.Status.SKIPPED, correlation_id, result)


def execute_run(run: TestRun, worker_id: str) -> None:
    run_started_ns = monotonic_now_ns()
    run_deadline = deadline_ns(run_started_ns, run.timeout_budget_ms)
    steps = list(run.steps.all())
    run_id = RunId(str(run.pk))
    cleanup_step = None

    def finalize(reason=""):
        if not begin_cleanup(run.pk, worker_id):
            return
        state, details = cleanup_run(run, worker_id)
        try:
            details = {**details, "evidence": collect_run_evidence(run.pk, event_trace=details.get("event_trace"))}
        except (DatabaseError, TypeError, ValueError):
            details = {**details, "evidence_error": "EVIDENCE_COLLECTION_FAILED"}
        if cleanup_step is not None:
            status = RunStep.Status.ERROR if state == CleanupState.FAILED else RunStep.Status.COMPLETED
            result = StepResult(output=details, error_code=details["reason"] if status == RunStep.Status.ERROR else "")
            _record_step(cleanup_step, worker_id, status, CorrelationId(f"{run_id}:{cleanup_step.index}"), result)
        finish_after_cleanup(run.pk, worker_id, reason, state, details)

    if cancellation_requested(run.pk):
        finalize()
        return
    if not steps or any(step.status != RunStep.Status.PENDING for step in steps):
        finalize("INVALID_RUN_STEPS")
        return

    for index, step in enumerate(steps):
        reason = unsupported_reason(step.action, step.input_snapshot)
        if step.action in DELIVERY_CAPABILITIES and run.mode != TestTarget.Mode.INSTRUMENTED:
            reason = SKIPPED_UNSUPPORTED_CAPABILITY
        if step.action == "CLEANUP" and index != len(steps) - 1:
            reason = "CLEANUP_MUST_BE_LAST"
        if reason:
            _skip_step(step, worker_id, run_id, reason)
            finalize(reason)
            return

    if not renew_lease(run.pk, worker_id):
        return
    snapshot = run.target_snapshot
    aliases = {}
    duplicates = {}
    mutation_times = {}
    deleted = set()
    hold_times = {}
    instrumented = run.mode == TestTarget.Mode.INSTRUMENTED

    def keep_lease():
        return renew_lease(run.pk, worker_id) and not cancellation_requested(run.pk)
    try:
        config = AdapterConfig(
            snapshot["base_url"], snapshot["endpoint_paths"], snapshot["response_mapping"], snapshot["auth_env_key"],
        )
        with LocalHTTPClient(deadline=run_deadline) as client:
            adapter = registry.build(snapshot["adapter_key"], config, client)
            adapter.healthcheck()
            fault_steps = [step for step in steps if step.action in DELIVERY_CAPABILITIES]
            if fault_steps:
                frozen = normalize_capabilities(run.target_capability_snapshot)
                try:
                    supported = frozen.supported & adapter.capabilities().supported
                except DataJourneyError as exc:
                    if exc.code != ErrorCode.UNSUPPORTED_CAPABILITY:
                        raise
                    supported = frozenset()
                for step in fault_steps:
                    if {Capability.EVENT_TRACE, DELIVERY_CAPABILITIES[step.action]} - supported:
                        _skip_step(step, worker_id, run_id, SKIPPED_UNSUPPORTED_CAPABILITY)
                        finalize(SKIPPED_UNSUPPORTED_CAPABILITY)
                        return
            with transaction.atomic():
                if not renew_lease(run.pk, worker_id):
                    return
                TestRun.objects.filter(pk=run.pk).update(execution_state=ExecutionState.RUNNING)
            for step in steps:
                if cancellation_requested(run.pk):
                    break
                correlation_id = CorrelationId(f"{run_id}:{step.index}")
                if not _record_step(step, worker_id, RunStep.Status.RUNNING, correlation_id, StepResult()):
                    return
                if cancellation_requested(run.pk):
                    break
                if step.action == "CLEANUP":
                    cleanup_step = step
                    break
                try:
                    params = step.input_snapshot
                    action = step.action
                    alias = params.get("alias")
                    if deadline_reached(run_deadline, monotonic_now_ns()):
                        result = StepResult(error_code="RUN_TIMEOUT")
                    elif action == "EVALUATE":
                        TestRun.objects.filter(
                            pk=run.pk, execution_state=ExecutionState.RUNNING, cancel_requested_at__isnull=True,
                        ).update(execution_state=ExecutionState.EVALUATING)
                        result = StepResult(output=evaluate_run(
                            run.pk, params["rules"], now_elapsed_ms=elapsed_ms(run_started_ns, monotonic_now_ns()),
                        ))
                        TestRun.objects.filter(
                            pk=run.pk, execution_state=ExecutionState.EVALUATING, cancel_requested_at__isnull=True,
                        ).update(execution_state=ExecutionState.RUNNING)
                    elif action == "WAIT_UNTIL" or action == "OBSERVE" and params.get("window_ms"):
                        polled = poll_observations(
                            adapter, aliases[alias], params, run_id, policy=run.policy_snapshot,
                            deleted=alias in deleted, instrumented=instrumented, run_started_ns=run_started_ns,
                            run_deadline=run_deadline, mutation_ns=mutation_times.get(alias),
                            publish=partial(_publish_poll, step, worker_id, correlation_id),
                            keep_lease=keep_lease, request_budget=client.limit_deadline,
                        )
                        result = StepResult(output=polled.output, error_code=polled.error_code)
                    elif action in DELIVERY_CAPABILITIES:
                        key = alias, params.get("event_type"), params.get("entity_version"), params.get("consumer")
                        fault = fault_record(action, params, run_id, correlation_id)
                        if action == "RELEASE_DELIVERY" and params.get("hold_ms"):
                            started_hold = hold_times.get(key)
                            if started_hold is None:
                                raise ValueError("Timed release requires an acknowledged hold.")
                            release_at = deadline_ns(started_hold, params["hold_ms"])
                            if not wait_for_time(min(run_deadline, release_at), keep_lease):
                                finalize()
                                return
                        if deadline_reached(run_deadline, monotonic_now_ns()):
                            result = StepResult(error_code="RUN_TIMEOUT")
                        else:
                            reason = execute_delivery(adapter, action, params, aliases[alias], fault, duplicates)
                            result = StepResult(output=fault.ack_json, error_code=reason, fault_action=fault)
                            if not reason and action == "HOLD_DELIVERY":
                                hold_times[key] = monotonic_now_ns()
                            if not reason and action == "RESTORE_PROCESSING":
                                mutation_times[alias] = monotonic_now_ns()
                    else:
                        result = execute_step(
                            adapter, action, params, aliases, run_id, correlation_id, instrumented=instrumented,
                            run_started_ns=run_started_ns, deadline=run_deadline,
                        )
                        if not result.error_code and action in {"CREATE", "UPDATE", "DELETE"}:
                            mutation_times[alias] = monotonic_now_ns()
                            if action == "DELETE":
                                deleted.add(alias)
                        if action == "RESET":
                            duplicates.clear()
                            mutation_times.clear()
                            deleted.clear()
                            hold_times.clear()
                except DataJourneyError as exc:
                    result = StepResult(error_code=exc.code.value)
                except (KeyError, TypeError, ValueError):
                    result = StepResult(error_code="INVALID_STEP_INPUT")
                if not result.error_code:
                    result.output.setdefault("elapsed_ms", elapsed_ms(run_started_ns, monotonic_now_ns()))
                if not result.error_code and deadline_reached(run_deadline, monotonic_now_ns()):
                    result.error_code = "RUN_TIMEOUT"
                status = RunStep.Status.ERROR if result.error_code else RunStep.Status.COMPLETED
                if result.error_code == SKIPPED_UNSUPPORTED_CAPABILITY:
                    status = RunStep.Status.SKIPPED
                if result.error_code == "WORKER_LEASE_LOST" and cancellation_requested(run.pk):
                    status = RunStep.Status.CANCELLED
                    result.error_code = "CANCEL_REQUESTED"
                if not _record_step(step, worker_id, status, correlation_id, result):
                    return
                if result.error_code:
                    finalize(result.error_code)
                    return
    except DataJourneyError as exc:
        finalize(exc.code.value)
        return
    except (KeyError, TypeError, ValueError):
        finalize("INVALID_TARGET_SNAPSHOT")
        return
    finalize()
