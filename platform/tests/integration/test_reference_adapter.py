import json
import os
import subprocess
import sys
from io import StringIO
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

import httpx
import pytest
from apps.evaluations.models import RuleEvaluation
from apps.evaluations.services.experiments import (
    build_rows,
    load_ground_truth,
    summarize_repetitions,
    write_results,
)
from apps.evidence.models import EventTrace, EvidenceArtifact, ReplayRequest
from apps.evidence.services.export import create_report_snapshot
from apps.evidence.services.replay import queue_replay
from apps.evidence.services.timeline import build_timeline
from apps.executions.models import ExecutionState, FaultAction, RunStep, TestRun
from apps.executions.services.run_service import queue_run
from apps.policies.models import LifecyclePolicy
from apps.policies.services.snapshot import create_revision as create_policy_revision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.catalog import read_catalog
from apps.scenarios.services.snapshot import create_revision as create_scenario_revision
from apps.targets.models import TargetCapabilitySnapshot
from apps.targets.models import TestTarget as Target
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
from django.core.management import call_command
from django.utils import timezone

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


@pytest.mark.django_db
def test_worker_executes_reference_crud_and_reset_over_real_http(live_adapter, django_user_model, monkeypatch):
    port = os.environ["SUT_REFERENCE_PORT"]
    monkeypatch.setenv("PLATFORM_PORT", "8000")
    owner = django_user_model.objects.create_user(username="worker-integration")
    target = Target.objects.create(
        owner=owner, name="Real reference", kind="REFERENCE", mode="INSTRUMENTED",
        base_url=f"http://127.0.0.1:{port}", adapter_key="reference", auth_env_key="G021_TEST_TOKEN",
        last_health_status=Target.Health.HEALTHY, last_health_at=timezone.now(),
    )
    TargetCapabilitySnapshot.objects.create(
        target=target, source=TargetCapabilitySnapshot.Source.DISCOVERED, is_valid=True,
        capabilities_json={"capabilities": sorted(live_adapter.capabilities().supported)},
    )
    policy = LifecyclePolicy.objects.create(created_by=owner, name="Lifecycle")
    revision = create_policy_revision(policy.pk, {
        "schema_version": "1.0", "domain": "USER_PROFILE", "components": ["primary"],
        "rules": [{"code": "DELETE_PROPAGATION", "enabled": True, "deadline_ms": 3000}],
    })
    scenario = Scenario.objects.create(code="T01", name="Worker CRUD", priority="P0", required_mode="INSTRUMENTED")
    create_scenario_revision(scenario.pk, {
        "code": "T01",
        "steps": [
            {"action": "RESET"},
            {"action": "CREATE", "alias": "u", "profile": {"display_name": "Synthetic", "email_fake": "run@example.test"}},
            {"action": "READ", "alias": "u"},
            {"action": "UPDATE", "alias": "u", "profile": {"display_name": "Changed"}},
            {"action": "DELETE", "alias": "u"},
            {"action": "OBSERVE", "components": ["primary"]},
        ],
    })
    run = queue_run(requested_by=owner, target_id=target.pk, policy_revision_id=revision.pk, scenario_code=scenario.code)
    other_run_id = RunId(str(uuid4()))
    other_entity = live_adapter.create_entity(
        {"display_name": "Other synthetic", "email_fake": "other@example.test"},
        CorrelationId("other-run"), run_id=other_run_id,
    )
    output = StringIO()
    call_command("run_test_worker", "--once", stdout=output)
    run.refresh_from_db()
    assert run.execution_state == ExecutionState.COMPLETED and run.test_outcome is None
    assert f"Run {run.pk}: COMPLETED" in output.getvalue()
    assert not hasattr(run, "lease")
    steps = list(run.steps.all())
    assert all(step.status == RunStep.Status.COMPLETED and step.started_at <= step.finished_at for step in steps)
    assert [steps[i].output_snapshot["entity_ref"]["entity_version"] for i in (1, 3, 4)] == [1, 2, 3]
    assert list(run.observations.order_by("step__index").values_list("state", "entity_version")) == [
        (EntityState.ACTIVE, 1), (EntityState.DELETED, 3),
    ]
    history = run.cleanup_result["event_trace"]
    assert run.cleanup_state == "COMPLETED"
    assert len(history) == 6
    assert {row["correlation_id"] for row in history} == {f"{run.pk}:{index}" for index in (1, 3, 4)}
    assert {row["entity_id"] for row in history} == {steps[1].output_snapshot["entity_ref"]["entity_id"]}
    assert not live_adapter.read_event_trace(RunId(str(run.pk)))
    assert live_adapter.read_entity(other_entity, run_id=other_run_id).state == EntityState.ACTIVE



