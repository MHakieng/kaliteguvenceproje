from datetime import timedelta

from django.db import models, transaction
from django.db.models.functions import Coalesce
from django.utils import timezone

from ..models import CleanupState, ExecutionState, RunLease, RunStep, TestRun

ACTIVE_STATES = (
    ExecutionState.PREPARING, ExecutionState.RUNNING, ExecutionState.EVALUATING, ExecutionState.CLEANING,
)
_LEASE_DURATION = timedelta(seconds=30)


@transaction.atomic
def claim_next_run(worker_id: str) -> tuple[TestRun | None, int]:
    now = timezone.now()
    active = TestRun.objects.filter(execution_state__in=ACTIVE_STATES)
    # This first write serializes SQLite claimers before any read of the queue.
    dirty = models.Exists(RunStep.objects.filter(
        run_id=models.OuterRef("pk"), action="CREATE", started_at__isnull=False,
    ))
    expired = active.filter(lease__expires_at__lte=now).update(
        execution_state=models.Case(
            models.When(cancel_requested_at__isnull=False, then=models.Value(ExecutionState.CANCELLED)),
            default=models.Value(ExecutionState.ERROR),
        ),
        finished_at=now, terminal_reason="WORKER_LEASE_EXPIRED",
        cleanup_state=models.Case(models.When(dirty, then=models.Value(CleanupState.FAILED)),
                                  default=models.Value(CleanupState.SKIPPED)),
        cleanup_result=Coalesce(
            "cleanup_result", models.Value({"reason": "WORKER_LEASE_EXPIRED"}, output_field=models.JSONField()),
        ),
    )
    if expired:
        RunStep.objects.filter(
            run__execution_state=ExecutionState.CANCELLED, run__lease__expires_at__lte=now,
            status__in=[RunStep.Status.PENDING, RunStep.Status.RUNNING],
        ).update(status=RunStep.Status.CANCELLED, finished_at=now)
    RunLease.objects.filter(expires_at__lte=now).delete()
    if active.exists() or RunLease.objects.exists():
        return None, expired

    blocked = TestRun.objects.filter(cleanup_state=CleanupState.FAILED)
    run = (
        TestRun.objects.filter(execution_state=ExecutionState.QUEUED)
        .exclude(target_id__in=blocked.values("target_id"))
        .exclude(target_snapshot__base_url__in=list(blocked.values_list("target_snapshot__base_url", flat=True)))
        .order_by("created_at", "id").first()
    )
    if run is None:
        return None, expired
    now = timezone.now()
    run.execution_state = ExecutionState.PREPARING
    run.started_at = now
    run.save(update_fields=("execution_state", "started_at"))
    RunLease.objects.create(run=run, worker_id=worker_id, leased_at=now, expires_at=now + _LEASE_DURATION)
    return run, expired


def renew_lease(run_id, worker_id: str) -> bool:
    now = timezone.now()
    return bool(RunLease.objects.filter(
        run_id=run_id, worker_id=worker_id, expires_at__gt=now, run__execution_state__in=ACTIVE_STATES,
    ).update(
        expires_at=now + _LEASE_DURATION
    ))
