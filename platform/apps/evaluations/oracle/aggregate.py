"""Deterministic, ORM-independent run-level LIFE-Oracle aggregation."""

from collections.abc import Iterable

from common.schemas import RuleVerdict, VerdictStatus

from .base import RunVerdict

_REASON_CODES = {
    VerdictStatus.FAIL: "RULE_FAILURE",
    VerdictStatus.INCONCLUSIVE: "REQUIRED_RULE_INCONCLUSIVE",
    VerdictStatus.PENDING: "RULE_EVALUATION_PENDING",
    VerdictStatus.PASS: "ALL_APPLICABLE_RULES_PASS",
    VerdictStatus.SKIPPED: "ALL_APPLICABLE_RULES_SKIPPED",
}
_EMPTY_REASON_CODE = "NO_RULE_VERDICTS"


def aggregate_rule_verdicts(verdicts: Iterable[RuleVerdict]) -> RunVerdict:
    """Aggregate completed rule evaluations without inspecting execution state.

    The technical architecture requires each rule to remain independently
    visible. A confirmed rule failure therefore wins. Without one, missing
    required evidence is inconclusive; an otherwise unresolved permitted
    observation window is pending. Skipped rules are inapplicable, so they do
    not prevent PASS when every applicable rule passed. With no rule verdict,
    there is no evidence for a PASS or FAIL decision.
    """

    statuses = frozenset(verdict.status for verdict in verdicts)
    if not statuses:
        return RunVerdict(VerdictStatus.INCONCLUSIVE, _EMPTY_REASON_CODE)

    for status in (
        VerdictStatus.FAIL,
        VerdictStatus.INCONCLUSIVE,
        VerdictStatus.PENDING,
        VerdictStatus.PASS,
        VerdictStatus.SKIPPED,
    ):
        if status in statuses:
            return RunVerdict(status, _REASON_CODES[status])

    raise ValueError("Rule verdict contains an unsupported status.")