def _queue_reference_sequence(django_user_model, adapter, definition, *, variant=None, seed=None, username="fault-worker"):
    owner = django_user_model.objects.create_user(username=username)
    port = os.environ["SUT_REFERENCE_PORT"]
    target = Target.objects.create(
        owner=owner, name="Reference sequence", kind="REFERENCE", mode="INSTRUMENTED",
        base_url=f"http://127.0.0.1:{port}", adapter_key="reference", auth_env_key="G021_TEST_TOKEN",
        last_health_status=Target.Health.HEALTHY, last_health_at=timezone.now(),
    )
    TargetCapabilitySnapshot.objects.create(
        target=target, source=TargetCapabilitySnapshot.Source.DISCOVERED, is_valid=True,
        capabilities_json={"capabilities": sorted(adapter.capabilities().supported)},
    )
    policy = LifecyclePolicy.objects.create(created_by=owner, name="Fault lifecycle")
    revision = create_policy_revision(policy.pk, definition["policy"])
    scenario = Scenario.objects.create(
        code=definition["code"], name="Worker sequence", priority="P0", required_mode="INSTRUMENTED",
    )
    create_scenario_revision(scenario.pk, definition)
    return queue_run(
        requested_by=owner, target_id=target.pk, policy_revision_id=revision.pk,
        scenario_code=scenario.code, variant=variant, seed=seed,
    )


@pytest.mark.django_db
def test_catalog_t01_to_t05_execute_with_ground_truth(live_adapter, django_user_model):
    catalog = {entry["definition"]["code"]: entry["definition"] for entry in read_catalog()}
    ground_truth = json.loads((Path(__file__).resolve().parents[3] / "docs/experiments/ground_truth.json").read_text())
    run_ids = {}

    for code in ("T01", "T02", "T03", "T04", "T05"):
        run = _queue_reference_sequence(
            django_user_model, live_adapter, catalog[code], username=f"e2e-{code.lower()}",
        )
        call_command("run_test_worker", "--once", stdout=StringIO())
        run.refresh_from_db()
        expected = ground_truth["scenarios"][code]["default"]
        evaluation = run.rule_evaluations.get(rule_code=expected["rule"])
        run_ids[code] = str(run.pk)

        assert run.execution_state == ExecutionState.COMPLETED
        assert evaluation.status == expected["statuses"][-1]
        assert run.test_outcome == expected["statuses"][-1]
        assert run.event_traces.exists() and run.evidence_artifacts.exists()

        if code == "T04":
            statuses = [step.output_snapshot["evaluations"][0]["status"] for step in run.steps.filter(action="EVALUATE")]
            assert statuses == expected["statuses"]
        if code == "T05":
            assert run.steps.filter(action="WAIT_UNTIL").last().output_snapshot["poll_status"] == "DEADLINE_EXCEEDED"

    assert len(set(run_ids.values())) == 5


@pytest.mark.django_db
def test_catalog_t07_t09_t10_t12_execute_with_ground_truth(live_adapter, django_user_model):
    catalog = {entry["definition"]["code"]: entry["definition"] for entry in read_catalog()}
    ground_truth = json.loads((Path(__file__).resolve().parents[3] / "docs/experiments/ground_truth.json").read_text())
    run_ids = {}

    for code in ("T07", "T09", "T10", "T12"):
        variant = "faulty" if code == "T09" else None
        run = _queue_reference_sequence(
            django_user_model, live_adapter, catalog[code], variant=variant, username=f"e2e-{code.lower()}",
        )
        call_command("run_test_worker", "--once", stdout=StringIO())
        run.refresh_from_db()
        expected = ground_truth["scenarios"][code][variant or "default"]
        evaluation = run.rule_evaluations.get(rule_code=expected["rule"])
        run_ids[code] = str(run.pk)

        assert run.execution_state == ExecutionState.COMPLETED
        assert evaluation.status == expected["statuses"][-1]
        assert run.test_outcome == expected["statuses"][-1]
        assert run.event_traces.exists() and run.evidence_artifacts.exists()

        if code == "T07":
            assert run.fault_actions.get(request_json__action="DROP_DELIVERY").ack_json["state"] == "DROPPED"
        if code == "T09":
            assert [step.observations.get().entity_version for step in run.steps.filter(action="OBSERVE")] == [3, 2]
        if code == "T10":
            duplicate = run.fault_actions.get(request_json__action="DUPLICATE_DELIVERY")
            dispatches = [
                action for action in run.fault_actions.filter(request_json__action="DISPATCH", request_json__entity_version=2)
                if action.ack_json["consumer"] == "search"
            ]
            assert {action.ack_json["event_id"] for action in dispatches} == {duplicate.ack_json["event_id"]}
            assert len({action.ack_json["delivery_id"] for action in dispatches}) == 2
        if code == "T12":
            statuses = [step.output_snapshot["evaluations"][0]["status"] for step in run.steps.filter(action="EVALUATE")]
            assert statuses == expected["statuses"]
            assert run.fault_actions.get(request_json__action="RESTORE_PROCESSING").status == FaultAction.Status.RELEASED

    assert len(set(run_ids.values())) == 4


