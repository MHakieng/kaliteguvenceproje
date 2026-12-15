"""Django persistence adapter for the pure LIFE-Oracle rules."""

from collections.abc import Iterable

from common.adapters.mapped import normalize_capabilities
from common.errors import DataJourneyError
from common.schemas import (
    Availability,
    EntityId,
    EntityState,
    NormalizedObservation,
    RuleVerdict,
    RunId,
    VerdictStatus,
)
from django.db import transaction
from django.utils import timezone

from apps.executions.models import (
    ExecutionState,
    FaultAction,
    Observation,
    RunStep,
    TestRun,
)

from ..models import RuleEvaluation, RuleViolation
from ..oracle.aggregate import aggregate_rule_verdicts
from ..oracle.convergence import evaluate_convergence_deadline
from ..oracle.delete_propagation import evaluate_delete_propagation
from ..oracle.no_resurrection import evaluate_no_resurrection
from ..oracle.no_stale_overwrite import evaluate_no_stale_overwrite
from ..oracle.recovery import evaluate_recovery_consistency

_RULE_EVALUATORS = {
    "DELETE_PROPAGATION": evaluate_delete_propagation,
    "NO_RESURRECTION": evaluate_no_resurrection,
    "NO_STALE_OVERWRITE": evaluate_no_stale_overwrite,
    "CONVERGENCE_DEADLINE": evaluate_convergence_deadline,
    "RECOVERY_CONSISTENCY": evaluate_recovery_consistency,
}


def evaluate_run(run_id, rule_codes: Iterable[str], *, now_elapsed_ms: int) -> dict:
    """Evaluate requested frozen-policy rules and persist their latest verdicts."""

    codes = tuple(rule_codes)
    if not codes or len(set(codes)) != len(codes) or any(code not in _RULE_EVALUATORS for code in codes):
        raise ValueError("Invalid evaluation rule selection.")
    if type(now_elapsed_ms) is not int or now_elapsed_ms < 0:
        raise ValueError("Evaluation clock must be a non-negative integer.")

    with transaction.atomic():
        run = TestRun.objects.select_for_update().get(pk=run_id)
        if run.cancel_requested_at is not None or run.execution_state in {ExecutionState.ERROR, ExecutionState.CANCELLED}:
            return {"evaluations": [], "run_outcome": None, "aggregate_reason_code": "EXECUTION_NOT_EVALUABLE"}
        observations = tuple(_normalize_observation(row, run.pk) for row in run.observations.order_by("elapsed_ms", "pk"))
        context = _context(run, observations, now_elapsed_ms)
        results = []
        for code in codes:
            verdict = _evaluate(code, run.policy_snapshot, observations, context)
            evaluation = _persist_verdict(run, verdict, context, observations)
            results.append({
                "rule_code": code,
                "status": verdict.status.value,
                "reason_code": verdict.reason_code,
                "evaluation_id": evaluation.pk,
            })

        persisted = [
            RuleVerdict(row.rule_code, VerdictStatus(row.status), row.reason_code, tuple(row.evidence_refs))
            for row in run.rule_evaluations.all()
        ]
        aggregate = aggregate_rule_verdicts(persisted)
        if aggregate.status != VerdictStatus.PENDING:
            TestRun.objects.filter(pk=run.pk, cancel_requested_at__isnull=True).update(test_outcome=aggregate.status.value)
        else:
            TestRun.objects.filter(pk=run.pk, cancel_requested_at__isnull=True).update(test_outcome=None)
        return {
            "evaluations": results,
            "run_outcome": aggregate.status.value if aggregate.status != VerdictStatus.PENDING else None,
            "aggregate_reason_code": aggregate.reason_code,
        }


def _normalize_observation(row: Observation, run_id) -> NormalizedObservation:
    return NormalizedObservation(
        RunId(str(run_id)), EntityId(row.entity_ref), row.component, row.observed_at, row.elapsed_ms,
        Availability(row.availability), EntityState(row.state), row.entity_version, row.digest,
        row.raw_evidence_ref or None,
    )


def _context(run: TestRun, observations: tuple[NormalizedObservation, ...], now_elapsed_ms: int) -> dict:
    entity_ids = {observation.entity_id for observation in observations}
    mutations = _mutation_steps(run)
    entity_ids.update(EntityId(value) for value in mutations if value)
    entity_id = next(iter(entity_ids)) if len(entity_ids) == 1 else None
    latest_update = _latest_step(mutations.get(str(entity_id), ()), {"CREATE", "UPDATE"}) if entity_id else None
    delete = _latest_step(mutations.get(str(entity_id), ()), {"DELETE"}) if entity_id else None
    fault_actions = tuple(run.fault_actions.order_by("pk"))
    recovery_fault = next(
        (row for row in reversed(fault_actions) if row.request_json.get("action") == "SET_FAILURE"), None,
    )
    restore = next(
        (row for row in reversed(fault_actions) if row.request_json.get("action") == "RESTORE_PROCESSING"), None,
    )
    restore_step = _latest_step_for_action(run, "RESTORE_PROCESSING")
    try:
        capabilities = tuple(capability.value for capability in normalize_capabilities(run.target_capability_snapshot).supported)
    except DataJourneyError:
        capabilities = ()
    return {
        "entity_id": entity_id,
        "expected_version": _version(latest_update) or _fault_version(recovery_fault),
        "delete_elapsed_ms": _elapsed(delete),
        "update_elapsed_ms": _elapsed(latest_update),
        "fault_applied": recovery_fault is not None and recovery_fault.status == FaultAction.Status.APPLIED,
        "restore_acknowledged": restore is not None and restore.status == FaultAction.Status.RELEASED and bool(restore.ack_json),
        "restore_elapsed_ms": _elapsed(restore_step),
        "capabilities": capabilities,
        "now_elapsed_ms": now_elapsed_ms,
    }


