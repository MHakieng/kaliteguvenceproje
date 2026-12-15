"""R2 NO_RESURRECTION pure LIFE-Oracle evaluation."""

from collections.abc import Iterable, Mapping

from common.schemas import (
    Availability,
    EntityId,
    EntityState,
    NormalizedObservation,
    RuleVerdict,
    VerdictStatus,
)

_RULE_CODE = "NO_RESURRECTION"
_CLEARED_STATES = frozenset({EntityState.DELETED, EntityState.ABSENT})


def evaluate_no_resurrection(
    policy_snapshot: Mapping[str, object],
    observations: Iterable[NormalizedObservation],
    *,
    entity_id: EntityId,
    delete_elapsed_ms: int | None,
    now_elapsed_ms: int,
    capabilities: Iterable[str] = (),
) -> RuleVerdict:
    """Detect an ACTIVE observation after deletion was independently observed."""

    rule = _rule(policy_snapshot)
    if rule is None or not rule.get("enabled"):
        return _verdict(VerdictStatus.SKIPPED, "RULE_NOT_ENABLED")
    required_capabilities = set(rule.get("required_capabilities", ()))
    if required_capabilities - set(capabilities):
        return _verdict(VerdictStatus.SKIPPED, "SKIPPED_UNSUPPORTED_CAPABILITY")
    window_ms = _window(rule)
    scope = _scope(policy_snapshot, rule)
    if window_ms is None or not scope or delete_elapsed_ms is None or now_elapsed_ms < delete_elapsed_ms:
        return _verdict(VerdictStatus.INCONCLUSIVE, "DELETE_EVIDENCE_MISSING")

    grouped = {component: [] for component in scope}
    for observation in observations:
        if observation.entity_id == entity_id and observation.component in grouped and observation.elapsed_ms >= delete_elapsed_ms:
            grouped[observation.component].append(observation)
    for samples in grouped.values():
        samples.sort(key=lambda observation: observation.elapsed_ms)
    evidence_refs = _evidence_refs(grouped.values())

    if any(not samples for samples in grouped.values()):
        return _verdict(VerdictStatus.INCONCLUSIVE, "REQUIRED_OBSERVATION_MISSING", evidence_refs)

    clear_times: dict[str, int] = {}
    for component, samples in grouped.items():
        first_cleared = next(
            (
                observation.elapsed_ms
                for observation in samples
                if observation.availability == Availability.AVAILABLE and observation.state in _CLEARED_STATES
            ),
            None,
        )
        if first_cleared is None:
            return _verdict(VerdictStatus.INCONCLUSIVE, "DELETION_NOT_OBSERVED", evidence_refs)
        clear_times[component] = first_cleared

    for component, samples in grouped.items():
        if any(
            observation.availability == Availability.AVAILABLE
            and observation.state == EntityState.ACTIVE
            and observation.elapsed_ms > clear_times[component]
            for observation in samples
        ):
            return _verdict(VerdictStatus.FAIL, "ACTIVE_AFTER_VERIFIED_DELETION", evidence_refs)

    for component, samples in grouped.items():
        follow_up = [observation for observation in samples if observation.elapsed_ms > clear_times[component]]
        if any(observation.availability == Availability.UNAVAILABLE for observation in follow_up):
            return _verdict(VerdictStatus.INCONCLUSIVE, "FOLLOW_UP_OBSERVATION_UNAVAILABLE", evidence_refs)
        if any(
            observation.availability == Availability.AVAILABLE and observation.state == EntityState.UNKNOWN
            for observation in follow_up
        ):
            return _verdict(VerdictStatus.INCONCLUSIVE, "FOLLOW_UP_OBSERVATION_UNKNOWN", evidence_refs)
        if now_elapsed_ms >= clear_times[component] + window_ms and not follow_up:
            return _verdict(VerdictStatus.INCONCLUSIVE, "FOLLOW_UP_OBSERVATION_MISSING", evidence_refs)

    if any(now_elapsed_ms < clear_time + window_ms for clear_time in clear_times.values()):
        return _verdict(VerdictStatus.PENDING, "NO_RESURRECTION_WINDOW_OPEN", evidence_refs)
    return _verdict(VerdictStatus.PASS, "NO_ACTIVE_AFTER_VERIFIED_DELETION", evidence_refs)


def _rule(policy_snapshot: Mapping[str, object]) -> Mapping[str, object] | None:
    rules = policy_snapshot.get("rules", ())
    return next((rule for rule in rules if isinstance(rule, Mapping) and rule.get("code") == _RULE_CODE), None)


def _window(rule: Mapping[str, object]) -> int | None:
    value = rule.get(
        "observation_window_ms",
        rule.get("params", {}).get("observation_window_ms") if isinstance(rule.get("params"), Mapping) else None,
    )
    return value if type(value) is int and value >= 0 else None


def _scope(policy_snapshot: Mapping[str, object], rule: Mapping[str, object]) -> tuple[str, ...]:
    values = rule.get("scope", policy_snapshot.get("components", ()))
    return tuple(value for value in values if isinstance(value, str)) if isinstance(values, (list, tuple)) else ()


def _evidence_refs(groups: Iterable[Iterable[NormalizedObservation]]) -> tuple[str, ...]:
    return tuple(sorted({observation.raw_evidence_ref for samples in groups for observation in samples if observation.raw_evidence_ref}))


def _verdict(status: VerdictStatus, reason_code: str, evidence_refs: tuple[str, ...] = ()) -> RuleVerdict:
    return RuleVerdict(_RULE_CODE, status, reason_code, evidence_refs)