@pytest.mark.django_db
def test_catalog_t06_and_t11_execute_with_ground_truth(live_adapter, django_user_model):
    catalog = {entry["definition"]["code"]: entry["definition"] for entry in read_catalog()}
    ground_truth = json.loads((Path(__file__).resolve().parents[3] / "docs/experiments/ground_truth.json").read_text())
    run_ids = {}

    for code in ("T06", "T11"):
        run = _queue_reference_sequence(
            django_user_model, live_adapter, catalog[code],
            variant="faulty" if code == "T11" else None, username=f"e2e-{code.lower()}",
        )
        call_command("run_test_worker", "--once", stdout=StringIO())
        run.refresh_from_db()
        expected = ground_truth["scenarios"][code]["default" if code == "T06" else "faulty"]
        evaluation = run.rule_evaluations.get(rule_code=expected["rule"])
        run_ids[code] = str(run.pk)

        assert run.execution_state == ExecutionState.COMPLETED
        assert evaluation.status == run.test_outcome == expected["statuses"][-1], (
            code, evaluation.reason_code,
            list(run.observations.values_list("component", "entity_version", "elapsed_ms")),
        )
        assert run.event_traces.exists() and run.evidence_artifacts.exists()

        if code == "T06":
            assert [step.output_snapshot["evaluations"][0]["status"] for step in run.steps.filter(action="EVALUATE")] == expected["statuses"]
            assert run.fault_actions.get(request_json__action="HOLD_DELIVERY").ack_json["state"] == "HELD"
        else:
            duplicate = run.fault_actions.get(request_json__action="DUPLICATE_DELIVERY")
            dispatched = next(
                action for action in run.fault_actions.filter(request_json__action="DISPATCH")
                if action.request_json["delivery_id"] == duplicate.ack_json["delivery_id"]
            )
            assert duplicate.ack_json["state"] == "PENDING"
            assert dispatched.request_json["delivery_id"] == duplicate.ack_json["delivery_id"]
            assert dispatched.request_json["variant"] == "non_idempotent_duplicate"
            assert run.steps.filter(action="OBSERVE").last().observations.get(component="search").entity_version == 2

    assert len(set(run_ids.values())) == 2


