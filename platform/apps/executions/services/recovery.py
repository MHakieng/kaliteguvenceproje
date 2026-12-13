from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Case, CharField, Value, When
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound
from rest_framework.generics import get_object_or_404

from ..models import CleanupState, ExecutionState, RunLease, RunStep, TestRun
from .scheduler import ACTIVE_STATES, renew_lease


class RunAlreadyFinished(APIException):
    status_code = 409
    default_code = "run_already_finished"
    default_detail = "The run has already finished."


class TargetCleanupBlocked(APIException):
    status_code = 409
    default_code = "target_cleanup_blocked"
    default_detail = "A previous run has unverified cleanup on this target."


def cancellation_requested(run_id) -> bool:
    return TestRun.objects.filter(pk=run_id, cancel_requested_at__isnull=False).exists()


@transaction.atomic
def request_cancel(run_id, requested_by):
    try:
        runs = TestRun.objects.filter(pk=run_id, requested_by=requested_by)
    except ValidationError:
        raise NotFound() from None
    now = timezone.now()
    if runs.filter(execution_state=ExecutionState.QUEUED).update(
        execution_state=ExecutionState.CANCELLED, cancel_requested_at=now, finished_at=now,
        terminal_reason="CANCEL_REQUESTED", cleanup_state=CleanupState.SKIPPED,
        cleanup_result={"reason": "NOT_STARTED"},
    ):
        RunStep.objects.filter(run_id=run_id, status=RunStep.Status.PENDING).update(
            status=RunStep.Status.CANCELLED, finished_at=now,
        )
    else:
        runs.filter(execution_state__in=ACTIVE_STATES, cancel_requested_at__isnull=True).update(cancel_requested_at=now)
    run = get_object_or_404(runs)
    if run.execution_state in (ExecutionState.COMPLETED, ExecutionState.ERROR):
        raise RunAlreadyFinished()
    return run


@transaction.atomic
def begin_cleanup(run_id, worker_id):
    if not renew_lease(run_id, worker_id):
        return False
    return bool(TestRun.objects.filter(pk=run_id, execution_state__in=ACTIVE_STATES).update(
        execution_state=ExecutionState.CLEANING,
    ))


@transaction.atomic
def finish_after_cleanup(run_id, worker_id, reason, cleanup_state, cleanup_result):
    now = timezone.now()
    cancelled = When(cancel_requested_at__isnull=False, then=Value(ExecutionState.CANCELLED))
    updated = TestRun.objects.filter(
        pk=run_id, execution_state=ExecutionState.CLEANING,
        lease__worker_id=worker_id, lease__expires_at__gt=now,
    ).update(
        execution_state=Case(cancelled, default=Value(ExecutionState.ERROR if reason else ExecutionState.COMPLETED),
                             output_field=CharField()),
        finished_at=now,
        terminal_reason=Case(When(cancel_requested_at__isnull=False, then=Value("CANCEL_REQUESTED")),
                             default=Value(reason), output_field=CharField()),
        cleanup_state=cleanup_state, cleanup_result=cleanup_result,
    )
    if updated:
        if cancellation_requested(run_id):
            RunStep.objects.filter(run_id=run_id, status__in=[RunStep.Status.PENDING, RunStep.Status.RUNNING]).update(
                status=RunStep.Status.CANCELLED, finished_at=now,
            )
        RunLease.objects.filter(run_id=run_id, worker_id=worker_id).delete()
    return bool(updated)
