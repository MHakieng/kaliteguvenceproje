from datetime import UTC, datetime

import pytest
from apps.evaluations.oracle.recovery import evaluate_recovery_consistency
from common.schemas import (
    Availability,
    EntityId,
    EntityState,
    NormalizedObservation,
    RunId,
    VerdictStatus,
)

RUN_ID = RunId("run-r5")
ENTITY_ID = EntityId("entity-r5")


class FakeClock:
    def __init__(self, elapsed_ms):
        self.elapsed_ms = elapsed_ms

    def advance(self, elapsed_ms):
        self.elapsed_ms += elapsed_ms


def policy(*, scope=("search",), deadline_ms=100, enabled=True, required_capabilities=()):
    return {
        "components": ["primary", "cache", "search"],
        "rules": [{
            "code": "RECOVERY_CONSISTENCY",
            "enabled": enabled,
            "scope": list(scope),
            "deadline_ms": deadline_ms,
            "required_capabilities": list(required_capabilities),
        }],
    }


def observation(component, version, elapsed_ms, *, state=None, availability=Availability.AVAILABLE, entity_id=ENTITY_ID):
    state = EntityState.UNKNOWN if availability == Availability.UNAVAILABLE else state or EntityState.ACTIVE
    return NormalizedObservation(
        RUN_ID, entity_id, component, datetime(2026, 1, 1, tzinfo=UTC), elapsed_ms,
        availability, state, version, raw_evidence_ref=f"evidence:{component}:{elapsed_ms}",
    )


def evaluate(definition, observations, *, clock, fault_applied=True, restore_acknowledged=True, restore_elapsed_ms=10, **kwargs):
    return evaluate_recovery_consistency(
        definition,
        observations,
        entity_id=ENTITY_ID,
        expected_version=2,
        fault_applied=fault_applied,
        restore_acknowledged=restore_acknowledged,
        restore_elapsed_ms=restore_elapsed_ms,
        now_elapsed_ms=clock.elapsed_ms,
        **kwargs,
    )


def test_restore_ack_starts_fake_clock_and_all_components_converge_in_time():
    clock = FakeClock(110)

    result = evaluate(
        policy(scope=("primary", "search")),
        [observation("primary", 2, 80), observation("search", 3, 110)],
        clock=clock,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.PASS, "ALL_COMPONENTS_RECOVERED_BY_DEADLINE")
    assert result.evidence_refs == ("evidence:primary:80", "evidence:search:110")


def test_stale_view_after_restore_deadline_is_a_confirmed_failure():
    clock = FakeClock(50)
    observations = [observation("primary", 2, 30), observation("search", 1, 50)]

    assert evaluate(policy(scope=("primary", "search")), observations, clock=clock).status == VerdictStatus.PENDING
    clock.advance(61)
    observations.append(observation("search", 1, clock.elapsed_ms))

    result = evaluate(policy(scope=("primary", "search")), observations, clock=clock)

    assert (result.status, result.reason_code) == (VerdictStatus.FAIL, "RECOVERY_DEADLINE_EXCEEDED")


@pytest.mark.parametrize(
    ("fault_applied", "restore_acknowledged", "restore_elapsed_ms", "reason_code"),
    (
        (None, True, 10, "FAULT_CONTROL_EVIDENCE_MISSING"),
        (True, None, 10, "RESTORE_CONTROL_EVIDENCE_MISSING"),
        (True, True, None, "RECOVERY_EVIDENCE_MISSING"),
    ),
)
def test_unproven_recovery_controls_cannot_produce_product_pass_or_fail(
    fault_applied, restore_acknowledged, restore_elapsed_ms, reason_code,
):
    result = evaluate(
        policy(),
        [observation("search", 2, 20)],
        clock=FakeClock(20),
        fault_applied=fault_applied,
        restore_acknowledged=restore_acknowledged,
        restore_elapsed_ms=restore_elapsed_ms,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.INCONCLUSIVE, reason_code)


@pytest.mark.parametrize(
    ("observations", "reason_code"),
    (
        ([], "REQUIRED_OBSERVATION_MISSING"),
        ([observation("search", None, 20, availability=Availability.UNAVAILABLE)], "REQUIRED_OBSERVATION_UNAVAILABLE"),
        ([observation("search", None, 20)], "EXPECTED_VERSION_UNAVAILABLE"),
        ([observation("search", 2, 120)], "DEADLINE_STATE_NOT_OBSERVED"),
    ),
)
def test_missing_or_non_definitive_recovery_observations_are_not_failures(observations, reason_code):
    result = evaluate(policy(), observations, clock=FakeClock(120))

    assert (result.status, result.reason_code) == (VerdictStatus.INCONCLUSIVE, reason_code)


@pytest.mark.parametrize(
    ("definition", "fault_applied", "restore_acknowledged", "capabilities", "reason_code"),
    (
        (policy(enabled=False), True, True, (), "RULE_NOT_ENABLED"),
        (policy(required_capabilities=("EVENT_RELEASE",)), True, True, (), "SKIPPED_UNSUPPORTED_CAPABILITY"),
        (policy(), False, True, (), "FAULT_NOT_APPLIED"),
        (policy(), True, False, (), "RESTORE_NOT_ACKNOWLEDGED"),
    ),
)
def test_inapplicable_recovery_rule_is_skipped(definition, fault_applied, restore_acknowledged, capabilities, reason_code):
    result = evaluate(
        definition,
        [],
        clock=FakeClock(10),
        fault_applied=fault_applied,
        restore_acknowledged=restore_acknowledged,
        capabilities=capabilities,
    )

    assert (result.status, result.reason_code) == (VerdictStatus.SKIPPED, reason_code)
