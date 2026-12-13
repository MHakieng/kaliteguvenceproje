from dataclasses import dataclass
from time import sleep

from common.clocks import (
    deadline_ns,
    deadline_reached,
    elapsed_ms,
    monotonic_now_ns,
    remaining_seconds,
)
from common.schemas import Availability

from .observation import (
    TRANSIENT_OBSERVATION_ERRORS,
    capture_observations,
    condition_matches,
)

_DEFAULT_INTERVAL_MS = 100
_DEFAULT_TIMEOUT_MS = 5_000
_MAX_ATTEMPTS = 256
_TIMING_FIELDS = {
    "ENTITY_ABSENT": {"DELETE_PROPAGATION"},
    "SEARCH_DELETED": {"DELETE_PROPAGATION"},
    "CACHE_DELETED": {"DELETE_PROPAGATION"},
    "PROJECTIONS_CONVERGED": {"CONVERGENCE_DEADLINE", "RECOVERY_CONSISTENCY", "DELETE_PROPAGATION"},
}


@dataclass(frozen=True)
class PollResult:
    output: dict
    error_code: str = ""


def wait_for_time(deadline, keep_lease, *, clock=monotonic_now_ns, pause=sleep):
    while not deadline_reached(deadline, clock()):
        if not keep_lease():
            return False
        pause(min(5, remaining_seconds(deadline, clock())))
    return True


def poll_observations(
    adapter, entity, params, run_id, *, policy, deleted, instrumented, run_started_ns, run_deadline,
    mutation_ns, publish, keep_lease, request_budget, clock=monotonic_now_ns, pause=sleep,
) -> PollResult:
    start = clock()
    condition = params.get("condition")
    scopes = {"ENTITY_ABSENT": ("primary",), "SEARCH_DELETED": ("search",), "CACHE_DELETED": ("cache",)}
    components = scopes.get(condition, policy["components"] if condition else params["components"])
    rules = [
        rule for rule in policy.get("rules", ())
        if rule["enabled"] and set(components).intersection(rule.get("scope", policy["components"]))
    ]
    deadlines = [
        rule.get("deadline_ms", rule.get("params", {}).get("deadline_ms"))
        for rule in rules if rule["code"] in _TIMING_FIELDS.get(condition, ())
        and (deleted or condition != "PROJECTIONS_CONVERGED" or rule["code"] != "DELETE_PROPAGATION")
    ]
    policy_ms = min((ms for ms in deadlines if ms is not None), default=None)
    policy_deadline = (
        deadline_ns(start if mutation_ns is None else mutation_ns, policy_ms) if policy_ms is not None else None
    )
    if condition:
        fallback = _DEFAULT_TIMEOUT_MS if policy_deadline is None else max(0, elapsed_ms(start, policy_deadline))
        duration = params.get("timeout_ms", fallback)
    else:
        windows = [params["window_ms"]]
        for rule in rules:
            window = rule.get("observation_window_ms", rule.get("params", {}).get("observation_window_ms"))
            if window is not None:
                windows.append(window)
        duration = min(windows)
    deadline = min(run_deadline, deadline_ns(start, duration))
    interval = params.get("poll_interval_ms", _DEFAULT_INTERVAL_MS)
    total = attempts = 0
    unavailable = False
    last_error = ""

    def result(status, error=""):
        return PollResult({
            "poll_status": status, "observations": total, "attempts": attempts, "elapsed_ms": elapsed_ms(start, clock()),
            "last_observation_error": last_error or None,
        }, error)

    with request_budget(deadline):
        while attempts < _MAX_ATTEMPTS and not deadline_reached(deadline, clock()):
            observations, last_error = capture_observations(
                adapter, entity, components, run_id, read=not instrumented or condition == "ENTITY_ABSENT",
                run_started_ns=run_started_ns, deadline=deadline, clock=clock,
            )
            sampled_at = clock()
            attempts += 1
            total += len(observations)
            unavailable = any(row.availability == Availability.UNAVAILABLE for row in observations)
            if not publish(observations, result("PENDING").output):
                return result("INTERRUPTED", "WORKER_LEASE_LOST")
            if last_error and last_error not in TRANSIENT_OBSERVATION_ERRORS:
                return result("OBSERVATION_ERROR", last_error)
            if condition and condition_matches(condition, observations, components, entity, deleted=deleted):
                if deadline_reached(run_deadline, sampled_at):
                    return result("RUN_TIMEOUT", "RUN_TIMEOUT")
                if sampled_at > deadline or policy_deadline is not None and sampled_at > policy_deadline:
                    return result("MATCHED_AFTER_DEADLINE")
                return result("MATCHED")
            if attempts == _MAX_ATTEMPTS:
                break
            if not wait_for_time(min(deadline, deadline_ns(sampled_at, interval)), keep_lease, clock=clock, pause=pause):
                return result("INTERRUPTED", "WORKER_LEASE_LOST")

    if deadline_reached(run_deadline, clock()):
        return result("RUN_TIMEOUT", "RUN_TIMEOUT")
    if not deadline_reached(deadline, clock()):
        return result("POLL_LIMIT_REACHED", "POLL_LIMIT_REACHED")
    if unavailable:
        return result("OBSERVATION_UNAVAILABLE")
    return result("DEADLINE_EXCEEDED" if condition else "WINDOW_ELAPSED")