@pytest.mark.django_db
def test_catalog_t13_and_t15_execute_with_ground_truth(live_adapter, django_user_model):
    catalog = {entry["definition"]["code"]: entry["definition"] for entry in read_catalog()}
    ground_truth = json.loads((Path(__file__).resolve().parents[3] / "docs/experiments/ground_truth.json").read_text())
    run_ids = []

    t13 = _queue_reference_sequence(django_user_model, live_adapter, catalog["T13"], username="e2e-t13")
    call_command("run_test_worker", "--once", stdout=StringIO())
    t13.refresh_from_db()
    expected_t13 = ground_truth["scenarios"]["T13"]["default"]
    evaluation = t13.rule_evaluations.get(rule_code=expected_t13["rule"])
    run_ids.append(str(t13.pk))
    assert t13.execution_state == ExecutionState.COMPLETED
    assert evaluation.status == t13.test_outcome == expected_t13["statuses"][-1]
    assert [step.output_snapshot["evaluations"][0]["status"] for step in t13.steps.filter(action="EVALUATE")] == expected_t13["statuses"]
    assert t13.fault_actions.get(request_json__action="SET_FAILURE").status == FaultAction.Status.APPLIED
    assert t13.fault_actions.get(request_json__action="RESTORE_PROCESSING").status == FaultAction.Status.RELEASED
    assert t13.fault_actions.get(request_json__action="DROP_DELIVERY").ack_json["state"] == "DROPPED"

    healthy = _queue_reference_sequence(
        django_user_model, live_adapter, catalog["T15"], variant="healthy", username="e2e-t15-healthy",
    )
    for variant, run in (("healthy", healthy),):
        call_command("run_test_worker", "--once", stdout=StringIO())
        run.refresh_from_db()
        expected = ground_truth["scenarios"]["T15"][variant]
        evaluation = run.rule_evaluations.get(rule_code=expected["rule"])
        run_ids.append(str(run.pk))

        assert run.execution_state == ExecutionState.COMPLETED
        assert evaluation.status == run.test_outcome == expected["statuses"][-1]
        before, after = run.steps.filter(action="OBSERVE")
        assert before.observations.get(component="search").entity_version == 3
        assert after.observations.get(component="search").entity_version == (3 if variant == "healthy" else 2)
        late_dispatch = next(
            action for action in run.fault_actions.filter(request_json__action="DISPATCH")
            if action.request_json["entity_version"] == 2 and action.ack_json["consumer"] == "search"
        )
        assert late_dispatch.request_json.get("variant") == ("ignore_version_on_update" if variant == "faulty" else None)
        assert run.event_traces.exists() and run.evidence_artifacts.exists()

    faulty = queue_run(
        requested_by=healthy.requested_by, target_id=healthy.target_id,
        policy_revision_id=healthy.policy_revision_id, scenario_code="T15", variant="faulty",
    )
    call_command("run_test_worker", "--once", stdout=StringIO())
    faulty.refresh_from_db()
    expected = ground_truth["scenarios"]["T15"]["faulty"]
    evaluation = faulty.rule_evaluations.get(rule_code=expected["rule"])
    run_ids.append(str(faulty.pk))
    assert faulty.execution_state == ExecutionState.COMPLETED
    assert evaluation.status == faulty.test_outcome == expected["statuses"][-1]
    before, after = faulty.steps.filter(action="OBSERVE")
    assert before.observations.get(component="search").entity_version == 3
    assert after.observations.get(component="search").entity_version == 2
    late_dispatch = next(
        action for action in faulty.fault_actions.filter(request_json__action="DISPATCH")
        if action.request_json["entity_version"] == 2 and action.ack_json["consumer"] == "search"
    )
    assert late_dispatch.request_json.get("variant") == "ignore_version_on_update"
    assert faulty.event_traces.exists() and faulty.evidence_artifacts.exists()

    assert len(set(run_ids)) == 3


