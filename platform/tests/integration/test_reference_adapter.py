import os
import subprocess
import sys
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

import httpx
import pytest
from common.adapters.base import Capability
from common.adapters.reference import ReferenceAdapter
from common.adapters.registry import AdapterConfig
from common.errors import DataJourneyError, ErrorCode
from common.http import LocalHTTPClient
from common.schemas import (
    Availability,
    CorrelationId,
    DeliveryState,
    EntityState,
    RunId,
)

SUT = Path(__file__).resolve().parents[3] / "sut_reference"
TOKEN = "g021-synthetic-test-token"

# Run the real Django WSGI application over TCP in a separate process so both
# projects keep their own settings and the three SUT databases stay in memory.
SERVER = """
from wsgiref.simple_server import make_server
from django.conf import settings
from django.core.management import call_command
from django.core.wsgi import get_wsgi_application

with make_server("127.0.0.1", 0, None) as server:
    settings.LOCAL_TEST_MODE = True
    settings.SUT_REFERENCE_PORT = str(server.server_port)
    settings.SUT_REFERENCE_TEST_TOKEN = "g021-synthetic-test-token"
    server.set_app(get_wsgi_application())
    for alias in settings.DATABASES:
        call_command("migrate", database=alias, verbosity=0)
    print(server.server_port, flush=True)
    server.serve_forever()
"""


@pytest.fixture
def live_adapter(monkeypatch, tmp_path):
    # A readiness file allows a bounded wait on Windows without pipe polling.
    ready = tmp_path / "port"
    code = SERVER.replace("print(server.server_port, flush=True)", "Path(sys.argv[1]).write_text(str(server.server_port))")
    code = "import sys\nfrom pathlib import Path\n" + code
    with subprocess.Popen(
        [sys.executable, "-c", code, str(ready)],
        cwd=SUT, env=os.environ | {"DJANGO_SETTINGS_MODULE": "config.settings.test"},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    ) as process:
        try:
            deadline = monotonic() + 15
            while (not ready.exists() or not ready.stat().st_size) and process.poll() is None and monotonic() < deadline:
                sleep(0.025)
            assert ready.exists() and ready.stat().st_size, "Reference WSGI server did not start."
            port = ready.read_text()
            monkeypatch.setenv("SUT_REFERENCE_PORT", port)
            monkeypatch.setenv("G021_TEST_TOKEN", TOKEN)
            with LocalHTTPClient() as client:
                yield ReferenceAdapter(AdapterConfig(f"http://127.0.0.1:{port}", {}, {}, "G021_TEST_TOKEN"), client)
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=5)


