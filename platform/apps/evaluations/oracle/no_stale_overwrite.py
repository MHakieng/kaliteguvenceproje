"""R3 NO_STALE_OVERWRITE pure LIFE-Oracle evaluation."""

from collections.abc import Iterable, Mapping
from itertools import pairwise

from common.schemas import (
    Availability,
    EntityId,
    EntityState,
    NormalizedObservation,
    RuleVerdict,
    VerdictStatus,
)

_RULE_CODE = "NO_STALE_OVERWRITE"


def evaluate_no_stale_overwrite(
    policy_snapshot: Mapping[str, object],
    observations: Iterable[NormalizedObservation],
    *,
    entity_id: EntityId,
    capabilities: Iterable[str] = (),
    version_observable: bool | None = None,
) -> RuleVerdict:
    """Detect a strictly later observation whose visible version regressed."""

    rule = _rule(policy_snapshot)
    if rule is None or not rule.get("enabled"):
        return _verdict(VerdictStatus.SKIPPED, "RULE_NOT_ENABLED")
    required_capabilities = set(rule.get("required_capabilities", ()))
    if required_capabilities - set(capabilities):
        return _verdict(VerdictStatus.SKIPPED, "SKIPPED_UNSUPPORTED_CAPABILITY")
    if version_observable is False:
        return _verdict(VerdictStatus.SKIPPED, "VERSION_NOT_OBSERVABLE")
    scope = _scope(policy_snapshot, rule)
    if not scope:
        return _verdict(VerdictStatus.INCONCLUSIVE, "VERSION_EVIDENCE_MISSING")

    grouped = {component: [] for component in scope}
    for observation in observations:
        if observation.entity_id == entity_id and observation.component in grouped:
            grouped[observation.component].append(observation)
    for samples in grouped.values():
        samples.sort(key=lambda observation: observation.elapsed_ms)
    evidence_refs = _evidence_refs(grouped.values())

    if any(not samples for samples in grouped.values()):
        return _verdict(VerdictStatus.INCONCLUSIVE, "REQUIRED_OBSERVATION_MISSING", evidence_refs)

    sequences: dict[str, list[NormalizedObservation]] = {}
    for component, samples in grouped.items():
        valid = [
            observation
            for observation in samples
            if observation.availability == Availability.AVAILABLE
            and observation.state != EntityState.UNKNOWN
            and observation.entity_version is not None
        ]
        sequences[component] = valid
        if _has_regression(valid):
            return _verdict(VerdictStatus.FAIL, "VERSION_REGRESSION_OBSERVED", evidence_refs)

    if any(any(observation.availability == Availability.UNAVAILABLE for observation in samples) for samples in grouped.values()):
        return _verdict(VerdictStatus.INCONCLUSIVE, "VERSION_SEQUENCE_UNAVAILABLE", evidence_refs)
    if any(
        any(observation.availability == Availability.AVAILABLE and observation.state == EntityState.UNKNOWN for observation in samples)
        for samples in grouped.values()
    ):
        return _verdict(VerdictStatus.INCONCLUSIVE, "VERSION_SEQUENCE_UNKNOWN", evidence_refs)
    if any(len(samples) < 2 or any(observation.entity_version is None for observation in samples) for samples in sequences.values()):
        return _verdict(VerdictStatus.INCONCLUSIVE, "VERSION_EVIDENCE_MISSING", evidence_refs)
    if any(any(left.elapsed_ms == right.elapsed_ms for left, right in pairwise(samples)) for samples in sequences.values()):
        return _verdict(VerdictStatus.INCONCLUSIVE, "VERSION_ORDER_AMBIGUOUS", evidence_refs)
    return _verdict(VerdictStatus.PASS, "VERSION_SEQUENCE_NONDECREASING", evidence_refs)


def _has_regression(samples: list[NormalizedObservation]) -> bool:
    for previous, current in pairwise(samples):
        if current.elapsed_ms > previous.elapsed_ms and current.entity_version < previous.entity_version:
            return True
    return False


def _rule(policy_snapshot: Mapping[str, object]) -> Mapping[str, object] | None:
    rules = policy_snapshot.get("rules", ())
    return next((rule for rule in rules if isinstance(rule, Mapping) and rule.get("code") == _RULE_CODE), None)


def _scope(policy_snapshot: Mapping[str, object], rule: Mapping[str, object]) -> tuple[str, ...]:
    values = rule.get("scope", policy_snapshot.get("components", ()))
    return tuple(value for value in values if isinstance(value, str)) if isinstance(values, (list, tuple)) else ()


def _evidence_refs(groups: Iterable[Iterable[NormalizedObservation]]) -> tuple[str, ...]:
    return tuple(sorted({observation.raw_evidence_ref for samples in groups for observation in samples if observation.raw_evidence_ref}))


def _verdict(status: VerdictStatus, reason_code: str, evidence_refs: tuple[str, ...] = ()) -> RuleVerdict:
    return RuleVerdict(_RULE_CODE, status, reason_code, evidence_refs)
