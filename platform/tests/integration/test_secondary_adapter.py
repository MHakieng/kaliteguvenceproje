import os
import subprocess
import sys
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

import pytest
from apps.targets.connection import registry
from common.adapters.base import Capability
from common.adapters.registry import AdapterConfig
from common.errors import DataJourneyError, ErrorCode
from common.http import LocalHTTPClient
from common.schemas import Availability, CorrelationId, DeliveryId, EntityState, RunId
from rest_framework.test import APIClient

SUT = Path(__file__).resolve().parents[3] / "sut_secondary"
SERVER = """
import sys
from pathlib import Path
from wsgiref.simple_server import make_server
from django.core.management import call_command
from django.core.wsgi import get_wsgi_application

with make_server("127.0.0.1", 0, get_wsgi_application()) as server:
    call_command("migrate", verbosity=0)
    Path(sys.argv[1]).write_text(str(server.server_port))
    server.serve_forever()
"""


@pytest.fixture
def secondary_origin(monkeypatch, tmp_path):
    ready = tmp_path / "port"
    with subprocess.Popen(
        [sys.executable, "-c", SERVER, str(ready)],
        cwd=SUT, env=os.environ | {"DJANGO_SETTINGS_MODULE": "config.settings.test"},
        stdout=subprocess.DEVNULL,
    ) as process:
        try:
            deadline = monotonic() + 15
            while (not ready.exists() or not ready.stat().st_size) and process.poll() is None and monotonic() < deadline:
                sleep(0.025)
            assert ready.exists() and ready.stat().st_size, "Secondary WSGI server did not start."
            port = ready.read_text()
            monkeypatch.setenv("SUT_SECONDARY_PORT", port)
            yield f"http://127.0.0.1:{port}"
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=5)


@pytest.mark.django_db
def test_secondary_target_and_crud_over_real_http(secondary_origin, django_user_model):
    api = APIClient()
    api.force_login(django_user_model.objects.create_user(username="secondary-owner"))
    registered = api.post("/api/v1/targets/", {
        "name": "Secondary", "kind": "SECONDARY", "mode": "BLACK_BOX",
        "adapter_key": "secondary", "base_url": secondary_origin,
        "endpoint_paths": {"read": "/v2/members/{entity_id}/status/"},
        "response_mapping": {"entity_id": "memberId", "state": "accountStatus"},
    }, format="json")
    assert registered.status_code == 201
    target = registered.json()
    status = api.post(f"/api/v1/targets/{target['id']}/check/")
    assert status.status_code == 200
    assert status.json() == {
        "status": "HEALTHY", "error_code": None, "capabilities": ["CREATE", "DELETE", "READ", "UPDATE"],
    }

    config = AdapterConfig(target["base_url"], target["endpoint_paths"], target["response_mapping"])
    run_id, correlation = RunId(str(uuid4())), CorrelationId("g022-lifecycle")
    with LocalHTTPClient() as client:
        adapter = registry.build("secondary", config, client)
        entity = adapter.create_entity({"display_name": "Synthetic member"}, correlation, run_id=run_id)
        assert entity.entity_version is None
        assert adapter.list_observable_components() == ("primary",)
        observed = adapter.observe_component(entity, "primary", run_id=run_id)
        assert (observed.availability, observed.state, observed.entity_version) == (
            Availability.AVAILABLE, EntityState.ACTIVE, None,
        )
        updated = adapter.update_entity(entity, {"display_name": "Edited member"}, correlation, run_id=run_id)
        assert updated.status_code == 200 and updated.entity_ref == entity
        raw = client.request("GET", f"{secondary_origin}/v2/members/{entity.entity_id}/status/")
        assert raw.json()["fullName"] == "Edited member"

        for operation in (
            lambda: adapter.inject_fault(run_id, Capability.EVENT_HOLD, DeliveryId(str(uuid4()))),
            lambda: adapter.read_event_trace(run_id),
            lambda: adapter.observe_component(entity, "search", run_id=run_id),
            lambda: adapter.reset_fixture(run_id),
        ):
            with pytest.raises(DataJourneyError, match="SKIPPED_UNSUPPORTED_CAPABILITY") as error:
                operation()
            assert error.value.code == ErrorCode.UNSUPPORTED_CAPABILITY

        deleted = adapter.delete_entity(entity, correlation, run_id=run_id)
        assert deleted.status_code == 204
        absent = adapter.read_entity(entity, run_id=run_id)
        assert (absent.availability, absent.state, absent.entity_version) == (
            Availability.AVAILABLE, EntityState.ABSENT, None,
        )
