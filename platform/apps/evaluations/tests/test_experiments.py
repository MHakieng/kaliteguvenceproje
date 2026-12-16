from datetime import timedelta
from pathlib import Path

import pytest
from common.schemas import Availability, EntityState
from django.utils import timezone

from apps.evaluations.models import RuleEvaluation
from apps.evaluations.services.experiments import (
    build_rows,
    load_ground_truth,
    summarize,
    write_results,
)
from apps.executions.models import ExecutionState, Observation, RunStep
from apps.executions.models import TestRun as Run
from apps.policies.models import LifecyclePolicy
from apps.policies.services.snapshot import create_revision as create_policy_revision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.snapshot import create_revision as create_scenario_revision
from apps.targets.models import TestTarget as Target


@pytest.fixture
def experiment_runs(django_user_model):
    user = django_user_model.objects.create_user(username="experiment-owner")
    target = Target.objects.create(
        owner=user, name="Experiment target", kind="REFERENCE", mode="INSTRUMENTED",
        base_url="http://127.0.0.1:8001", adapter_key="reference",
    )
    policy = LifecyclePolicy.objects.create(name="Experiment policy", created_by=user)
    policy_revision = create_policy_revision(policy.pk, {
        "schema_version": "1.0", "domain": "USER_PROFILE", "components": ["search"],
        "rules": [{"code": "NO_RESURRECTION", "enabled": True, "scope": ["search"], "observation_window_ms": 100}],
    })
    scenario = Scenario.objects.create(code="T08", name="Experiment scenario", priority="P0", required_mode="INSTRUMENTED")
    scenario_revision = create_scenario_revision(scenario.pk, {
        "code": "T08", "steps": [{"action": "CREATE", "alias": "u"}, {"action": "DELETE", "alias": "u"}],
    })
    started = timezone.now()
    run = Run.objects.create(
        target=target, scenario_revision=scenario_revision, policy_revision=policy_revision, requested_by=user,
        mode=target.mode, environment_label=target.environment_label, timeout_budget_ms=5_000,
        target_snapshot={}, target_capability_snapshot={}, policy_snapshot=policy_revision.definition_json,
        scenario_snapshot={"code": "T08"}, variant="faulty", started_at=started,
        finished_at=started + timedelta(milliseconds=200), execution_state=ExecutionState.COMPLETED,
    )
    step = RunStep.objects.create(run=run, index=1, action="DELETE", started_at=started, finished_at=started)
    Observation.objects.create(
        run=run, step=step, entity_ref="member-1", component="search", observed_at=started + timedelta(milliseconds=75),
        elapsed_ms=75, availability=Availability.AVAILABLE, state=EntityState.ACTIVE, entity_version=2,
    )
    RuleEvaluation.objects.create(
        run=run, rule_code="NO_RESURRECTION", status="FAIL", reason_code="ACTIVE_AFTER_VERIFIED_DELETION",
        decided_at=started + timedelta(milliseconds=90), confidence=RuleEvaluation.Confidence.CONFIRMED_VIOLATION,
    )
    return Run.objects.prefetch_related("steps", "observations", "rule_evaluations").get(pk=run.pk)


@pytest.mark.django_db
def test_experiment_rows_bind_all_methods_to_actual_run_and_keep_inconclusive_out_of_confusion_matrix(experiment_runs, tmp_path):
    ground_truth = load_ground_truth(Path(__file__).resolve().parents[4] / "docs/experiments/ground_truth.json")
    rows = build_rows([experiment_runs], ground_truth)
    assert {row["method"] for row in rows} == {"BASELINE_A", "BASELINE_B", "DATAJOURNEY"}
    assert {row["run_id"] for row in rows} == {str(experiment_runs.pk)}
    assert all(row["classification"] == "TP" for row in rows)
    assert {row["detection_ms"] for row in rows} == {75, 90}

    rows[0]["ground_truth_status"] = "INCONCLUSIVE"
    rows[0]["classification"] = "INCONCLUSIVE"
    metrics = summarize(rows)
    assert metrics["BASELINE_A"]["TP"] == 0
    assert metrics["BASELINE_A"]["INCONCLUSIVE"] == 1
    write_results(rows, tmp_path)
    assert str(experiment_runs.pk) in (tmp_path / "results.csv").read_text()
    assert "INCONCLUSIVE" in (tmp_path / "summary.md").read_text()
