import json

import pytest
from common.schemas import VerdictStatus
from django.utils import timezone
from rest_framework.test import APIClient

from apps.evaluations.models import RuleEvaluation, RuleViolation
from apps.evidence.models import EvidenceArtifact, ReportSnapshot
from apps.evidence.services.export import ReportNotReady, create_report_snapshot
from apps.executions.models import CleanupState, ExecutionState
from apps.executions.models import TestRun as Run
from apps.policies.models import LifecyclePolicy
from apps.policies.services.snapshot import create_revision as create_policy_revision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.snapshot import create_revision as create_scenario_revision
from apps.targets.models import TestTarget as Target

pytestmark = pytest.mark.django_db


@pytest.fixture
def run(django_user_model):
    owner = django_user_model.objects.create_user(username="report-owner")
    target = Target.objects.create(
        owner=owner, name="Report target", kind="REFERENCE", mode="INSTRUMENTED",
        base_url="http://127.0.0.1:8001", adapter_key="reference",
    )
    policy = LifecyclePolicy.objects.create(name="Report policy", created_by=owner)
    policy_revision = create_policy_revision(policy.pk, {
        "schema_version": "1.0", "domain": "USER_PROFILE", "components": ["search"],
        "rules": [{"code": "NO_RESURRECTION", "enabled": True, "scope": ["search"], "observation_window_ms": 100}],
    })
    scenario = Scenario.objects.create(code="T08", name="Report scenario", priority="P0", required_mode="INSTRUMENTED")
    scenario_revision = create_scenario_revision(scenario.pk, {
        "code": "T08",
        "steps": [
            {"action": "CREATE", "alias": "u"},
            {"action": "DELETE", "alias": "u"},
        ],
    })
    run = Run.objects.create(
        target=target, scenario_revision=scenario_revision, policy_revision=policy_revision, requested_by=owner,
        mode=target.mode, environment_label=target.environment_label, timeout_budget_ms=5_000,
        target_snapshot={
            "base_url": target.base_url, "adapter_key": "reference", "endpoint_paths": {},
            "response_mapping": {}, "auth_env_key": "private-token",
        },
        target_capability_snapshot={"capabilities": ["COMPONENT_OBSERVATION"]},
        policy_snapshot=policy_revision.definition_json, scenario_snapshot=scenario_revision.definition_json,
    )
    Run.objects.filter(pk=run.pk).update(
        execution_state=ExecutionState.COMPLETED, test_outcome=VerdictStatus.FAIL,
        finished_at=timezone.now(), cleanup_state=CleanupState.COMPLETED,
        cleanup_result={"token": "private-token", "status": "completed"},
    )
    return Run.objects.get(pk=run.pk)


def add_real_records(run):
    evaluation = RuleEvaluation.objects.create(
        run=run, rule_code="NO_RESURRECTION", status=VerdictStatus.FAIL, decided_at=timezone.now(),
        reason_code="ACTIVE_AFTER_VERIFIED_DELETION",
        expected_json={"email": "real@example.test"},
        observed_json={"display_name": "Real Person", "state": "ACTIVE"},
        evidence_refs=["runs/example/evidence/observation.json"],
        confidence=RuleEvaluation.Confidence.CONFIRMED_VIOLATION,
    )
    RuleViolation.objects.create(
        evaluation=evaluation, violation_code="ACTIVE_AFTER_VERIFIED_DELETION", component="search",
        entity_ref="member-1", description="Persisted violation evidence", evidence_refs=[],
    )
    EvidenceArtifact.objects.create(
        run=run, kind=EvidenceArtifact.Kind.OBSERVATION,
        relative_path=f"runs/{run.pk}/evidence/observation.json",
        payload_json={"token": "private-token", "email": "real@example.test"}, sha256="a" * 64, redacted=True,
    )
    return evaluation


def test_report_snapshot_is_sanitized_reloadable_and_frozen(run):
    evaluation = add_real_records(run)

    snapshot = create_report_snapshot(run.pk)
    original_summary = snapshot.summary_json

    serialized = json.dumps(original_summary)
    assert snapshot.schema_version == "1.0"
    assert original_summary["frozen_configuration"]["policy_snapshot"] == run.policy_snapshot
    assert original_summary["run"]["cleanup_result"]["token"] == "[REDACTED]"
    assert original_summary["rule_evaluations"][0]["status"] == VerdictStatus.FAIL
    assert original_summary["evidence"][0]["uri"].startswith(f"runs/{run.pk}/")
    for private_value in ("private-token", "real@example.test", "Real Person"):
        assert private_value not in serialized

    Run.objects.filter(pk=run.pk).update(test_outcome=VerdictStatus.PASS)
    RuleEvaluation.objects.filter(pk=evaluation.pk).update(status=VerdictStatus.PASS, reason_code="CHANGED_LATER")
    reloaded = create_report_snapshot(run.pk)

    assert reloaded.pk == snapshot.pk
    assert reloaded.summary_json == original_summary
    assert ReportSnapshot.objects.filter(run=run).count() == 1


def test_report_endpoints_are_owner_scoped_and_html_uses_frozen_snapshot(run, django_user_model):
    add_real_records(run)
    client = APIClient()
    client.force_login(run.requested_by)

    json_response = client.get(f"/api/v1/runs/{run.pk}/report/")
    html_response = client.get(f"/api/v1/runs/{run.pk}/report/?format=html")

    assert json_response.status_code == 200
    assert json_response.json()["run"]["execution_state"] == ExecutionState.COMPLETED
    assert html_response.status_code == 200
    assert "text/html" in html_response["Content-Type"]
    html = html_response.content.decode()
    assert "DataJourney run report" in html
    assert "private-token" not in html
    assert "real@example.test" not in html

    other = django_user_model.objects.create_user(username="report-other")
    client.force_login(other)
    assert client.get(f"/api/v1/runs/{run.pk}/report/").status_code == 404


def test_report_preserves_error_execution_without_turning_it_into_fail(run):
    Run.objects.filter(pk=run.pk).update(execution_state=ExecutionState.ERROR, test_outcome=None)

    snapshot = create_report_snapshot(run.pk)

    assert snapshot.summary_json["run"]["execution_state"] == ExecutionState.ERROR
    assert snapshot.summary_json["run"]["test_outcome"] is None


def test_non_terminal_run_has_no_report_snapshot(run):
    Run.objects.filter(pk=run.pk).update(execution_state=ExecutionState.RUNNING)

    with pytest.raises(ReportNotReady):
        create_report_snapshot(run.pk)

    assert not ReportSnapshot.objects.filter(run=run).exists()
