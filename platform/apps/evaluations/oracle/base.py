"""Value objects shared by pure LIFE-Oracle functions.

This module deliberately depends only on the common, ORM-independent schema
contracts. Rule-specific evaluators and Django persistence are added by later
tasks.
"""

from dataclasses import dataclass

from common.schemas import VerdictStatus


@dataclass(frozen=True)
class RunVerdict:
    """The deterministic aggregate of a run's individual rule verdicts."""

    status: VerdictStatus
    reason_code: str
