from datetime import UTC, datetime

import pytest
from apps.evaluations.oracle.no_stale_overwrite import evaluate_no_stale_overwrite
from common.schemas import (
    Availability,
    EntityId,
    EntityState,
    NormalizedObservation,
    RunId,
    VerdictStatus,
)

RUN_ID = RunId("run-r3")
ENTITY_ID = EntityId("entity-r3")


def policy(*, scope=("search",), enabled=True, required_capabilities=()):
    return {
        "components": ["primary", "cache", "search"],
        "rules": [{
            "code": "NO_STALE_OVERWRITE",
            "enabled": enabled,
            "scope": list(scope),
            "required_capabilities": list(required_capabilities),
        }],
    }


def observation(component, version, elapsed_ms, *, state=None, availability=Availability.AVAILABLE, entity_id=ENTITY_ID):
    state = EntityState.UNKNOWN if availability == Availability.UNAVAILABLE else state or EntityState.ACTIVE
    return NormalizedObservation(
        RUN_ID, entity_id, component, datetime(2026, 1, 1, tzinfo=UTC), elapsed_ms,
        availability, state, version, raw_evidence_ref=f"evidence:{component}:{elapsed_ms}",
    )


def test_v3_then_v2_in_a_later_observation_is_a_confirmed_failure():
    result = evaluate_no_stale_overwrite(
        policy(), [observation("search", 2, 90), observation("search", 3, 20)], entity_id=ENTITY_ID,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.FAIL, "VERSION_REGRESSION_OBSERVED")
    assert result.evidence_refs == ("evidence:search:20", "evidence:search:90")


def test_stable_or_increasing_versions_pass_for_every_scoped_component():
    result = evaluate_no_stale_overwrite(
        policy(scope=("primary", "search")),
        [
            observation("primary", 1, 10), observation("primary", 2, 20),
            observation("search", 2, 10), observation("search", 2, 20),
        ],
        entity_id=ENTITY_ID,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.PASS, "VERSION_SEQUENCE_NONDECREASING")


@pytest.mark.parametrize(
    ("observations", "reason_code"),
    (
        ([], "REQUIRED_OBSERVATION_MISSING"),
        ([observation("search", 2, 10)], "VERSION_EVIDENCE_MISSING"),
        ([observation("search", None, 10), observation("search", None, 20)], "VERSION_EVIDENCE_MISSING"),
        ([observation("search", None, 10, availability=Availability.UNAVAILABLE), observation("search", None, 20, availability=Availability.UNAVAILABLE)], "VERSION_SEQUENCE_UNAVAILABLE"),
        ([observation("search", 2, 10, state=EntityState.UNKNOWN), observation("search", 2, 20, state=EntityState.UNKNOWN)], "VERSION_SEQUENCE_UNKNOWN"),
        ([observation("search", 2, 10), observation("search", 3, 10)], "VERSION_ORDER_AMBIGUOUS"),
    ),
)
def test_missing_or_non_definitive_version_evidence_is_not_a_failure(observations, reason_code):
    result = evaluate_no_stale_overwrite(policy(), observations, entity_id=ENTITY_ID)

    assert (result.status, result.reason_code) == (VerdictStatus.INCONCLUSIVE, reason_code)


def test_other_entity_observations_cannot_prove_version_sequence():
    result = evaluate_no_stale_overwrite(
        policy(), [observation("search", 2, 10, entity_id=EntityId("other")), observation("search", 3, 20, entity_id=EntityId("other"))],
        entity_id=ENTITY_ID,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.INCONCLUSIVE, "REQUIRED_OBSERVATION_MISSING")


@pytest.mark.parametrize(
    ("definition", "capabilities", "version_observable", "reason_code"),
    (
        (policy(enabled=False), (), None, "RULE_NOT_ENABLED"),
        (policy(required_capabilities=("EVENT_HOLD",)), (), None, "SKIPPED_UNSUPPORTED_CAPABILITY"),
        (policy(), (), False, "VERSION_NOT_OBSERVABLE"),
    ),
)
def test_disabled_or_non_observable_version_rule_is_skipped(definition, capabilities, version_observable, reason_code):
    result = evaluate_no_stale_overwrite(
        definition, [], entity_id=ENTITY_ID, capabilities=capabilities, version_observable=version_observable,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.SKIPPED, reason_code)
