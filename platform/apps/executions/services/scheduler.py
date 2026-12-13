from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from ..models import ExecutionState, RunLease, TestRun

_ACTIVE_STATES = (
    ExecutionState.PREPARING, ExecutionState.RUNNING, ExecutionState.EVALUATING, ExecutionState.CLEANING,
)
_LEASE_DURATION = timedelta(seconds=30)


@transaction.atomic
def claim_next_run(worker_id: str) -> tuple[TestRun | None, int]:
    now = timezone.now()
    active = TestRun.objects.filter(execution_state__in=_ACTIVE_STATES)
    # This first write serializes SQLite claimers before any read of the queue.
    expired = active.filter(lease__expires_at__lte=now).update(
        execution_state=ExecutionState.ERROR, finished_at=now,
        terminal_reason="WORKER_LEASE_EXPIRED", test_outcome=None,
    )
    RunLease.objects.filter(expires_at__lte=now).delete()
    if active.exists() or RunLease.objects.exists():
        return None, expired

    run = TestRun.objects.filter(execution_state=ExecutionState.QUEUED).order_by("created_at", "id").first()
    if run is None:
        return None, expired
    now = timezone.now()
    run.execution_state = ExecutionState.PREPARING
    run.started_at = now
    run.save(update_fields=("execution_state", "started_at"))
    RunLease.objects.create(run=run, worker_id=worker_id, leased_at=now, expires_at=now + _LEASE_DURATION)
    return run, expired


@transaction.atomic
def close_unexecuted_run(run_id, worker_id: str) -> bool:
    now = timezone.now()
    updated = TestRun.objects.filter(
        pk=run_id, execution_state=ExecutionState.PREPARING,
        lease__worker_id=worker_id, lease__expires_at__gt=now,
    ).update(
        execution_state=ExecutionState.ERROR, finished_at=now,
        terminal_reason="EXECUTION_NOT_IMPLEMENTED", test_outcome=None,
    )
    if updated:
        RunLease.objects.filter(run_id=run_id, worker_id=worker_id).delete()
    return bool(updated)
