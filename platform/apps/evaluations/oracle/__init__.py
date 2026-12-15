"""Pure LIFE-Oracle contracts and run-level aggregation."""

from .aggregate import aggregate_rule_verdicts
from .base import RunVerdict

__all__ = ("RunVerdict", "aggregate_rule_verdicts")
