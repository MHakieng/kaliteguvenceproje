from datetime import UTC, datetime

import pytest
from apps.evaluations.oracle.no_resurrection import evaluate_no_resurrection
from common.schemas import (
    Availability,
    EntityId,
    EntityState,
    NormalizedObservation,
    RunId,
    VerdictStatus,
)

RUN_ID = RunId("run-r2")
ENTITY_ID = EntityId("entity-r2")


def policy(*, scope=("search",), window_ms=100, enabled=True, required_capabilities=()):
    return {
        "components": ["primary", "cache", "search"],
        "rules": [{
            "code": "NO_RESURRECTION",
            "enabled": enabled,
            "scope": list(scope),
            "observation_window_ms": window_ms,
            "required_capabilities": list(required_capabilities),
        }],
    }


def observation(component, state, elapsed_ms, *, version=None, availability=Availability.AVAILABLE, entity_id=ENTITY_ID):
    return NormalizedObservation(
        RUN_ID, entity_id, component, datetime(2026, 1, 1, tzinfo=UTC), elapsed_ms,
        availability, state, version, raw_evidence_ref=f"evidence:{component}:{elapsed_ms}",
    )


def test_t08_deleted_v3_then_active_v2_is_a_resurrection_failure():
    result = evaluate_no_resurrection(
        policy(),
        [observation("search", EntityState.ACTIVE, 90, version=2), observation("search", EntityState.DELETED, 20, version=3)],
        entity_id=ENTITY_ID, delete_elapsed_ms=10, now_elapsed_ms=90,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.FAIL, "ACTIVE_AFTER_VERIFIED_DELETION")
    assert result.evidence_refs == ("evidence:search:20", "evidence:search:90")


def test_passes_after_every_scoped_component_stays_deleted_or_absent_for_window():
    result = evaluate_no_resurrection(
        policy(scope=("primary", "search")),
        [
            observation("primary", EntityState.DELETED, 20, version=3),
            observation("search", EntityState.ABSENT, 30, version=3),
            observation("primary", EntityState.DELETED, 121, version=3),
            observation("search", EntityState.ABSENT, 131, version=3),
        ],
        entity_id=ENTITY_ID, delete_elapsed_ms=10, now_elapsed_ms=131,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.PASS, "NO_ACTIVE_AFTER_VERIFIED_DELETION")


def test_is_pending_while_verified_deletion_window_is_open():
    result = evaluate_no_resurrection(
        policy(),
        [observation("search", EntityState.DELETED, 20, version=3), observation("search", EntityState.DELETED, 50, version=3)],
        entity_id=ENTITY_ID, delete_elapsed_ms=10, now_elapsed_ms=80,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.PENDING, "NO_RESURRECTION_WINDOW_OPEN")


@pytest.mark.parametrize(
    ("observations", "delete_elapsed_ms", "now_elapsed_ms", "reason_code"),
    (
        ([], 10, 20, "REQUIRED_OBSERVATION_MISSING"),
        ([observation("search", EntityState.ACTIVE, 20, version=3)], 10, 20, "DELETION_NOT_OBSERVED"),
        ([observation("search", EntityState.DELETED, 20, version=3)], None, 20, "DELETE_EVIDENCE_MISSING"),
        ([observation("search", EntityState.DELETED, 20, version=3)], 10, 120, "FOLLOW_UP_OBSERVATION_MISSING"),
        ([observation("search", EntityState.DELETED, 20, version=3), observation("search", EntityState.UNKNOWN, 30, availability=Availability.UNAVAILABLE)], 10, 120, "FOLLOW_UP_OBSERVATION_UNAVAILABLE"),
        ([observation("search", EntityState.DELETED, 20, version=3), observation("search", EntityState.UNKNOWN, 30, version=3)], 10, 120, "FOLLOW_UP_OBSERVATION_UNKNOWN"),
    ),
)
def test_requires_real_delete_and_follow_up_evidence(observations, delete_elapsed_ms, now_elapsed_ms, reason_code):
    result = evaluate_no_resurrection(
        policy(), observations, entity_id=ENTITY_ID,
        delete_elapsed_ms=delete_elapsed_ms, now_elapsed_ms=now_elapsed_ms,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.INCONCLUSIVE, reason_code)


def test_active_before_verified_deletion_does_not_fail_no_resurrection():
    result = evaluate_no_resurrection(
        policy(),
        [
            observation("search", EntityState.ACTIVE, 15, version=2),
            observation("search", EntityState.DELETED, 20, version=3),
            observation("search", EntityState.DELETED, 121, version=3),
        ],
        entity_id=ENTITY_ID, delete_elapsed_ms=10, now_elapsed_ms=121,
    )

    assert result.status == VerdictStatus.PASS


@pytest.mark.parametrize(
    ("definition", "capabilities", "reason_code"),
    (
        (policy(enabled=False), (), "RULE_NOT_ENABLED"),
        (policy(required_capabilities=("EVENT_RELEASE",)), (), "SKIPPED_UNSUPPORTED_CAPABILITY"),
    ),
)
def test_skips_disabled_or_unsupported_rule(definition, capabilities, reason_code):
    result = evaluate_no_resurrection(
        definition, [], entity_id=ENTITY_ID, delete_elapsed_ms=10, now_elapsed_ms=10, capabilities=capabilities,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.SKIPPED, reason_code)
