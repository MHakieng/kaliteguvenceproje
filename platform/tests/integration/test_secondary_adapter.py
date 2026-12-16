import json
import os
import subprocess
import sys
from io import StringIO
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

import pytest
from apps.executions.models import ExecutionState
from apps.executions.models import TestRun as Run
from apps.executions.services.run_service import queue_run
from apps.policies.models import LifecyclePolicy
from apps.policies.services.snapshot import create_revision
from apps.scenarios.services.catalog import load_catalog, read_catalog
from apps.targets.connection import registry
from apps.targets.models import TargetCapabilitySnapshot
from apps.targets.models import TestTarget as Target
from common.adapters.base import Capability
from common.adapters.registry import AdapterConfig
from common.errors import DataJourneyError, ErrorCode
from common.http import LocalHTTPClient
from common.schemas import Availability, CorrelationId, DeliveryId, EntityState, RunId
from django.core.management import call_command
from django.utils import timezone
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


@pytest.mark.django_db
def test_worker_runs_t16_and_rejects_unsupported_t08(secondary_origin, django_user_model):
    owner = django_user_model.objects.create_user(username="t16-owner")
    load_catalog()
    target = Target.objects.create(
        owner=owner, name="T16 secondary", kind="SECONDARY", mode="BLACK_BOX", base_url=secondary_origin,
        adapter_key="secondary", last_health_status=Target.Health.HEALTHY, last_health_at=timezone.now(),
    )
    TargetCapabilitySnapshot.objects.create(
        target=target, source=TargetCapabilitySnapshot.Source.MANUAL, is_valid=True,
        capabilities_json={"capabilities": ["CREATE", "READ", "UPDATE", "DELETE"]},
    )
    definitions = {entry["definition"]["code"]: entry["definition"] for entry in read_catalog()}
    policy = LifecyclePolicy.objects.create(created_by=owner, name="T16 lifecycle")
    t16_revision = create_revision(policy.pk, definitions["T16"]["policy"])
    run = queue_run(
        requested_by=owner, target_id=target.pk, policy_revision_id=t16_revision.pk, scenario_code="T16",
    )
    call_command("run_test_worker", "--once", stdout=StringIO())
    run.refresh_from_db()

    expected = json.loads((Path(__file__).resolve().parents[3] / "docs/experiments/ground_truth.json").read_text())["scenarios"]["T16"]["default"]
    evaluation = run.rule_evaluations.get(rule_code=expected["rule"])
    assert run.execution_state == ExecutionState.COMPLETED
    assert evaluation.status == run.test_outcome == expected["statuses"][-1]
    assert list(run.observations.values_list("availability", "state"))[-1] == (Availability.AVAILABLE, EntityState.ABSENT)
    assert run.evidence_artifacts.exists()

    t08_revision = create_revision(policy.pk, definitions["T08"]["policy"])
    client = APIClient()
    client.force_login(owner)
    unsupported = client.post("/api/v1/runs/", {
        "target_id": str(target.pk), "scenario_code": "T08", "policy_revision_id": t08_revision.pk,
    }, format="json")
    assert unsupported.status_code == 422
    assert unsupported.json()["error"]["code"] == "SKIPPED_UNSUPPORTED_CAPABILITY"
    assert "EVENT_HOLD" in unsupported.json()["error"]["details"]["missing_capabilities"]
    assert Run.objects.count() == 1
