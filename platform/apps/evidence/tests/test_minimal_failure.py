import pytest
from django.test import override_settings

from apps.evidence.services.minimal_failure import (
    MinimalFailureDisabled,
    ViolationClass,
    minimize_failure_story,
)

pytestmark = pytest.mark.django_db


@override_settings(MINIMAL_FAILURE_STORY_ENABLED=True, MINIMAL_FAILURE_STORY_MAX_ATTEMPTS=20)
def test_delta_debugging_replays_candidates_and_keeps_only_the_reproducing_story():
    violation = ViolationClass("NO_RESURRECTION")
    replayed = []

    def replay_candidate(events):
        replayed.append(events)
        return violation if {"create", "delete", "release"}.issubset(events) else None

    story = minimize_failure_story(
        ("reset", "create", "noise-a", "delete", "noise-b", "release", "cleanup"),
        violation,
        replay_candidate,
    )

    assert story.complete
    assert story.original_event_count == 7
    assert story.retained_events == ("create", "delete", "release")
    assert story.reduced_event_count == 3
    assert replayed and all(
        attempt.reproduced == ({"create", "delete", "release"}.issubset(replayed[index]))
        for index, attempt in enumerate(story.attempts)
    )
    assert any(attempt.reproduced for attempt in story.attempts)


@override_settings(MINIMAL_FAILURE_STORY_ENABLED=True, MINIMAL_FAILURE_STORY_MAX_ATTEMPTS=20)
def test_minimizer_stops_at_budget_or_cancel_without_claiming_a_minimum():
    violation = ViolationClass("NO_STALE_OVERWRITE")
    no_failure = lambda events: None

    budget = minimize_failure_story(("a", "b", "c"), violation, no_failure, max_attempts=1)
    cancelled = minimize_failure_story(("a", "b", "c"), violation, no_failure, cancelled=lambda: True)

    assert budget.stop_reason == "BUDGET_EXHAUSTED" and not budget.complete and len(budget.attempts) == 1
    assert cancelled.stop_reason == "CANCELLED" and not cancelled.complete and not cancelled.attempts


def test_minimizer_is_disabled_by_default():
    with pytest.raises(MinimalFailureDisabled, match="disabled"):
        minimize_failure_story(("a",), ViolationClass("NO_RESURRECTION"), lambda events: None)
