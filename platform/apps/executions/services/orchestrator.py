from common.adapters.registry import AdapterConfig
from common.errors import DataJourneyError
from common.http import LocalHTTPClient
from common.schemas import CorrelationId, RunId
from django.db import transaction
from django.utils import timezone

from apps.targets.connection import registry
from apps.targets.models import TestTarget

from ..models import ExecutionState, Observation, RunStep, TestRun
from .scheduler import finish_run, renew_lease
from .step_handlers import StepResult, execute_step, unsupported_reason


@transaction.atomic
def _record_step(step, worker_id, status, correlation_id, result):
    if not renew_lease(step.run_id, worker_id):
        return False
    if status == RunStep.Status.RUNNING:
        step.started_at = timezone.now()
    else:
        step.finished_at = timezone.now()
    step.status = status
    step.output_snapshot = {"correlation_id": correlation_id, **result.output}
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
    return True


def execute_run(run: TestRun, worker_id: str) -> None:
    steps = list(run.steps.all())
    run_id = RunId(str(run.pk))
    if not steps or any(step.status != RunStep.Status.PENDING for step in steps):
        finish_run(run.pk, worker_id, reason="INVALID_RUN_STEPS")
        return

    for step in steps:
        reason = unsupported_reason(step.action, step.input_snapshot)
        if reason:
            correlation_id = CorrelationId(f"{run_id}:{step.index}")
            if _record_step(step, worker_id, RunStep.Status.SKIPPED, correlation_id, StepResult(error_code=reason)):
                finish_run(run.pk, worker_id, reason=reason)
            return

    if not renew_lease(run.pk, worker_id):
        return
    snapshot = run.target_snapshot
    aliases = {}
    try:
        config = AdapterConfig(
            snapshot["base_url"], snapshot["endpoint_paths"], snapshot["response_mapping"], snapshot["auth_env_key"],
        )
        with LocalHTTPClient() as client:
            adapter = registry.build(snapshot["adapter_key"], config, client)
            adapter.healthcheck()
            with transaction.atomic():
                if not renew_lease(run.pk, worker_id):
                    return
                TestRun.objects.filter(pk=run.pk).update(execution_state=ExecutionState.RUNNING)
            for step in steps:
                correlation_id = CorrelationId(f"{run_id}:{step.index}")
                if not _record_step(step, worker_id, RunStep.Status.RUNNING, correlation_id, StepResult()):
                    return
                try:
                    result = execute_step(
                        adapter, step.action, step.input_snapshot, aliases, run_id, correlation_id,
                        instrumented=run.mode == TestTarget.Mode.INSTRUMENTED,
                    )
                except DataJourneyError as exc:
                    result = StepResult(error_code=exc.code.value)
                except (KeyError, TypeError, ValueError):
                    result = StepResult(error_code="INVALID_STEP_INPUT")
                status = RunStep.Status.ERROR if result.error_code else RunStep.Status.COMPLETED
                if not _record_step(step, worker_id, status, correlation_id, result):
                    return
                if result.error_code:
                    finish_run(run.pk, worker_id, reason=result.error_code)
                    return
    except DataJourneyError as exc:
        finish_run(run.pk, worker_id, reason=exc.code.value)
        return
    except (KeyError, TypeError, ValueError):
        finish_run(run.pk, worker_id, reason="INVALID_TARGET_SNAPSHOT")
        return
    finish_run(run.pk, worker_id)