@pytest.mark.django_db
def test_catalog_t14_records_unavailable_as_inconclusive(live_adapter, django_user_model):
    definition = next(entry["definition"] for entry in read_catalog() if entry["definition"]["code"] == "T14")
    expected = json.loads((Path(__file__).resolve().parents[3] / "docs/experiments/ground_truth.json").read_text())["scenarios"]["T14"]["faulty"]
    run = _queue_reference_sequence(
        django_user_model, live_adapter, definition, variant="faulty", username="e2e-t14",
    )
    call_command("run_test_worker", "--once", stdout=StringIO())
    run.refresh_from_db()

    evaluation = run.rule_evaluations.get(rule_code=expected["rule"])
    observation = run.steps.get(action="OBSERVE").observations.get()
    assert run.execution_state == ExecutionState.COMPLETED
    assert evaluation.status == run.test_outcome == expected["statuses"][-1]
    assert evaluation.reason_code == "REQUIRED_OBSERVATION_UNAVAILABLE"
    assert (observation.availability, observation.state) == (Availability.UNAVAILABLE, EntityState.UNKNOWN)
    assert not (observation.availability == Availability.AVAILABLE and observation.state == EntityState.ABSENT)
    assert run.event_traces.exists() and run.evidence_artifacts.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(("variant", "final_state", "version", "outcome"), [
    ("healthy", EntityState.DELETED, 3, "PASS"),
    ("faulty", EntityState.ACTIVE, 2, "FAIL"),
])
def test_worker_runs_t08_sequence_and_persists_oracle_verdict(live_adapter, django_user_model, variant, final_state, version, outcome):
    t08 = next(entry["definition"] for entry in read_catalog() if entry["definition"]["code"] == "T08")
    # Reserve a short sampling window for the integration test.
    fixture_step = t08["variants"]["faulty"]["step"]
    steps = []
    for index, original in enumerate(t08["steps"], start=1):
        if original["action"] == "CLEANUP":
            continue
        step = original.copy()
        if "window_ms" in step:
            step.update(window_ms=150, poll_interval_ms=30)
        steps.append(step)
        if index == fixture_step:
            t08["variants"]["faulty"]["step"] = len(steps)
    t08["steps"] = steps
    t08["policy"]["rules"][0]["observation_window_ms"] = 150
    run = _queue_reference_sequence(django_user_model, live_adapter, t08, variant=variant)
    call_command("run_test_worker", "--once", stdout=StringIO())
    run.refresh_from_db()
    assert run.execution_state == ExecutionState.COMPLETED and run.test_outcome == outcome
    assert set(run.steps.values_list("status", flat=True)) == {RunStep.Status.COMPLETED}
    waits = run.steps.filter(action="WAIT_UNTIL")
    assert [step.output_snapshot["poll_status"] for step in waits] == ["MATCHED", "MATCHED"]
    before, during_window = run.steps.filter(action="OBSERVE")
    assert list(before.observations.values_list("state", "entity_version")) == [(EntityState.DELETED, 3)]
    assert during_window.output_snapshot["poll_status"] == "WINDOW_ELAPSED"
    assert during_window.observations.count() >= 2
    assert set(during_window.observations.values_list("state", "entity_version")) == {(final_state, version)}
    hold = run.fault_actions.get(request_json__action="HOLD_DELIVERY")
    release = run.fault_actions.get(request_json__action="RELEASE_DELIVERY")
    dispatch = run.fault_actions.get(request_json__action="DISPATCH", request_json__entity_version=2)
    assert hold.ack_json["state"] == "HELD" and release.ack_json["state"] == "PENDING"
    assert dispatch.ack_json["state"] == "DELIVERED"
    assert hold.ack_json["event_id"] == release.ack_json["event_id"] == dispatch.ack_json["event_id"]
    assert hold.ack_json["delivery_id"] == release.ack_json["delivery_id"] == dispatch.ack_json["delivery_id"]
    assert dispatch.ack_json["run_id"] == str(run.pk)
    assert dispatch.request_json.get("variant") == ("stale_update_after_delete" if variant == "faulty" else None)
    evaluation = run.rule_evaluations.get(rule_code="NO_RESURRECTION")
    assert evaluation.status == outcome
    assert evaluation.confidence == (
        RuleEvaluation.Confidence.CONFIRMED_VIOLATION if outcome == "FAIL" else RuleEvaluation.Confidence.SUPPORTED
    )
    assert EventTrace.objects.filter(run=run).count() == len(run.cleanup_result["event_trace"])
    assert run.evidence_artifacts.filter(kind=EvidenceArtifact.Kind.EVENT_TRACE).exists()
    assert run.evidence_artifacts.filter(kind=EvidenceArtifact.Kind.FAULT_ACK).exists()
    timeline = build_timeline(run)
    held = next(index for index, entry in enumerate(timeline["entries"]) if entry["kind"] == "DELIVERY_HELD")
    deleted = next(
        index for index, entry in enumerate(timeline["entries"])
        if entry["kind"] == "EVENT_CREATED" and entry["details"]["event_type"] == "USER_DELETED"
    )
    released = next(index for index, entry in enumerate(timeline["entries"]) if entry["kind"] == "DELIVERY_RELEASED")
    assert held < deleted < released


