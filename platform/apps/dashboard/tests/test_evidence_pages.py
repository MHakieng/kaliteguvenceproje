import pytest
from django.test import Client
from django.utils import timezone

from apps.evaluations.models import RuleEvaluation
from apps.evidence.models import EventTrace
from apps.executions.models import CleanupState, ExecutionState
from apps.executions.models import TestRun as Run
from apps.executions.services.run_service import queue_run
from apps.policies.models import LifecyclePolicy
from apps.policies.services.snapshot import create_revision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.catalog import load_catalog
from apps.targets.models import TargetCapabilitySnapshot
from apps.targets.models import TestTarget as Target


@pytest.fixture
def evidence_page(django_user_model, monkeypatch):
    monkeypatch.setenv("SUT_REFERENCE_PORT", "8001")
    user = django_user_model.objects.create_user(username="evidence-ui", password="local-password")
    load_catalog()
    scenario = Scenario.objects.get(code="T08")
    target = Target.objects.create(
        owner=user, name="Evidence reference", kind=Target.Kind.REFERENCE, mode=Target.Mode.INSTRUMENTED,
        base_url="http://127.0.0.1:8001", adapter_key="reference", auth_env_key="G021_TEST_TOKEN",
        last_health_status=Target.Health.HEALTHY, last_health_at=timezone.now(),
    )
    TargetCapabilitySnapshot.objects.create(
        target=target, source=TargetCapabilitySnapshot.Source.DISCOVERED, is_valid=True,
        capabilities_json={"capabilities": scenario.active_revision.definition_json["requires"]},
    )
    policy = LifecyclePolicy.objects.create(created_by=user, name="Evidence UI policy")
    revision = create_revision(policy.pk, scenario.active_revision.definition_json["policy"])
    run = queue_run(
        requested_by=user, target_id=target.pk, policy_revision_id=revision.pk,
        scenario_code="T08", variant="faulty", seed=19,
    )
    Run.objects.filter(pk=run.pk).update(
        execution_state=ExecutionState.COMPLETED, test_outcome="FAIL", cleanup_state=CleanupState.COMPLETED,
        finished_at=timezone.now(),
    )
    run.refresh_from_db()
    EventTrace.objects.create(
        run=run, event_id="event-v2", delivery_id="delivery-v2", correlation_id="corr-v2", entity_ref="member-1",
        event_type="PROFILE_UPDATED", entity_version=2, consumer="search", created_at=timezone.now(),
        delivery_status="HELD",
    )
    RuleEvaluation.objects.create(
        run=run, rule_code="NO_RESURRECTION", status="FAIL", decided_at=timezone.now(),
        reason_code="ACTIVE_AFTER_VERIFIED_DELETION", expected_json={"state": "DELETED"},
        observed_json={"state": "ACTIVE"}, confidence=RuleEvaluation.Confidence.CONFIRMED_VIOLATION,
    )
    client = Client(enforce_csrf_checks=True)
    client.get("/accounts/login/")
    token = client.cookies["csrftoken"].value
    assert client.post("/accounts/login/", {
        "username": user.username, "password": "local-password", "csrfmiddlewaretoken": token,
    }).status_code == 302
    return client, run


@pytest.mark.django_db
def test_timeline_and_report_pages_show_observations_and_sanitized_downloads(evidence_page):
    client, run = evidence_page
    timeline = client.get(f"/runs/{run.pk}/timeline/")
    assert timeline.status_code == 200
    assert "kesin kök neden iddiası değildir" in timeline.content.decode()
    assert b"delivery-v2" in timeline.content
    assert b"data-timeline-kind" in timeline.content and b"NO_RESURRECTION" in timeline.content

    report = client.get(f"/reports/{run.pk}/")
    assert report.status_code == 200
    assert f"/api/v1/runs/{run.pk}/report/?format=json".encode() in report.content
    assert b"ACTIVE_AFTER_VERIFIED_DELETION" in report.content


@pytest.mark.django_db
def test_replay_page_queues_new_run_from_frozen_source(evidence_page):
    client, run = evidence_page
    response = client.post(
        f"/runs/{run.pk}/replay/", {"csrfmiddlewaretoken": client.cookies["csrftoken"].value},
    )
    assert response.status_code == 302
    assert Run.objects.count() == 2
    replay = Run.objects.exclude(pk=run.pk).get()
    assert response.url == f"/runs/{replay.pk}/" and replay.execution_state == ExecutionState.QUEUED
