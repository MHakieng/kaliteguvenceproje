import json
from datetime import timedelta

import pytest
from common.schemas import Availability, EntityState, VerdictStatus
from django.utils import timezone

from apps.evaluations.models import RuleEvaluation, RuleViolation
from apps.evidence.models import (
    EventTrace,
    EvidenceArtifact,
    ReplayRequest,
    ReportSnapshot,
)
from apps.evidence.services.collector import collect_run_evidence
from apps.evidence.services.redaction import redact_payload
from apps.executions.models import FaultAction, Observation, RunStep
from apps.executions.models import TestRun as Run
from apps.policies.models import LifecyclePolicy
from apps.policies.services.snapshot import create_revision as create_policy_revision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.snapshot import create_revision as create_scenario_revision
from apps.targets.models import TestTarget as Target

pytestmark = pytest.mark.django_db


@pytest.fixture
def run(django_user_model):
    owner = django_user_model.objects.create_user(username="evidence-owner")
    target = Target.objects.create(
        owner=owner, name="Evidence target", kind="REFERENCE", mode="INSTRUMENTED",
        base_url="http://127.0.0.1:8001", adapter_key="reference",
    )
    policy = LifecyclePolicy.objects.create(name="Evidence policy", created_by=owner)
    revision = create_policy_revision(policy.pk, {
        "schema_version": "1.0", "domain": "USER_PROFILE", "components": ["search"],
        "rules": [{"code": "NO_RESURRECTION", "enabled": True, "scope": ["search"], "observation_window_ms": 100}],
    })
    scenario = Scenario.objects.create(code="T08", name="Evidence scenario", priority="P0", required_mode="INSTRUMENTED")
    scenario_revision = create_scenario_revision(scenario.pk, {"code": "T08", "steps": [{"action": "CREATE", "alias": "u"}]})
    return Run.objects.create(
        target=target, scenario_revision=scenario_revision, policy_revision=revision, requested_by=owner,
        mode=target.mode, environment_label=target.environment_label, timeout_budget_ms=5_000,
        target_snapshot={"base_url": target.base_url, "adapter_key": "reference", "endpoint_paths": {}, "response_mapping": {}, "auth_env_key": ""},
        target_capability_snapshot={"capabilities": ["COMPONENT_OBSERVATION"]},
        policy_snapshot=revision.definition_json, scenario_snapshot=scenario_revision.definition_json,
    )


def test_collector_links_real_run_records_and_redacts_sensitive_values(run):
    now = timezone.now()
    step = RunStep.objects.create(
        run=run, index=0, action="CREATE", status=RunStep.Status.COMPLETED,
        input_snapshot={"profile": {"display_name": "Real Person", "email_fake": "real@example.test", "token": "private-token"}},
        output_snapshot={"authorization": "Bearer private-token", "entity_ref": {"entity_id": "member-1", "entity_version": 1}},
    )
    Observation.objects.create(
        run=run, step=step, entity_ref="member-1", component="search", observed_at=now, elapsed_ms=10,
        availability=Availability.AVAILABLE, state=EntityState.ACTIVE, entity_version=1, raw_evidence_ref="source:search:10",
    )
    FaultAction.objects.create(
        run=run, fault_kind=FaultAction.Kind.DELAY, target_component="search", status=FaultAction.Status.APPLIED,
        request_json={"token": "private-token", "action": "HOLD_DELIVERY"}, ack_json={"delivery_id": "delivery-1"},
    )
    evaluation = RuleEvaluation.objects.create(
        run=run, rule_code="NO_RESURRECTION", status=VerdictStatus.FAIL, decided_at=now,
        reason_code="ACTIVE_AFTER_VERIFIED_DELETION", expected_json={"email": "real@example.test"},
        observed_json={"observation_count": 1}, evidence_refs=["source:search:10"],
        confidence=RuleEvaluation.Confidence.CONFIRMED_VIOLATION,
    )
    RuleViolation.objects.create(
        evaluation=evaluation, violation_code="ACTIVE_AFTER_VERIFIED_DELETION", component="search",
        entity_ref="member-1", first_observed_at=now, last_observed_at=now,
        description="Confirmed violation", evidence_refs=["source:search:10"],
    )
    trace = {
        "run_id": str(run.pk), "event_id": "event-1", "delivery_id": "delivery-1", "correlation_id": "corr-1",
        "entity_id": "member-1", "event_type": "PROFILE_UPDATED", "entity_version": 1, "consumer": "search",
        "delivery_status": "DELIVERED", "created_at": now.isoformat(),
        "dispatched_at": now.isoformat(), "processed_at": (now + timedelta(milliseconds=1)).isoformat(),
    }

    result = collect_run_evidence(run.pk, event_trace=[trace, trace | {"run_id": "other-run", "delivery_id": "other"}])

    assert result == {"event_traces": 1, "artifacts_created": 6}
    event = EventTrace.objects.get(run=run, delivery_id="delivery-1")
    assert (event.event_id, event.correlation_id, event.delivery_status) == ("event-1", "corr-1", "DELIVERED")
    artifacts = list(run.evidence_artifacts.all())
    assert {artifact.kind for artifact in artifacts} == {
        EvidenceArtifact.Kind.REQUEST_META, EvidenceArtifact.Kind.RESPONSE_META,
        EvidenceArtifact.Kind.OBSERVATION, EvidenceArtifact.Kind.FAULT_ACK, EvidenceArtifact.Kind.EVENT_TRACE,
    }
    assert all(artifact.relative_path.startswith(f"runs/{run.pk}/evidence/") and len(artifact.sha256) == 64 for artifact in artifacts)
    rendered = json.dumps([artifact.payload_json for artifact in artifacts])
    assert "private-token" not in rendered and "real@example.test" not in rendered and "Real Person" not in rendered
    assert any(artifact.redacted for artifact in artifacts)

    repeated = collect_run_evidence(run.pk, event_trace=[trace])
    assert repeated == {"event_traces": 1, "artifacts_created": 0}
    assert EventTrace.objects.filter(run=run).count() == 1 and EvidenceArtifact.objects.filter(run=run).count() == 6


def test_models_support_future_report_and_replay_without_implementing_them(run):
    report = ReportSnapshot.objects.create(run=run, summary_json={"status": "PASS"}, schema_version="1.0")
    replay = ReplayRequest.objects.create(source_run=run, requested_by=run.requested_by)

    assert report.run_id == run.pk
    assert replay.new_run is None and replay.status == ReplayRequest.Status.PENDING


def test_redaction_is_recursive_for_credentials_and_profile_values():
    sanitized = redact_payload({
        "headers": {"Authorization": "Bearer private-token"},
        "profile": {"email_fake": "real@example.test", "display_name": "Real Person"},
        "nested": [{"api_token": "private-token"}],
    })

    assert sanitized == {
        "headers": {"Authorization": "[REDACTED]"},
        "profile": {"email_fake": "[REDACTED]", "display_name": "[REDACTED]"},
        "nested": [{"api_token": "[REDACTED]"}],
    }