@pytest.mark.django_db
def test_replay_runs_new_faulty_t08_with_new_evidence(live_adapter, django_user_model):
    t08 = next(entry["definition"] for entry in read_catalog() if entry["definition"]["code"] == "T08")
    fixture_step = t08["variants"]["faulty"]["step"]
    steps = []
    for index, original in enumerate(t08["steps"], start=1):
        if original["action"] == "CLEANUP":
            continue
        step = original.copy()
        if "window_ms" in step:
            step.update(window_ms=150, poll_interval_ms=30)
        steps.append(step)
        if index == fixture_step:
            t08["variants"]["faulty"]["step"] = len(steps)
    t08["steps"] = steps
    t08["policy"]["rules"][0]["observation_window_ms"] = 150

    source = _queue_reference_sequence(django_user_model, live_adapter, t08, variant="faulty")
    call_command("run_test_worker", "--once", stdout=StringIO())
    source.refresh_from_db()
    replay_request = queue_replay(source.pk, source.requested_by)
    replay = replay_request.new_run

    assert source.execution_state == ExecutionState.COMPLETED and source.test_outcome == "FAIL"
    assert replay.pk != source.pk
    assert replay.scenario_snapshot == source.scenario_snapshot
    assert replay.policy_snapshot == source.policy_snapshot
    assert replay.requested_seed == source.requested_seed
    assert replay.steps.first().action == "RESET"
    assert not replay.rule_evaluations.exists() and not replay.observations.exists()

    call_command("run_test_worker", "--once", stdout=StringIO())
    replay.refresh_from_db()

    assert replay.execution_state == ExecutionState.COMPLETED and replay.test_outcome == "FAIL"
    assert replay.rule_evaluations.get(rule_code="NO_RESURRECTION").status == "FAIL"
    assert replay.observations.exists() and replay.event_traces.exists()
    assert source.observations.exists() and source.event_traces.exists()
    assert set(replay.observations.values_list("entity_ref", flat=True)).isdisjoint(
        source.observations.values_list("entity_ref", flat=True)
    )
    assert {action.ack_json["run_id"] for action in replay.fault_actions.filter(request_json__action="DISPATCH")} == {str(replay.pk)}
    assert {action.ack_json["run_id"] for action in source.fault_actions.filter(request_json__action="DISPATCH")} == {str(source.pk)}


@pytest.mark.django_db
def test_t08_signature_healthy_faulty_and_replay_match_ground_truth(live_adapter, django_user_model):
    t08 = next(entry["definition"] for entry in read_catalog() if entry["definition"]["code"] == "T08")
    fixture_step = t08["variants"]["faulty"]["step"]
    steps = []
    for index, original in enumerate(t08["steps"], start=1):
        if original["action"] == "CLEANUP":
            continue
        step = original.copy()
        if "window_ms" in step:
            step.update(window_ms=150, poll_interval_ms=30)
        steps.append(step)
        if index == fixture_step:
            t08["variants"]["faulty"]["step"] = len(steps)
    t08["steps"] = steps
    t08["policy"]["rules"][0]["observation_window_ms"] = 150
    expected = json.loads((Path(__file__).resolve().parents[3] / "docs/experiments/ground_truth.json").read_text())["scenarios"]["T08"]

    healthy = _queue_reference_sequence(django_user_model, live_adapter, t08, variant="healthy", username="t08-healthy")
    call_command("run_test_worker", "--once", stdout=StringIO())
    healthy.refresh_from_db()
    faulty = queue_run(
        requested_by=healthy.requested_by,
        target_id=healthy.target_id,
        policy_revision_id=healthy.policy_revision_id,
        scenario_code="T08",
        variant="faulty",
    )
    call_command("run_test_worker", "--once", stdout=StringIO())
    faulty.refresh_from_db()
    replay_request = queue_replay(faulty.pk, faulty.requested_by)
    replay = replay_request.new_run
    call_command("run_test_worker", "--once", stdout=StringIO())
    replay.refresh_from_db()

    assert len({healthy.pk, faulty.pk, replay.pk}) == 3
    assert replay.pk != faulty.pk and replay_request.source_run_id == faulty.pk
    for run, variant, expected_state, expected_version in (
        (healthy, "healthy", EntityState.DELETED, 3),
        (faulty, "faulty", EntityState.ACTIVE, 2),
        (replay, "faulty", EntityState.ACTIVE, 2),
    ):
        evaluation = run.rule_evaluations.get(rule_code=expected[variant]["rule"])
        assert run.execution_state == ExecutionState.COMPLETED
        assert evaluation.status == run.test_outcome == expected[variant]["statuses"][-1]
        window = run.steps.filter(action="OBSERVE").last()
        assert set(window.observations.values_list("state", "entity_version")) == {(expected_state, expected_version)}
        hold = run.fault_actions.get(request_json__action="HOLD_DELIVERY")
        release = run.fault_actions.get(request_json__action="RELEASE_DELIVERY")
        dispatch = run.fault_actions.get(request_json__action="DISPATCH", request_json__entity_version=2)
        assert hold.ack_json["event_id"] == release.ack_json["event_id"] == dispatch.ack_json["event_id"]
        assert hold.ack_json["delivery_id"] == release.ack_json["delivery_id"] == dispatch.ack_json["delivery_id"]
        assert run.event_traces.exists() and run.evidence_artifacts.exists()
        timeline = build_timeline(run)
        held = next(index for index, entry in enumerate(timeline["entries"]) if entry["kind"] == "DELIVERY_HELD")
        deleted = next(
            index for index, entry in enumerate(timeline["entries"])
            if entry["kind"] == "EVENT_CREATED" and entry["details"]["event_type"] == "USER_DELETED"
        )
        released = next(index for index, entry in enumerate(timeline["entries"]) if entry["kind"] == "DELIVERY_RELEASED")
        assert held < deleted < released
        assert create_report_snapshot(run.pk).summary_json["run"]["id"] == str(run.pk)

    assert set(replay.observations.values_list("entity_ref", flat=True)).isdisjoint(
        faulty.observations.values_list("entity_ref", flat=True)
    )