def _mutation_steps(run: TestRun) -> dict[str, list[RunStep]]:
    grouped: dict[str, list[RunStep]] = {}
    for step in run.steps.filter(action__in=("CREATE", "UPDATE", "DELETE"), status=RunStep.Status.COMPLETED):
        entity = step.output_snapshot.get("entity_ref", {}).get("entity_id")
        if isinstance(entity, str):
            grouped.setdefault(entity, []).append(step)
    return grouped


def _latest_step(steps: Iterable[RunStep], actions: set[str]) -> RunStep | None:
    candidates = [step for step in steps if step.action in actions and _elapsed(step) is not None]
    return max(candidates, key=lambda step: (_elapsed(step), step.pk)) if candidates else None


def _latest_step_for_action(run: TestRun, action: str) -> RunStep | None:
    return _latest_step(run.steps.filter(action=action, status=RunStep.Status.COMPLETED), {action})


def _elapsed(step: RunStep | None) -> int | None:
    value = step.output_snapshot.get("elapsed_ms") if step is not None else None
    return value if type(value) is int and value >= 0 else None


def _version(step: RunStep | None) -> int | None:
    value = step.output_snapshot.get("entity_ref", {}).get("entity_version") if step is not None else None
    return value if type(value) is int and value >= 1 else None


def _fault_version(fault: FaultAction | None) -> int | None:
    value = fault.request_json.get("entity_version") if fault is not None else None
    return value if type(value) is int and value >= 1 else None


def _evaluate(code: str, policy_snapshot: dict, observations, context: dict) -> RuleVerdict:
    entity_id = context["entity_id"]
    if entity_id is None:
        return RuleVerdict(code, VerdictStatus.INCONCLUSIVE, "EVALUATION_ENTITY_AMBIGUOUS")
    common = {
        "entity_id": entity_id,
        "capabilities": context["capabilities"],
    }
    if code == "DELETE_PROPAGATION":
        return evaluate_delete_propagation(
            policy_snapshot, observations, delete_elapsed_ms=context["delete_elapsed_ms"],
            now_elapsed_ms=context["now_elapsed_ms"], **common,
        )
    if code == "NO_RESURRECTION":
        return evaluate_no_resurrection(
            policy_snapshot, observations, delete_elapsed_ms=context["delete_elapsed_ms"],
            now_elapsed_ms=context["now_elapsed_ms"], **common,
        )
    if code == "NO_STALE_OVERWRITE":
        return evaluate_no_stale_overwrite(policy_snapshot, observations, **common)
    if code == "CONVERGENCE_DEADLINE":
        return evaluate_convergence_deadline(
            policy_snapshot, observations, expected_version=context["expected_version"],
            update_elapsed_ms=context["update_elapsed_ms"], now_elapsed_ms=context["now_elapsed_ms"], **common,
        )
    return evaluate_recovery_consistency(
        policy_snapshot, observations, expected_version=context["expected_version"],
        fault_applied=context["fault_applied"], restore_acknowledged=context["restore_acknowledged"],
        restore_elapsed_ms=context["restore_elapsed_ms"], now_elapsed_ms=context["now_elapsed_ms"], **common,
    )


def _persist_verdict(run: TestRun, verdict: RuleVerdict, context: dict, observations) -> RuleEvaluation:
    confidence = _confidence(verdict.status)
    evaluation, _ = RuleEvaluation.objects.update_or_create(
        run=run,
        rule_code=verdict.rule_code,
        defaults={
            "status": verdict.status.value,
            "decided_at": timezone.now(),
            "reason_code": verdict.reason_code,
            "expected_json": _expected_snapshot(context),
            "observed_json": _observed_snapshot(observations, context["entity_id"]),
            "evidence_refs": list(verdict.evidence_refs),
            "confidence": confidence,
        },
    )
    evaluation.violations.all().delete()
    if verdict.status == VerdictStatus.FAIL:
        matching = [row for row in observations if row.raw_evidence_ref in verdict.evidence_refs]
        RuleViolation.objects.create(
            evaluation=evaluation,
            violation_code=verdict.reason_code,
            component=matching[-1].component if matching else "",
            entity_ref=str(context["entity_id"]),
            first_observed_at=matching[0].observed_at_utc if matching else None,
            last_observed_at=matching[-1].observed_at_utc if matching else None,
            description=f"Confirmed LIFE-Oracle violation: {verdict.reason_code}",
            evidence_refs=list(verdict.evidence_refs),
        )
    return evaluation


def _confidence(status: VerdictStatus) -> str:
    if status == VerdictStatus.FAIL:
        return RuleEvaluation.Confidence.CONFIRMED_VIOLATION
    if status == VerdictStatus.INCONCLUSIVE:
        return RuleEvaluation.Confidence.INSUFFICIENT_EVIDENCE
    if status == VerdictStatus.SKIPPED:
        return RuleEvaluation.Confidence.NOT_APPLICABLE
    return RuleEvaluation.Confidence.SUPPORTED


def _expected_snapshot(context: dict) -> dict:
    return {
        "entity_id": str(context["entity_id"]) if context["entity_id"] else None,
        "expected_version": context["expected_version"],
        "delete_elapsed_ms": context["delete_elapsed_ms"],
        "update_elapsed_ms": context["update_elapsed_ms"],
        "restore_elapsed_ms": context["restore_elapsed_ms"],
    }


def _observed_snapshot(observations, entity_id: EntityId | None) -> dict:
    rows = [row for row in observations if row.entity_id == entity_id]
    return {
        "observation_count": len(rows),
        "components": sorted({row.component for row in rows}),
        "latest_elapsed_ms": max((row.elapsed_ms for row in rows), default=None),
    }