def test_real_reference_http_lifecycle_and_faults(live_adapter):
    adapter = live_adapter
    adapter.healthcheck()
    assert adapter.list_observable_components() == ("primary", "cache", "search")
    run_id = RunId(str(uuid4()))
    correlation = CorrelationId("g021-create")
    entity = adapter.create_entity(
        {"display_name": "Synthetic", "email_fake": "member@example.test"}, correlation, run_id=run_id
    )
    assert adapter.read_entity(entity, run_id=run_id).state == EntityState.ACTIVE
    absent = adapter.observe_component(entity, "cache", run_id=run_id)
    assert (absent.availability, absent.state, absent.entity_version) == (Availability.AVAILABLE, EntityState.ABSENT, None)
    created = adapter.read_event_trace(run_id, correlation_id=correlation)
    assert len(created) == 2 and len({row.event_id for row in created}) == 1
    assert all(row.delivery_id != row.event_id and row.run_id == run_id for row in created)
    cache = next(row.delivery_id for row in created if row.consumer == "cache")
    search = next(row.delivery_id for row in created if row.consumer == "search")
    adapter.inject_fault(run_id, Capability.EVENT_HOLD, cache)
    assert adapter.dispatch(run_id, [search]) == {search: DeliveryState.DELIVERED}
    adapter.inject_fault(run_id, Capability.EVENT_RELEASE, cache)
    copy = adapter.inject_fault(run_id, Capability.EVENT_DUPLICATE, cache).delivery_id
    assert copy != cache
    adapter.inject_fault(run_id, Capability.EVENT_DROP, copy)
    adapter.inject_fault(run_id, Capability.TEMPORARY_FAILURE, cache)
    assert adapter.dispatch(run_id, [cache]) == {cache: DeliveryState.FAILED}
    adapter.inject_fault(run_id, Capability.RESTORE, cache)
    assert adapter.dispatch(run_id, [cache]) == {cache: DeliveryState.DELIVERED}
    for component in ("cache", "search"):
        observation = adapter.observe_component(entity, component, run_id=run_id)
        assert (observation.state, observation.entity_version) == (EntityState.ACTIVE, 1)
    updated = adapter.update_entity(entity, {"display_name": "Updated"}, CorrelationId("g021-update"), run_id=run_id)
    assert updated.entity_ref.entity_version == 2
    deleted = adapter.delete_entity(entity, CorrelationId("g021-delete"), run_id=run_id)
    assert deleted.entity_ref.entity_version == 3
    assert adapter.read_entity(entity, run_id=run_id).state == EntityState.ABSENT
    assert adapter.observe_component(entity, "primary", run_id=run_id).state == EntityState.DELETED
    # Dispatch v3 before v2. The older update cannot resurrect the tombstone.
    trace = adapter.read_event_trace(run_id)
    adapter.dispatch(run_id, [row.delivery_id for row in trace if row.entity_version == 3])
    adapter.dispatch(run_id, [row.delivery_id for row in trace if row.entity_version == 2])
    assert adapter.observe_component(entity, "search", run_id=run_id).entity_version == 3
    assert adapter.reset_fixture(run_id).removed["primary"] == 1
    assert not adapter.read_event_trace(run_id)


@pytest.mark.parametrize(("token", "access_status", "expected_calls"), [
    ("", 200, []),
    (TOKEN, 404, ["/test-control/v1/capabilities/"]),
    (TOKEN, 403, ["/test-control/v1/capabilities/"]),
    (TOKEN, 200, ["/test-control/v1/capabilities/"]),
])
def test_unsupported_or_unauthorized_hooks_are_not_called(monkeypatch, token, access_status, expected_calls):
    monkeypatch.setenv("G021_TEST_TOKEN", token)
    monkeypatch.setenv("SUT_REFERENCE_PORT", "8001")
    calls = []

    def respond(request):
        calls.append(request.url.path)
        return httpx.Response(access_status, json={"capabilities": ["READ"]})

    with LocalHTTPClient(transport=httpx.MockTransport(respond)) as client:
        adapter = ReferenceAdapter(AdapterConfig("http://127.0.0.1:8001", {}, {}, "G021_TEST_TOKEN"), client)
        with pytest.raises(DataJourneyError) as error:
            adapter.reset_fixture(RunId(str(uuid4())))
    assert error.value.code == ErrorCode.UNSUPPORTED_CAPABILITY
    assert calls == expected_calls


def test_state_unavailable_is_unknown(monkeypatch):
    monkeypatch.setenv("G021_TEST_TOKEN", TOKEN)
    monkeypatch.setenv("SUT_REFERENCE_PORT", "8001")
    from common.schemas import EntityId, EntityRef

    entity = EntityRef(EntityId(str(uuid4())))

    def respond(request):
        if request.url.path.endswith("capabilities/"):
            return httpx.Response(200, json={"capabilities": ["COMPONENT_OBSERVATION"]})
        return httpx.Response(200, json={"entity_id": entity.entity_id, "components": {
            "cache": {"availability": "UNAVAILABLE", "state": "UNKNOWN", "entity_version": None},
        }})

    with LocalHTTPClient(transport=httpx.MockTransport(respond)) as client:
        adapter = ReferenceAdapter(AdapterConfig("http://127.0.0.1:8001", {}, {}, "G021_TEST_TOKEN"), client)
        observation = adapter.observe_component(entity, "cache", run_id=RunId(str(uuid4())))
    assert (observation.availability, observation.state) == (Availability.UNAVAILABLE, EntityState.UNKNOWN)