@pytest.mark.django_db
def test_t08_repeat_measurements_keep_actual_run_seed_and_replay_links(
    live_adapter, django_user_model, tmp_path,
):
    """G059: real worker output remains traceable across repeats and replay."""

    t08 = next(entry["definition"] for entry in read_catalog() if entry["definition"]["code"] == "T08")
    fixture_step = t08["variants"]["faulty"]["step"]
    steps = []
    for index, original in enumerate(t08["steps"], start=1):
        if original["action"] == "CLEANUP":
            continue
        step = original.copy()
        if "window_ms" in step:
            step.update(window_ms=150, poll_interval_ms=30)
        steps.append(step)
        if index == fixture_step:
            t08["variants"]["faulty"]["step"] = len(steps)
    t08["steps"] = steps
    t08["policy"]["rules"][0]["observation_window_ms"] = 150

    healthy = _queue_reference_sequence(
        django_user_model, live_adapter, t08, variant="healthy", seed=11, username="g059-healthy",
    )
    call_command("run_test_worker", "--once", stdout=StringIO())
    healthy.refresh_from_db()
    faulty = queue_run(
        requested_by=healthy.requested_by,
        target_id=healthy.target_id,
        policy_revision_id=healthy.policy_revision_id,
        scenario_code="T08",
        variant="faulty",
        seed=29,
    )
    call_command("run_test_worker", "--once", stdout=StringIO())
    faulty.refresh_from_db()
    replay_request = queue_replay(faulty.pk, faulty.requested_by)
    replay = replay_request.new_run
    call_command("run_test_worker", "--once", stdout=StringIO())
    replay.refresh_from_db()

    runs = list(
        TestRun.objects.filter(pk__in=(healthy.pk, faulty.pk, replay.pk)).prefetch_related(
            "steps", "observations", "rule_evaluations",
        )
    )
    rows = build_rows(
        runs,
        load_ground_truth(Path(__file__).resolve().parents[3] / "docs/experiments/ground_truth.json"),
    )
    repetitions = summarize_repetitions(
        runs,
        ReplayRequest.objects.filter(source_run_id=faulty.pk).select_related("new_run"),
    )
    write_results(rows, tmp_path, repetitions=repetitions)

    csv_text = (tmp_path / "results.csv").read_text()
    summary = (tmp_path / "summary.md").read_text()
    assert all(str(run.pk) in csv_text for run in runs)
    assert {run.requested_seed for run in runs} == {11, 29}
    assert replay.requested_seed == faulty.requested_seed == 29
    assert repetitions["run_count"] == repetitions["distinct_run_ids"] == 3
    assert repetitions["distinct_seed_count"] == 2
    assert repetitions["case_repetitions"] == {"T08:faulty": 2, "T08:healthy": 1}
    assert repetitions["replay_requested"] == repetitions["replay_completed"] == 1
    assert repetitions["replay_terminal_in_selection"] == 1
    assert repetitions["replay_completion_rate"] == 1.0
    assert "## Tekrar ve replay" in summary


