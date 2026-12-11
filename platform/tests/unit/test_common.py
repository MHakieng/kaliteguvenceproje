import json
import logging
import threading
from dataclasses import replace
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest
from common.clocks import (
    deadline_ns,
    deadline_reached,
    elapsed_ms,
    monotonic_now_ns,
    utc_now,
)
from common.errors import DataJourneyError, ErrorCode
from common.http import LocalHTTPClient
from common.schemas import (
    Availability,
    CorrelationId,
    DeliveryId,
    DeliveryState,
    EntityId,
    EntityRef,
    EntityState,
    EventId,
    EventTraceRecord,
    NormalizedObservation,
    RuleVerdict,
    RunId,
    VerdictStatus,
)
from common.security.redaction import redact_headers


def test_observation_contract_and_json_conversion():
    entity = EntityRef(EntityId("synthetic-1"), 2)
    timestamp = datetime(2026, 12, 11, tzinfo=UTC)
    absent = NormalizedObservation(
        RunId("run-1"), entity.entity_id, "search", timestamp, 20,
        Availability.AVAILABLE, EntityState.ABSENT,
    )
    unavailable = replace(absent, availability=Availability.UNAVAILABLE, state=EntityState.UNKNOWN)
    payload = json.loads(json.dumps(absent.as_payload()))
    assert payload["observed_at_utc"] == "2026-12-11T00:00:00+00:00"
    assert payload["state"] == "ABSENT" and payload["availability"] == "AVAILABLE"
    assert unavailable.state == EntityState.UNKNOWN
    with pytest.raises(ValueError, match="UNKNOWN"):
        replace(absent, availability=Availability.UNAVAILABLE)
    with pytest.raises(ValueError, match="UTC"):
        replace(absent, observed_at_utc=timestamp.replace(tzinfo=None))


def test_event_and_delivery_identifiers_and_verdict():
    event = EventTraceRecord(
        RunId("run-1"), EntityId("entity-1"), EventId("event-1"),
        DeliveryId("delivery-1"), CorrelationId("corr-1"), "UPDATED", "search",
        DeliveryState.DELIVERED, utc_now(),
    )
    repeat = replace(event, delivery_id=DeliveryId("delivery-2"))
    assert event.event_id == repeat.event_id
    assert event.delivery_id != repeat.delivery_id
    verdict = RuleVerdict("R1", VerdictStatus.INCONCLUSIVE, ErrorCode.OBSERVATION_UNAVAILABLE)
    assert verdict.status != VerdictStatus.FAIL


def test_utc_and_monotonic_deadline():
    assert utc_now().tzinfo is UTC
    assert monotonic_now_ns() <= monotonic_now_ns()
    start = 10_000_000
    deadline = deadline_ns(start, 25)
    assert elapsed_ms(start, deadline - 1) == 24
    assert not deadline_reached(deadline, deadline - 1)
    assert deadline_reached(deadline, deadline)
    assert elapsed_ms(start, deadline) == 25
    with pytest.raises(ValueError):
        deadline_ns(start, -1)


@pytest.fixture(autouse=True)
def service_ports(monkeypatch):
    for key in ("PLATFORM_PORT", "SUT_REFERENCE_PORT", "SUT_SECONDARY_PORT"):
        monkeypatch.delenv(key, raising=False)


