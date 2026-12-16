"""Replay a completed run from its immutable execution snapshots."""

from copy import deepcopy

from common.adapters.mapped import normalize_capabilities
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.executions.models import CleanupState, ExecutionState, RunStep, TestRun
from apps.scenarios.services.planning import plan_scenario

from ..models import ReplayRequest

_TERMINAL_STATES = frozenset({ExecutionState.COMPLETED, ExecutionState.ERROR, ExecutionState.CANCELLED})
_REPLAYABLE_CLEANUP = frozenset({CleanupState.COMPLETED, CleanupState.SKIPPED})


class ReplayNotReady(ValueError):
    """Raised when a source run is not safe to replay."""


@transaction.atomic
def queue_replay(source_run_id, requested_by) -> ReplayRequest:
    """Create a new queued run from one source run's frozen input only."""

    source = TestRun.objects.select_for_update().get(pk=source_run_id, requested_by=requested_by)
    if source.execution_state not in _TERMINAL_STATES:
        raise ReplayNotReady("A replay requires a terminal source run.")
    if source.cleanup_state not in _REPLAYABLE_CLEANUP:
        raise ReplayNotReady("A replay requires verified source cleanup.")

    try:
        plan = plan_scenario(
            deepcopy(source.scenario_snapshot) | {"policy": deepcopy(source.policy_snapshot)},
            required_mode=source.mode,
            target_mode=source.mode,
            capabilities=normalize_capabilities(source.target_capability_snapshot),
            variant=source.variant or None,
        )
    except ValidationError as exc:
        raise ReplayNotReady("The frozen source plan cannot be replayed.") from exc
    if plan.reason_code:
        raise ReplayNotReady("The frozen source target capabilities cannot replay this plan.")

    replay = TestRun.objects.create(
        target=source.target,
        scenario_revision=source.scenario_revision,
        policy_revision=source.policy_revision,
        requested_by=requested_by,
        mode=source.mode,
        variant=source.variant,
        requested_seed=source.requested_seed,
        environment_label=source.environment_label,
        timeout_budget_ms=source.timeout_budget_ms,
        target_snapshot=deepcopy(source.target_snapshot),
        target_capability_snapshot=deepcopy(source.target_capability_snapshot),
        policy_snapshot=deepcopy(source.policy_snapshot),
        scenario_snapshot=deepcopy(source.scenario_snapshot),
    )
    RunStep.objects.bulk_create([
        RunStep(
            run=replay,
            index=index,
            action=step["action"],
            input_snapshot={key: value for key, value in step.items() if key != "action"},
        )
        for index, step in enumerate(plan.steps)
    ])
    return ReplayRequest.objects.create(
        source_run=source,
        new_run=replay,
        requested_by=requested_by,
        status=ReplayRequest.Status.COMPLETED,
    )
