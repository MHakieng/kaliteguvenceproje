from datetime import timedelta

import pytest
from common.schemas import Availability, EntityState, VerdictStatus
from django.utils import timezone
from rest_framework.test import APIClient

from apps.evaluations.models import RuleEvaluation, RuleViolation
from apps.evidence.models import EventTrace, EvidenceArtifact
from apps.evidence.services.timeline import build_timeline
from apps.executions.models import ExecutionState, FaultAction, Observation
from apps.executions.models import TestRun as Run
from apps.policies.models import LifecyclePolicy
from apps.policies.services.snapshot import create_revision as create_policy_revision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.snapshot import create_revision as create_scenario_revision
from apps.targets.models import TestTarget as Target

pytestmark = pytest.mark.django_db


@pytest.fixture
def run(django_user_model):
    owner = django_user_model.objects.create_user(username="timeline-owner")
    target = Target.objects.create(
        owner=owner, name="Timeline target", kind="REFERENCE", mode="INSTRUMENTED",
        base_url="http://127.0.0.1:8001", adapter_key="reference",
    )
    policy = LifecyclePolicy.objects.create(name="Timeline policy", created_by=owner)
    revision = create_policy_revision(policy.pk, {
        "schema_version": "1.0", "domain": "USER_PROFILE", "components": ["search"],
        "rules": [{"code": "NO_RESURRECTION", "enabled": True, "scope": ["search"], "observation_window_ms": 100}],
    })
    scenario = Scenario.objects.create(code="T08", name="Timeline scenario", priority="P0", required_mode="INSTRUMENTED")
    scenario_revision = create_scenario_revision(scenario.pk, {"code": "T08", "steps": [{"action": "CREATE", "alias": "u"}]})
    return Run.objects.create(
        target=target, scenario_revision=scenario_revision, policy_revision=revision, requested_by=owner,
        mode=target.mode, environment_label=target.environment_label, timeout_budget_ms=5_000,
        target_snapshot={"base_url": target.base_url, "adapter_key": "reference", "endpoint_paths": {}, "response_mapping": {}, "auth_env_key": ""},
        target_capability_snapshot={"capabilities": ["COMPONENT_OBSERVATION"]},
        policy_snapshot=revision.definition_json, scenario_snapshot=scenario_revision.definition_json,
    )


def artifact(run, kind, source, key, suffix):
    field = {
        "event_trace": "delivery_id", "observation": "observation_id", "fault_action": "fault_action_id",
        "rule_evaluation": "evaluation_id",
    }[source]
    return EvidenceArtifact.objects.create(
        run=run, kind=kind, relative_path=f"runs/{run.pk}/evidence/{suffix}.json",
        payload_json={"source": source, field: key}, sha256=(suffix * 64)[:64], redacted=True,
    )