@pytest.mark.parametrize("host", ["localhost", "LOCALHOST", "127.0.0.1"])
@pytest.mark.parametrize("port", [8000, 8001, 8002])
def test_allowed_targets_are_sent_to_numeric_loopback(host, port):
    def handler(request):
        assert request.url.host == "127.0.0.1"
        assert request.url.port == port
        assert request.extensions["timeout"]["connect"] == 5
        return httpx.Response(404)

    with LocalHTTPClient(transport=httpx.MockTransport(handler)) as client:
        assert client.request("GET", f"http://{host}:{port}/missing").status_code == 404


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com:8001/", "http://localhost:9999/", "http://localhost/",
        "https://localhost:8001/", "file:///tmp/test", "http://localhost:bad/",
        "http://user:secret@localhost:8001/", "http://localhost.example.com:8001/",
        "http://127.1:8001/", "http://2130706433:8001/", "http://localhost.:8001/",
        "http://local%68ost:8001/", "http://[::1]:8001/", "http://[",
        " http://localhost:8001/", "/health/", "http://localhost:8001/#fragment",
    ],
)
def test_disallowed_targets_never_reach_transport(url):
    with (
        LocalHTTPClient(transport=httpx.MockTransport(lambda _: pytest.fail("transport called"))) as client,
        pytest.raises(DataJourneyError) as error,
    ):
        client.request("GET", url)
    assert error.value.code == ErrorCode.TARGET_NOT_ALLOWED


def test_configured_port_and_custom_host_header(monkeypatch):
    monkeypatch.setenv("SUT_REFERENCE_PORT", "8101")
    with LocalHTTPClient(transport=httpx.MockTransport(lambda _: httpx.Response(200))) as client:
        assert client.request("GET", "http://localhost:8101/").status_code == 200
        for url, headers in [
            ("http://localhost:8001/", None),
            ("http://localhost:8101/", {"hOsT": "external.example"}),
        ]:
            with pytest.raises(DataJourneyError) as error:
                client.request("GET", url, headers=headers)
            assert error.value.code == ErrorCode.TARGET_NOT_ALLOWED


def test_redirect_never_reaches_second_target():
    seen = []

    def handler(request):
        seen.append(request.url.host)
        return httpx.Response(302, headers={"Location": "http://example.com:8001/"})

    with (
        LocalHTTPClient(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(DataJourneyError) as error,
    ):
        client.request("GET", "http://localhost:8001/")
    assert seen == ["127.0.0.1"]
    assert error.value.code == ErrorCode.INVALID_RESPONSE


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (httpx.ReadTimeout, ErrorCode.TIMEOUT),
        (httpx.ConnectError, ErrorCode.CONNECTION_ERROR),
        (httpx.RemoteProtocolError, ErrorCode.INVALID_RESPONSE),
    ],
)
def test_transport_errors_have_fixed_messages(source, expected):
    def handler(request):
        raise source("private-token", request=request)

    with (
        LocalHTTPClient(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(DataJourneyError) as error,
    ):
        client.request("GET", "http://localhost:8001/")
    assert error.value.code == expected
    assert "private-token" not in str(error.value)
    assert error.value.__suppress_context__


def test_header_redaction():
    headers = {
        "Authorization": "bearer", "Cookie": "cookie", "X-API-Key": "key",
        "X-Token": "token", "Content-Type": "application/json",
    }
    assert redact_headers(headers) == {
        **dict.fromkeys(("Authorization", "Cookie", "X-API-Key", "X-Token"), "[REDACTED]"),
        "Content-Type": "application/json",
    }


def test_real_transport_ignores_proxy_and_keeps_wire_secrets_out_of_logs(monkeypatch, caplog):
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            received.append((self.headers.get("Authorization"), self.headers.get("Cookie")))
            self.send_response(200)
            self.send_header("Set-Cookie", "sid=private-response-cookie")
            self.end_headers()

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        port = server.server_port
        monkeypatch.setenv("SUT_REFERENCE_PORT", str(port))
        monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
        monkeypatch.setenv("NO_PROXY", "")
        caplog.set_level(logging.DEBUG)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            with LocalHTTPClient() as client:
                url = f"http://localhost:{port}/?token=private-query"
                headers = {"Authorization": "private-auth", "X-API-Key": "private-api"}
                assert client.request("GET", url, headers=headers).status_code == 200
                assert client.request("GET", url).status_code == 200
        finally:
            server.shutdown()
            thread.join()

    assert received == [("private-auth", None), (None, None)]
    assert "Local HTTP response status=200" in caplog.text
    assert "private-" not in caplog.text