@pytest.mark.django_db
def test_worker_records_drop_duplicate_and_temporary_failure_recovery(live_adapter, django_user_model):
    def delivery(action, consumer="search", **params):
        return {"action": action, "event_type": "USER_CREATED", "consumer": consumer, "entity_version": 1, **params}

    definition = {
        "code": "T12",
        "policy": {
            "schema_version": "1.0", "domain": "USER_PROFILE", "components": ["search"],
            "rules": [{"code": "RECOVERY_CONSISTENCY", "enabled": True, "deadline_ms": 3000}],
        },
        "steps": [
            {"action": "RESET"},
            {"action": "CREATE", "alias": "u", "profile": {"display_name": "Synthetic", "email_fake": "fault@example.test"}},
            delivery("DROP_DELIVERY", consumer="cache"),
            delivery("SET_FAILURE"), delivery("DISPATCH", expected_state="FAILED"),
            delivery("RESTORE_PROCESSING"), delivery("DISPATCH"),
            delivery("DUPLICATE_DELIVERY"), delivery("DISPATCH", delivery="duplicate"),
            {"action": "OBSERVE", "components": ["search"]},
        ],
    }
    run = _queue_reference_sequence(django_user_model, live_adapter, definition)
    call_command("run_test_worker", "--once", stdout=StringIO())
    run.refresh_from_db()
    assert run.execution_state == ExecutionState.COMPLETED and run.test_outcome is None
    assert run.observations.get().state == EntityState.ACTIVE
    drop = run.fault_actions.get(request_json__action="DROP_DELIVERY")
    assert drop.ack_json["state"] == "DROPPED"
    attempts = list(run.fault_actions.filter(request_json__action="DISPATCH").order_by("id"))
    assert [attempt.ack_json["state"] for attempt in attempts] == ["FAILED", "DELIVERED", "DELIVERED"]
    assert attempts[0].status == FaultAction.Status.FAILED
    assert attempts[0].ack_json["delivery_id"] == attempts[1].ack_json["delivery_id"] != attempts[2].ack_json["delivery_id"]
    assert attempts[1].ack_json["event_id"] == attempts[2].ack_json["event_id"]
    copy = run.fault_actions.get(request_json__action="DUPLICATE_DELIVERY")
    assert copy.ack_json["delivery_id"] == attempts[2].ack_json["delivery_id"]
    assert copy.request_json["delivery_id"] == attempts[1].ack_json["delivery_id"]


@pytest.mark.django_db
@pytest.mark.parametrize(("deadline_ms", "status"), [(1000, "MATCHED"), (20, "MATCHED_AFTER_DEADLINE")])
def test_worker_classifies_convergence_after_timed_release(live_adapter, django_user_model, deadline_ms, status):
    def delivery(action, **params):
        return {"action": action, "event_type": "PROFILE_UPDATED", "consumer": "search", "entity_version": 2, **params}

    definition = {
        "code": "T04",
        "policy": {
            "schema_version": "1.0", "domain": "USER_PROFILE", "components": ["search"],
            "rules": [{"code": "CONVERGENCE_DEADLINE", "enabled": True, "deadline_ms": deadline_ms}],
        },
        "steps": [
            {"action": "RESET"},
            {"action": "CREATE", "alias": "u", "profile": {"display_name": "Synthetic", "email_fake": "time@example.test"}},
            {"action": "DISPATCH", "event_type": "USER_CREATED", "consumer": "search", "entity_version": 1},
            {"action": "UPDATE", "alias": "u", "profile": {"display_name": "Synthetic v2"}},
            delivery("HOLD_DELIVERY"),
            {"action": "OBSERVE", "components": ["search"]},
            delivery("RELEASE_DELIVERY", hold_ms=100),
            delivery("DISPATCH"),
            {"action": "WAIT_UNTIL", "condition": "PROJECTIONS_CONVERGED", "timeout_ms": 500, "poll_interval_ms": 25},
        ],
    }
    run = _queue_reference_sequence(django_user_model, live_adapter, definition)
    call_command("run_test_worker", "--once", stdout=StringIO())
    run.refresh_from_db()
    assert run.execution_state == ExecutionState.COMPLETED and run.test_outcome is None
    waiting = run.steps.get(action="WAIT_UNTIL")
    assert waiting.output_snapshot["poll_status"] == status
    assert waiting.observations.get().entity_version == 2
    assert run.steps.get(action="OBSERVE").observations.get().entity_version == 1
    hold = run.fault_actions.get(request_json__action="HOLD_DELIVERY")
    release = run.fault_actions.get(request_json__action="RELEASE_DELIVERY")
    assert (release.released_at - hold.applied_at).total_seconds() >= 0.1
