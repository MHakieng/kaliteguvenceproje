"""Opt-in delta debugging for reproducible failure stories.

The supplied replayer must execute each candidate with the normal worker and
return the violation class observed in that new run.  This module never treats
timeline trimming as a reproduced failure.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from django.conf import settings


class MinimalFailureDisabled(RuntimeError):
    """Raised while the optional minimizer feature flag is disabled."""


@dataclass(frozen=True)
class ViolationClass:
    """The stable policy-violation identity a candidate must reproduce."""

    rule_code: str
    verdict: str = "FAIL"


@dataclass(frozen=True)
class ReductionAttempt:
    """One real candidate replay result, retained for an auditable story."""

    retained_indices: tuple[int, ...]
    reproduced: bool


@dataclass(frozen=True)
class MinimalFailureStory:
    """A bounded delta-debugging result; it does not claim global optimality."""

    violation: ViolationClass
    original_event_count: int
    retained_indices: tuple[int, ...]
    retained_events: tuple[object, ...]
    attempts: tuple[ReductionAttempt, ...]
    stop_reason: str

    @property
    def reduced_event_count(self) -> int:
        return len(self.retained_events)

    @property
    def complete(self) -> bool:
        return self.stop_reason == "COMPLETE"


def minimize_failure_story(
    events: Sequence[object],
    violation: ViolationClass,
    replay_candidate: Callable[[tuple[object, ...]], ViolationClass | None],
    *,
    max_attempts: int | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> MinimalFailureStory:
    """Remove event groups only after a fresh candidate replay reproduces a violation.

    ``max_attempts`` is a hard upper bound on candidate executions.  The
    caller may stop before the next candidate through ``cancelled``; in either
    bounded outcome the latest verified candidate is returned without claiming
    a minimal result.
    """

    if not settings.MINIMAL_FAILURE_STORY_ENABLED:
        raise MinimalFailureDisabled("Minimal Failure Story is disabled.")
    if not events:
        raise ValueError("A failure story requires at least one event.")
    budget = settings.MINIMAL_FAILURE_STORY_MAX_ATTEMPTS if max_attempts is None else max_attempts
    if budget < 1:
        raise ValueError("max_attempts must be positive.")

    selected = tuple(enumerate(events))
    attempts: list[ReductionAttempt] = []
    granularity = 2
    cancelled = cancelled or (lambda: False)

    while len(selected) > 1:
        reduced = False
        for removed in _partitions(selected, granularity):
            if cancelled():
                return _result(violation, events, selected, attempts, "CANCELLED")
            if len(attempts) >= budget:
                return _result(violation, events, selected, attempts, "BUDGET_EXHAUSTED")
            removed_indices = {index for index, _ in removed}
            candidate = tuple(item for item in selected if item[0] not in removed_indices)
            reproduced = replay_candidate(tuple(event for _, event in candidate)) == violation
            attempts.append(ReductionAttempt(tuple(index for index, _ in candidate), reproduced))
            if reproduced:
                selected = candidate
                granularity = max(2, granularity - 1)
                reduced = True
                break
        if reduced:
            continue
        if granularity >= len(selected):
            return _result(violation, events, selected, attempts, "COMPLETE")
        granularity = min(len(selected), granularity * 2)
    return _result(violation, events, selected, attempts, "COMPLETE")


def _partitions(
    events: tuple[tuple[int, object], ...], granularity: int,
) -> tuple[tuple[tuple[int, object], ...], ...]:
    size, remainder = divmod(len(events), granularity)
    start = 0
    partitions = []
    for index in range(granularity):
        width = size + (1 if index < remainder else 0)
        if width:
            partitions.append(events[start:start + width])
            start += width
    return tuple(partitions)


def _result(
    violation: ViolationClass,
    events: Sequence[object],
    selected: tuple[tuple[int, object], ...],
    attempts: list[ReductionAttempt],
    stop_reason: str,
) -> MinimalFailureStory:
    return MinimalFailureStory(
        violation=violation,
        original_event_count=len(events),
        retained_indices=tuple(index for index, _ in selected),
        retained_events=tuple(event for _, event in selected),
        attempts=tuple(attempts),
        stop_reason=stop_reason,
    )