def test_t08_timeline_orders_observed_events_without_claiming_root_cause(run):
    now = timezone.now()
    v2 = EventTrace.objects.create(
        run=run, event_id="event-v2", delivery_id="delivery-v2", correlation_id="corr-v2", entity_ref="member-1",
        event_type="PROFILE_UPDATED", entity_version=2, consumer="search", created_at=now, delivery_status="HELD",
    )
    v3 = EventTrace.objects.create(
        run=run, event_id="event-v3", delivery_id="delivery-v3", correlation_id="corr-v3", entity_ref="member-1",
        event_type="USER_DELETED", entity_version=3, consumer="search", created_at=now + timedelta(milliseconds=2), delivery_status="DELIVERED",
    )
    hold = FaultAction.objects.create(
        run=run, fault_kind=FaultAction.Kind.DELAY, target_component="search", status=FaultAction.Status.APPLIED,
        request_json={"action": "HOLD_DELIVERY", "delivery_id": v2.delivery_id}, applied_at=now + timedelta(milliseconds=1),
    )
    release = FaultAction.objects.create(
        run=run, fault_kind=FaultAction.Kind.DELAY, target_component="search", status=FaultAction.Status.RELEASED,
        request_json={"action": "RELEASE_DELIVERY", "delivery_id": v2.delivery_id}, applied_at=now + timedelta(milliseconds=3),
    )
    observation = Observation.objects.create(
        run=run, entity_ref="member-1", component="search", observed_at=now + timedelta(milliseconds=4), elapsed_ms=4,
        availability=Availability.AVAILABLE, state=EntityState.ACTIVE, entity_version=2,
    )
    evaluation = RuleEvaluation.objects.create(
        run=run, rule_code="NO_RESURRECTION", status=VerdictStatus.FAIL, decided_at=now + timedelta(milliseconds=5),
        reason_code="ACTIVE_AFTER_VERIFIED_DELETION", expected_json={}, observed_json={}, evidence_refs=[],
        confidence=RuleEvaluation.Confidence.CONFIRMED_VIOLATION,
    )
    RuleViolation.objects.create(
        evaluation=evaluation, violation_code="ACTIVE_AFTER_VERIFIED_DELETION", component="search", entity_ref="member-1",
        first_observed_at=observation.observed_at, last_observed_at=observation.observed_at,
        description="Observed after delete", evidence_refs=[],
    )
    artifact(run, EvidenceArtifact.Kind.EVENT_TRACE, "event_trace", v2.delivery_id, "a")
    artifact(run, EvidenceArtifact.Kind.EVENT_TRACE, "event_trace", v3.delivery_id, "b")
    artifact(run, EvidenceArtifact.Kind.FAULT_ACK, "fault_action", hold.pk, "c")
    artifact(run, EvidenceArtifact.Kind.FAULT_ACK, "fault_action", release.pk, "d")
    artifact(run, EvidenceArtifact.Kind.OBSERVATION, "observation", observation.pk, "e")
    artifact(run, EvidenceArtifact.Kind.RESPONSE_META, "rule_evaluation", evaluation.pk, "f")

    timeline = build_timeline(run)

    assert [entry["kind"] for entry in timeline["entries"]] == [
        "EVENT_CREATED", "DELIVERY_HELD", "EVENT_CREATED", "DELIVERY_RELEASED", "OBSERVED", "ORACLE_VERDICT",
    ]
    assert timeline["entries"][0]["details"]["entity_version"] == 2
    assert timeline["entries"][2]["details"]["event_type"] == "USER_DELETED"
    assert all(entry["evidence_uri"].startswith(f"runs/{run.pk}/") for entry in timeline["entries"])
    assert timeline["causality"] == "OBSERVATIONAL_ONLY"
    assert timeline["conclusions"] == [{
        "evaluation_id": evaluation.pk, "rule_code": "NO_RESURRECTION", "status": "FAIL",
        "reason_code": "ACTIVE_AFTER_VERIFIED_DELETION", "classification": "CONFIRMED_VIOLATION",
        "evidence_uri": f"runs/{run.pk}/evidence/f.json",
        "claim": "Policy violation is confirmed by recorded rule evidence; root cause is not inferred.",
    }]


def test_missing_timestamps_are_not_synthesized_and_unknown_cause_is_explicit(run):
    now = timezone.now()
    EventTrace.objects.create(
        run=run, event_id="event", delivery_id="delivery", correlation_id="corr", entity_ref="member-1",
        event_type="USER_DELETED", consumer="search", created_at=now, delivery_status="DELIVERED",
    )
    FaultAction.objects.create(
        run=run, fault_kind=FaultAction.Kind.DELAY, target_component="search", status=FaultAction.Status.PENDING,
        request_json={"action": "HOLD_DELIVERY", "delivery_id": "delivery"},
    )
    RuleEvaluation.objects.create(
        run=run, rule_code="NO_RESURRECTION", status=VerdictStatus.INCONCLUSIVE, decided_at=now,
        reason_code="FOLLOW_UP_OBSERVATION_MISSING", expected_json={}, observed_json={}, evidence_refs=[],
        confidence=RuleEvaluation.Confidence.INSUFFICIENT_EVIDENCE,
    )

    timeline = build_timeline(run)

    assert [entry["kind"] for entry in timeline["entries"]] == ["EVENT_CREATED", "ORACLE_VERDICT"]
    assert timeline["conclusions"][0]["classification"] == "UNKNOWN_CAUSE"
    assert "insufficient" in timeline["conclusions"][0]["claim"].lower()


def test_timeline_endpoint_is_owner_scoped_and_preserves_execution_outcome_separation(run, django_user_model):
    Run.objects.filter(pk=run.pk).update(execution_state=ExecutionState.ERROR, test_outcome=None)
    client = APIClient()
    client.force_login(run.requested_by)

    response = client.get(f"/api/v1/runs/{run.pk}/timeline/")

    assert response.status_code == 200
    assert response.json()["execution_state"] == ExecutionState.ERROR
    assert response.json()["test_outcome"] is None
    other = django_user_model.objects.create_user(username="timeline-other")
    client.force_login(other)
    assert client.get(f"/api/v1/runs/{run.pk}/timeline/").status_code == 404
