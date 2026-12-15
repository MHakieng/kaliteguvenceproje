from datetime import UTC, datetime

import pytest
from apps.evaluations.oracle.convergence import evaluate_convergence_deadline
from apps.evaluations.oracle.delete_propagation import evaluate_delete_propagation
from common.schemas import (
    Availability,
    EntityId,
    EntityState,
    NormalizedObservation,
    RunId,
    VerdictStatus,
)

RUN_ID = RunId("run-1")
ENTITY_ID = EntityId("entity-1")


def policy(rule_code, *, scope=("primary", "search"), deadline_ms=100, enabled=True, required_capabilities=()):
    return {
        "components": ["primary", "cache", "search"],
        "rules": [{
            "code": rule_code,
            "enabled": enabled,
            "scope": list(scope),
            "deadline_ms": deadline_ms,
            "required_capabilities": list(required_capabilities),
        }],
    }


def observation(component, state, elapsed_ms, *, version=None, availability=Availability.AVAILABLE, entity_id=ENTITY_ID):
    return NormalizedObservation(
        RUN_ID, entity_id, component, datetime(2026, 1, 1, tzinfo=UTC), elapsed_ms,
        availability, state, version, raw_evidence_ref=f"evidence:{component}:{elapsed_ms}",
    )


def test_delete_propagation_passes_for_deleted_and_absent_views_at_deadline():
    result = evaluate_delete_propagation(
        policy("DELETE_PROPAGATION"),
        [observation("primary", EntityState.DELETED, 110), observation("search", EntityState.ABSENT, 110)],
        entity_id=ENTITY_ID, delete_elapsed_ms=10, now_elapsed_ms=110,
    )

    assert result.status == VerdictStatus.PASS
    assert result.reason_code == "ALL_COMPONENTS_CLEARED_BY_DEADLINE"
    assert result.evidence_refs == ("evidence:primary:110", "evidence:search:110")


def test_delete_propagation_fails_only_for_accessible_active_view_after_deadline():
    result = evaluate_delete_propagation(
        policy("DELETE_PROPAGATION"),
        [observation("primary", EntityState.DELETED, 80), observation("search", EntityState.ACTIVE, 111)],
        entity_id=ENTITY_ID, delete_elapsed_ms=10, now_elapsed_ms=111,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.FAIL, "ACTIVE_AFTER_DELETE_DEADLINE")


def test_delete_propagation_is_pending_inside_allowed_window():
    result = evaluate_delete_propagation(
        policy("DELETE_PROPAGATION"),
        [observation("primary", EntityState.ACTIVE, 50), observation("search", EntityState.ACTIVE, 50)],
        entity_id=ENTITY_ID, delete_elapsed_ms=10, now_elapsed_ms=50,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.PENDING, "DELETE_PROPAGATION_WINDOW_OPEN")


@pytest.mark.parametrize(
    ("observations", "delete_elapsed_ms", "reason_code"),
    (
        ([], 10, "REQUIRED_OBSERVATION_MISSING"),
        ([observation("primary", EntityState.DELETED, 40)], 10, "REQUIRED_OBSERVATION_MISSING"),
        ([observation("primary", EntityState.DELETED, 40), observation("search", EntityState.UNKNOWN, 40, availability=Availability.UNAVAILABLE)], 10, "REQUIRED_OBSERVATION_UNAVAILABLE"),
        ([observation("primary", EntityState.DELETED, 40), observation("search", EntityState.UNKNOWN, 40)], 10, "REQUIRED_OBSERVATION_UNKNOWN"),
        ([observation("primary", EntityState.DELETED, 40), observation("search", EntityState.ABSENT, 40)], None, "DELETE_EVIDENCE_MISSING"),
    ),
)
def test_delete_propagation_preserves_missing_and_unavailable_evidence(observations, delete_elapsed_ms, reason_code):
    result = evaluate_delete_propagation(
        policy("DELETE_PROPAGATION"), observations, entity_id=ENTITY_ID, delete_elapsed_ms=delete_elapsed_ms, now_elapsed_ms=40,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.INCONCLUSIVE, reason_code)


@pytest.mark.parametrize(
    ("definition", "capabilities", "reason_code"),
    (
        (policy("DELETE_PROPAGATION", enabled=False), (), "RULE_NOT_ENABLED"),
        (policy("DELETE_PROPAGATION", required_capabilities=("COMPONENT_OBSERVATION",)), (), "SKIPPED_UNSUPPORTED_CAPABILITY"),
    ),
)
def test_delete_propagation_skips_disabled_or_unsupported_rules(definition, capabilities, reason_code):
    result = evaluate_delete_propagation(
        definition, [], entity_id=ENTITY_ID, delete_elapsed_ms=10, now_elapsed_ms=10, capabilities=capabilities,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.SKIPPED, reason_code)


