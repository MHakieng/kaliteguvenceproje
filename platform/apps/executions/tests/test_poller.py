from contextlib import nullcontext
from datetime import UTC, datetime

import httpx
import pytest
from apps.executions.services.poller import poll_observations
from common.errors import DataJourneyError, ErrorCode
from common.http import LocalHTTPClient
from common.schemas import (
    Availability,
    EntityId,
    EntityRef,
    EntityState,
    NormalizedObservation,
    RunId,
)

RUN_ID = RunId("run")
ENTITY = EntityRef(EntityId("profile"), 2)
POLICY = {
    "components": ["search"],
    "rules": [{"code": "CONVERGENCE_DEADLINE", "enabled": True, "deadline_ms": 200, "scope": ["search"]}],
}


class FakeClock:
    def __init__(self):
        self.ns = 0

    def now(self):
        return self.ns

    def pause(self, seconds):
        self.ns += round(seconds * 1_000_000_000)


def _poll(responses, *, params=None, policy=POLICY, budget_ms=2000):
    clock = FakeClock()
    samples = []

    class Adapter:
        def observe_component(self, entity, component, *, run_id):
            availability, state, version, latency = next(responses)
            clock.pause(latency)
            if availability is None:
                raise DataJourneyError(ErrorCode.TIMEOUT, "Temporary transport timeout.")
            return NormalizedObservation(
                run_id, entity.entity_id, component, datetime(2026, 1, 1, tzinfo=UTC),
                0, availability, state, version,
            )

    def publish(observations, output):
        assert output["poll_status"] == "PENDING"
        samples.extend(observations)
        return True

    result = poll_observations(
        Adapter(), ENTITY, params or {"condition": "PROJECTIONS_CONVERGED", "timeout_ms": 500, "poll_interval_ms": 100},
        RUN_ID, policy=policy, deleted=False, instrumented=True, run_started_ns=0, run_deadline=budget_ms * 1_000_000,
        mutation_ns=0, publish=publish, keep_lease=lambda: True, request_budget=lambda deadline: nullcontext(),
        clock=clock.now, pause=clock.pause,
    )
    return result, samples


@pytest.mark.parametrize(("stale_rounds", "status"), [(1, "MATCHED"), (3, "MATCHED_AFTER_DEADLINE")])
def test_poll_uses_policy_cutoff_without_losing_late_convergence(stale_rounds, status):
    stale = (Availability.AVAILABLE, EntityState.ACTIVE, 1, 0)
    current = (Availability.AVAILABLE, EntityState.ACTIVE, 2, 0)
    result, samples = _poll(iter([stale] * stale_rounds + [current]))
    assert result.output["poll_status"] == status and not result.error_code
    assert [row.elapsed_ms for row in samples] == [i * 100 for i in range(stale_rounds + 1)]
    assert samples[-1].entity_version == 2


def test_response_finishing_after_step_deadline_is_retained_but_not_timely():
    result, samples = _poll(
        iter([(Availability.AVAILABLE, EntityState.ACTIVE, 2, 0.15)]),
        params={"condition": "PROJECTIONS_CONVERGED", "timeout_ms": 100, "poll_interval_ms": 25},
    )
    assert result.output["poll_status"] == "MATCHED_AFTER_DEADLINE"
    assert samples[0].elapsed_ms == 150


def test_deadline_and_transport_timeout_are_distinct():
    params = {"condition": "PROJECTIONS_CONVERGED", "timeout_ms": 200, "poll_interval_ms": 100}
    stale = (Availability.AVAILABLE, EntityState.ACTIVE, 1, 0)
    result, samples = _poll(iter([stale] * 2), params=params)
    assert result.output["poll_status"] == "DEADLINE_EXCEEDED"
    assert [row.entity_version for row in samples] == [1, 1]
    result, samples = _poll(iter([(None, None, None, 0)] * 2), params=params)
    assert result.output["poll_status"] == "OBSERVATION_UNAVAILABLE"
    assert result.output["last_observation_error"] == "TIMEOUT"
    assert [(row.availability, row.state) for row in samples] == [(Availability.UNAVAILABLE, EntityState.UNKNOWN)] * 2


def test_observation_window_and_global_budget_are_bounded():
    stale = (Availability.AVAILABLE, EntityState.ACTIVE, 1, 0)
    result, samples = _poll(
        iter([stale] * 2), params={"components": ["search"], "window_ms": 180, "poll_interval_ms": 100},
    )
    assert result.output["poll_status"] == "WINDOW_ELAPSED"
    assert len(samples) == 2
    result, samples = _poll(iter([stale] * 2), budget_ms=150)
    assert result.error_code == "RUN_TIMEOUT" and result.output["elapsed_ms"] == 150
    assert len(samples) == 2


def test_timeout_at_window_deadline_is_not_an_unavailable_observation():
    result, samples = _poll(
        iter([(None, None, None, 0.2)]),
        params={"components": ["search"], "window_ms": 200, "poll_interval_ms": 100},
    )

    assert result.output["poll_status"] == "WINDOW_ELAPSED"
    assert not samples


def test_poll_attempt_limit_and_zero_timeout():
    stale = (Availability.AVAILABLE, EntityState.ACTIVE, 1, 0)
    params = {"condition": "PROJECTIONS_CONVERGED", "timeout_ms": 2_000, "poll_interval_ms": 1}
    result, samples = _poll(iter([stale] * 256), params=params)
    assert result.error_code == "POLL_LIMIT_REACHED" and len(samples) == 256
    result, samples = _poll(iter([]), params=params | {"timeout_ms": 0})
    assert result.output["poll_status"] == "DEADLINE_EXCEEDED" and not samples


def test_http_client_clamps_attempt_timeout_and_stops_after_deadline(monkeypatch):
    monkeypatch.setenv("SUT_REFERENCE_PORT", "8001")
    clock = FakeClock()
    monkeypatch.setattr("common.http.monotonic_now_ns", clock.now)
    timeouts = []

    def respond(request):
        timeouts.append(request.extensions["timeout"]["read"])
        return httpx.Response(200)

    with LocalHTTPClient(transport=httpx.MockTransport(respond), deadline=1_000_000_000) as client:
        with client.limit_deadline(250_000_000):
            client.request("GET", "http://127.0.0.1:8001/health/")
            clock.pause(0.25)
            with pytest.raises(DataJourneyError, match="deadline expired"):
                client.request("GET", "http://127.0.0.1:8001/health/")
        client.request("GET", "http://127.0.0.1:8001/health/")
    assert timeouts == [0.25, 0.75]
