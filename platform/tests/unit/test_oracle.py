import inspect

import pytest
from apps.evaluations.oracle import RunVerdict, aggregate_rule_verdicts
from common.schemas import RuleVerdict, VerdictStatus


def verdict(status, rule_code="R1"):
    return RuleVerdict(rule_code, status, f"{rule_code}_{status.value}", (f"evidence:{rule_code}",))


@pytest.mark.parametrize(
    ("statuses", "expected_status", "reason_code"),
    (
        ((), VerdictStatus.INCONCLUSIVE, "NO_RULE_VERDICTS"),
        ((VerdictStatus.PASS,), VerdictStatus.PASS, "ALL_APPLICABLE_RULES_PASS"),
        ((VerdictStatus.PASS, VerdictStatus.SKIPPED), VerdictStatus.PASS, "ALL_APPLICABLE_RULES_PASS"),
        ((VerdictStatus.SKIPPED,), VerdictStatus.SKIPPED, "ALL_APPLICABLE_RULES_SKIPPED"),
        ((VerdictStatus.SKIPPED, VerdictStatus.SKIPPED), VerdictStatus.SKIPPED, "ALL_APPLICABLE_RULES_SKIPPED"),
        ((VerdictStatus.PENDING,), VerdictStatus.PENDING, "RULE_EVALUATION_PENDING"),
        ((VerdictStatus.PENDING, VerdictStatus.SKIPPED), VerdictStatus.PENDING, "RULE_EVALUATION_PENDING"),
        ((VerdictStatus.INCONCLUSIVE,), VerdictStatus.INCONCLUSIVE, "REQUIRED_RULE_INCONCLUSIVE"),
        ((VerdictStatus.INCONCLUSIVE, VerdictStatus.PENDING), VerdictStatus.INCONCLUSIVE, "REQUIRED_RULE_INCONCLUSIVE"),
        ((VerdictStatus.FAIL,), VerdictStatus.FAIL, "RULE_FAILURE"),
        ((VerdictStatus.FAIL, VerdictStatus.PASS, VerdictStatus.PENDING, VerdictStatus.INCONCLUSIVE), VerdictStatus.FAIL, "RULE_FAILURE"),
    ),
)
def test_aggregation_precedence(statuses, expected_status, reason_code):
    result = aggregate_rule_verdicts(verdict(status, f"R{index}") for index, status in enumerate(statuses, start=1))

    assert result == RunVerdict(expected_status, reason_code)


def test_aggregation_is_order_independent_and_deterministic():
    verdicts = (
        verdict(VerdictStatus.SKIPPED, "R5"),
        verdict(VerdictStatus.PENDING, "R2"),
        verdict(VerdictStatus.PASS, "R1"),
    )

    assert aggregate_rule_verdicts(verdicts) == aggregate_rule_verdicts(reversed(verdicts))
    assert aggregate_rule_verdicts(verdicts) == aggregate_rule_verdicts(verdicts)


def test_oracle_core_only_accepts_rule_verdicts_not_execution_state():
    assert tuple(inspect.signature(aggregate_rule_verdicts).parameters) == ("verdicts",)
    assert "django" not in inspect.getsource(aggregate_rule_verdicts).lower()


def test_execution_error_cannot_be_implicitly_mapped_to_product_fail():
    result = aggregate_rule_verdicts((verdict(VerdictStatus.PASS),))

    assert result.status == VerdictStatus.PASS
    with pytest.raises(TypeError, match="execution_state"):
        aggregate_rule_verdicts((verdict(VerdictStatus.PASS),), execution_state="ERROR")
