"""R1 DELETE_PROPAGATION pure LIFE-Oracle evaluation."""

from collections.abc import Iterable, Mapping

from common.schemas import (
    Availability,
    EntityId,
    EntityState,
    NormalizedObservation,
    RuleVerdict,
    VerdictStatus,
)

_RULE_CODE = "DELETE_PROPAGATION"
_CLEARED_STATES = frozenset({EntityState.DELETED, EntityState.ABSENT})


def evaluate_delete_propagation(
    policy_snapshot: Mapping[str, object],
    observations: Iterable[NormalizedObservation],
    *,
    entity_id: EntityId,
    delete_elapsed_ms: int | None,
    now_elapsed_ms: int,
    capabilities: Iterable[str] = (),
) -> RuleVerdict:
    """Decide whether every in-scope view was cleared by the policy deadline."""

    rule = _rule(policy_snapshot)
    if rule is None or not rule.get("enabled"):
        return _verdict(VerdictStatus.SKIPPED, "RULE_NOT_ENABLED")
    required_capabilities = set(rule.get("required_capabilities", ()))
    if required_capabilities - set(capabilities):
        return _verdict(VerdictStatus.SKIPPED, "SKIPPED_UNSUPPORTED_CAPABILITY")
    deadline_ms = _deadline(rule)
    scope = _scope(policy_snapshot, rule)
    if deadline_ms is None or not scope or delete_elapsed_ms is None or now_elapsed_ms < delete_elapsed_ms:
        return _verdict(VerdictStatus.INCONCLUSIVE, "DELETE_EVIDENCE_MISSING")

    deadline = delete_elapsed_ms + deadline_ms
    grouped = {component: [] for component in scope}
    for observation in observations:
        if observation.entity_id == entity_id and observation.component in grouped and observation.elapsed_ms >= delete_elapsed_ms:
            grouped[observation.component].append(observation)
    evidence_refs = _evidence_refs(grouped.values())

    if any(not samples for samples in grouped.values()):
        return _verdict(VerdictStatus.INCONCLUSIVE, "REQUIRED_OBSERVATION_MISSING", evidence_refs)
    if any(
        observation.availability == Availability.AVAILABLE
        and observation.state == EntityState.ACTIVE
        and observation.elapsed_ms > deadline
        for samples in grouped.values()
        for observation in samples
    ):
        return _verdict(VerdictStatus.FAIL, "ACTIVE_AFTER_DELETE_DEADLINE", evidence_refs)
    if any(not any(observation.availability == Availability.AVAILABLE for observation in samples) for samples in grouped.values()):
        return _verdict(VerdictStatus.INCONCLUSIVE, "REQUIRED_OBSERVATION_UNAVAILABLE", evidence_refs)
    if any(
        not any(
            observation.availability == Availability.AVAILABLE and observation.state != EntityState.UNKNOWN
            for observation in samples
        )
        for samples in grouped.values()
    ):
        return _verdict(VerdictStatus.INCONCLUSIVE, "REQUIRED_OBSERVATION_UNKNOWN", evidence_refs)
    if all(
        any(
            observation.availability == Availability.AVAILABLE
            and observation.state in _CLEARED_STATES
            and observation.elapsed_ms <= deadline
            for observation in samples
        )
        for samples in grouped.values()
    ):
        return _verdict(VerdictStatus.PASS, "ALL_COMPONENTS_CLEARED_BY_DEADLINE", evidence_refs)
    if now_elapsed_ms <= deadline:
        return _verdict(VerdictStatus.PENDING, "DELETE_PROPAGATION_WINDOW_OPEN", evidence_refs)
    return _verdict(VerdictStatus.INCONCLUSIVE, "DEADLINE_STATE_NOT_OBSERVED", evidence_refs)


def _rule(policy_snapshot: Mapping[str, object]) -> Mapping[str, object] | None:
    rules = policy_snapshot.get("rules", ())
    return next((rule for rule in rules if isinstance(rule, Mapping) and rule.get("code") == _RULE_CODE), None)


def _deadline(rule: Mapping[str, object]) -> int | None:
    value = rule.get("deadline_ms", rule.get("params", {}).get("deadline_ms") if isinstance(rule.get("params"), Mapping) else None)
    return value if type(value) is int and value >= 0 else None


def _scope(policy_snapshot: Mapping[str, object], rule: Mapping[str, object]) -> tuple[str, ...]:
    values = rule.get("scope", policy_snapshot.get("components", ()))
    return tuple(value for value in values if isinstance(value, str)) if isinstance(values, (list, tuple)) else ()


def _evidence_refs(groups: Iterable[Iterable[NormalizedObservation]]) -> tuple[str, ...]:
    return tuple(sorted({observation.raw_evidence_ref for samples in groups for observation in samples if observation.raw_evidence_ref}))


def _verdict(status: VerdictStatus, reason_code: str, evidence_refs: tuple[str, ...] = ()) -> RuleVerdict:
    return RuleVerdict(_RULE_CODE, status, reason_code, evidence_refs)