def test_convergence_passes_when_all_views_reach_expected_version_by_deadline():
    result = evaluate_convergence_deadline(
        policy("CONVERGENCE_DEADLINE"),
        [observation("primary", EntityState.ACTIVE, 100, version=2), observation("search", EntityState.ACTIVE, 110, version=3)],
        entity_id=ENTITY_ID, expected_version=2, update_elapsed_ms=10, now_elapsed_ms=110,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.PASS, "ALL_COMPONENTS_CONVERGED_BY_DEADLINE")


@pytest.mark.parametrize(
    "observations",
    (
        [observation("primary", EntityState.ACTIVE, 50, version=2), observation("search", EntityState.ACTIVE, 111, version=1)],
        [observation("primary", EntityState.ACTIVE, 50, version=2), observation("search", EntityState.ACTIVE, 111, version=2)],
    ),
)
def test_convergence_fails_when_stale_or_target_version_is_observed_after_deadline(observations):
    result = evaluate_convergence_deadline(
        policy("CONVERGENCE_DEADLINE"), observations, entity_id=ENTITY_ID,
        expected_version=2, update_elapsed_ms=10, now_elapsed_ms=111,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.FAIL, "CONVERGENCE_DEADLINE_EXCEEDED")


def test_convergence_is_pending_inside_allowed_window():
    result = evaluate_convergence_deadline(
        policy("CONVERGENCE_DEADLINE"),
        [observation("primary", EntityState.ACTIVE, 50, version=2), observation("search", EntityState.ACTIVE, 50, version=1)],
        entity_id=ENTITY_ID, expected_version=2, update_elapsed_ms=10, now_elapsed_ms=50,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.PENDING, "CONVERGENCE_WINDOW_OPEN")


@pytest.mark.parametrize(
    ("observations", "expected_version", "update_elapsed_ms", "reason_code"),
    (
        ([], 2, 10, "REQUIRED_OBSERVATION_MISSING"),
        ([observation("primary", EntityState.ACTIVE, 50, version=2)], 2, 10, "REQUIRED_OBSERVATION_MISSING"),
        ([observation("primary", EntityState.ACTIVE, 50, version=2), observation("search", EntityState.UNKNOWN, 50, availability=Availability.UNAVAILABLE)], 2, 10, "REQUIRED_OBSERVATION_UNAVAILABLE"),
        ([observation("primary", EntityState.ACTIVE, 50, version=None), observation("search", EntityState.ACTIVE, 50, version=2)], 2, 10, "EXPECTED_VERSION_UNAVAILABLE"),
        ([observation("primary", EntityState.UNKNOWN, 50, version=2), observation("search", EntityState.ACTIVE, 50, version=2)], 2, 10, "EXPECTED_VERSION_UNAVAILABLE"),
        ([observation("primary", EntityState.ACTIVE, 50, version=2), observation("search", EntityState.ACTIVE, 50, version=2)], None, 10, "UPDATE_EVIDENCE_MISSING"),
    ),
)
def test_convergence_preserves_missing_versions_and_observations(observations, expected_version, update_elapsed_ms, reason_code):
    result = evaluate_convergence_deadline(
        policy("CONVERGENCE_DEADLINE"), observations, entity_id=ENTITY_ID,
        expected_version=expected_version, update_elapsed_ms=update_elapsed_ms, now_elapsed_ms=50,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.INCONCLUSIVE, reason_code)


@pytest.mark.parametrize(
    ("definition", "capabilities", "reason_code"),
    (
        (policy("CONVERGENCE_DEADLINE", enabled=False), (), "RULE_NOT_ENABLED"),
        (policy("CONVERGENCE_DEADLINE", required_capabilities=("READ",)), (), "SKIPPED_UNSUPPORTED_CAPABILITY"),
    ),
)
def test_convergence_skips_disabled_or_unsupported_rules(definition, capabilities, reason_code):
    result = evaluate_convergence_deadline(
        definition, [], entity_id=ENTITY_ID, expected_version=2, update_elapsed_ms=10, now_elapsed_ms=10, capabilities=capabilities,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.SKIPPED, reason_code)
