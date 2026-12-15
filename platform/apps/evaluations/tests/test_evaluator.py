from datetime import timedelta

import pytest
from common.schemas import Availability, EntityState, VerdictStatus
from django.utils import timezone

from apps.evaluations.models import RuleEvaluation
from apps.evaluations.services.evaluator import evaluate_run
from apps.executions.models import ExecutionState, Observation, RunStep
from apps.executions.models import TestRun as Run
from apps.policies.models import LifecyclePolicy
from apps.policies.services.snapshot import create_revision as create_policy_revision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.snapshot import create_revision as create_scenario_revision
from apps.targets.models import TestTarget as Target

pytestmark = pytest.mark.django_db

ENTITY_ID = "oracle-member"


def policy(*rules):
    return {
        "schema_version": "1.0", "domain": "USER_PROFILE", "components": ["search"],
        "rules": list(rules),
    }


def rule(code, **values):
    return {"code": code, "enabled": True, "scope": ["search"], **values}


def make_run(django_user_model, definition):
    owner = django_user_model.objects.create_user(username="oracle-owner")
    target = Target.objects.create(
        owner=owner, name="Oracle target", kind="REFERENCE", mode="INSTRUMENTED",
        base_url="http://127.0.0.1:8001", adapter_key="reference",
    )
    lifecycle = LifecyclePolicy.objects.create(name="Oracle policy", created_by=owner)
    revision = create_policy_revision(lifecycle.pk, definition)
    scenario = Scenario.objects.create(code="T08", name="Oracle scenario", priority="P0", required_mode="INSTRUMENTED")
    scenario_revision = create_scenario_revision(scenario.pk, {"code": "T08", "steps": [{"action": "CREATE", "alias": "u"}]})
    return Run.objects.create(
        target=target, scenario_revision=scenario_revision, policy_revision=revision, requested_by=owner,
        mode=target.mode, environment_label=target.environment_label, timeout_budget_ms=5_000,
        target_snapshot={"base_url": target.base_url, "adapter_key": "reference", "endpoint_paths": {}, "response_mapping": {}, "auth_env_key": ""},
        target_capability_snapshot={"capabilities": ["COMPONENT_OBSERVATION", "EVENT_TRACE"]},
        policy_snapshot=revision.definition_json, scenario_snapshot=scenario_revision.definition_json,
    )


def mutation(run, index, action, elapsed_ms, version=None):
    return RunStep.objects.create(
        run=run, index=index, action=action, status=RunStep.Status.COMPLETED,
        output_snapshot={"elapsed_ms": elapsed_ms, "entity_ref": {"entity_id": ENTITY_ID, "entity_version": version}},
    )


def observed(run, step, state, elapsed_ms, version, *, availability=Availability.AVAILABLE):
    return Observation.objects.create(
        run=run, step=step, entity_ref=ENTITY_ID, component="search",
        observed_at=timezone.now() + timedelta(milliseconds=elapsed_ms), elapsed_ms=elapsed_ms,
        availability=availability, state=state, entity_version=version,
        raw_evidence_ref=f"observation:{elapsed_ms}",
    )


def test_t08_faulty_persists_confirmed_no_resurrection_violation(django_user_model):
    run = make_run(django_user_model, policy(rule("NO_RESURRECTION", observation_window_ms=50)))
    mutation(run, 0, "CREATE", 0, 1)
    delete = mutation(run, 1, "DELETE", 10, 3)
    observed(run, delete, EntityState.DELETED, 20, 3)
    observed(run, delete, EntityState.ACTIVE, 80, 2)

    result = evaluate_run(run.pk, ["NO_RESURRECTION"], now_elapsed_ms=80)

    run.refresh_from_db()
    evaluation = run.rule_evaluations.get(rule_code="NO_RESURRECTION")
    violation = evaluation.violations.get()
    assert result["run_outcome"] == VerdictStatus.FAIL
    assert run.test_outcome == VerdictStatus.FAIL
    assert (evaluation.status, evaluation.reason_code, evaluation.confidence) == (
        VerdictStatus.FAIL, "ACTIVE_AFTER_VERIFIED_DELETION", RuleEvaluation.Confidence.CONFIRMED_VIOLATION,
    )
    assert violation.violation_code == evaluation.reason_code
    assert violation.entity_ref == ENTITY_ID and violation.evidence_refs == ["observation:20", "observation:80"]


def test_t08_healthy_persists_pass_without_a_violation(django_user_model):
    run = make_run(django_user_model, policy(rule("NO_RESURRECTION", observation_window_ms=50)))
    mutation(run, 0, "CREATE", 0, 1)
    delete = mutation(run, 1, "DELETE", 10, 3)
    observed(run, delete, EntityState.DELETED, 20, 3)
    observed(run, delete, EntityState.DELETED, 80, 3)

    result = evaluate_run(run.pk, ["NO_RESURRECTION"], now_elapsed_ms=80)

    run.refresh_from_db()
    evaluation = run.rule_evaluations.get(rule_code="NO_RESURRECTION")
    assert result["run_outcome"] == VerdictStatus.PASS
    assert run.test_outcome == VerdictStatus.PASS
    assert evaluation.status == VerdictStatus.PASS and not evaluation.violations.exists()


def test_missing_observations_persist_inconclusive_instead_of_a_product_failure(django_user_model):
    run = make_run(django_user_model, policy(rule("NO_RESURRECTION", observation_window_ms=50)))
    mutation(run, 0, "CREATE", 0, 1)
    mutation(run, 1, "DELETE", 10, 3)

    result = evaluate_run(run.pk, ["NO_RESURRECTION"], now_elapsed_ms=80)

    run.refresh_from_db()
    evaluation = run.rule_evaluations.get(rule_code="NO_RESURRECTION")
    assert result["run_outcome"] == VerdictStatus.INCONCLUSIVE
    assert run.test_outcome == VerdictStatus.INCONCLUSIVE
    assert (evaluation.status, evaluation.confidence) == (
        VerdictStatus.INCONCLUSIVE, RuleEvaluation.Confidence.INSUFFICIENT_EVIDENCE,
    )


def test_pending_verdict_is_persisted_without_writing_a_terminal_run_outcome(django_user_model):
    run = make_run(django_user_model, policy(rule("NO_RESURRECTION", observation_window_ms=100)))
    mutation(run, 0, "CREATE", 0, 1)
    delete = mutation(run, 1, "DELETE", 10, 3)
    observed(run, delete, EntityState.DELETED, 20, 3)
    observed(run, delete, EntityState.DELETED, 30, 3)

    result = evaluate_run(run.pk, ["NO_RESURRECTION"], now_elapsed_ms=50)

    run.refresh_from_db()
    assert result["run_outcome"] is None and run.test_outcome is None
    assert run.rule_evaluations.get(rule_code="NO_RESURRECTION").status == VerdictStatus.PENDING


def test_each_requested_rule_has_its_own_persisted_verdict_and_fail_wins_aggregation(django_user_model):
    definition = policy(
        rule("NO_RESURRECTION", observation_window_ms=50),
        rule("NO_STALE_OVERWRITE"),
    )
    run = make_run(django_user_model, definition)
    mutation(run, 0, "CREATE", 0, 1)
    delete = mutation(run, 1, "DELETE", 10, 3)
    observed(run, delete, EntityState.DELETED, 20, 3)
    observed(run, delete, EntityState.ACTIVE, 80, 2)

    result = evaluate_run(run.pk, ["NO_RESURRECTION", "NO_STALE_OVERWRITE"], now_elapsed_ms=80)

    assert result["run_outcome"] == VerdictStatus.FAIL
    assert set(run.rule_evaluations.values_list("rule_code", flat=True)) == {"NO_RESURRECTION", "NO_STALE_OVERWRITE"}
    assert set(run.rule_evaluations.values_list("status", flat=True)) == {VerdictStatus.FAIL}


def test_all_five_rules_are_persisted_separately_for_one_run(django_user_model):
    definition = policy(
        rule("DELETE_PROPAGATION", deadline_ms=50),
        rule("NO_RESURRECTION", observation_window_ms=50),
        rule("NO_STALE_OVERWRITE"),
        rule("CONVERGENCE_DEADLINE", deadline_ms=50),
        rule("RECOVERY_CONSISTENCY", deadline_ms=50),
    )
    run = make_run(django_user_model, definition)
    mutation(run, 0, "CREATE", 0, 1)
    delete = mutation(run, 1, "DELETE", 10, 3)
    observed(run, delete, EntityState.DELETED, 20, 3)
    observed(run, delete, EntityState.ACTIVE, 80, 2)

    result = evaluate_run(run.pk, [item["code"] for item in definition["rules"]], now_elapsed_ms=80)

    run.refresh_from_db()
    assert result["run_outcome"] == VerdictStatus.FAIL
    assert set(run.rule_evaluations.values_list("rule_code", flat=True)) == {item["code"] for item in definition["rules"]}
    assert run.rule_evaluations.get(rule_code="RECOVERY_CONSISTENCY").status == VerdictStatus.SKIPPED


@pytest.mark.parametrize("state", (ExecutionState.ERROR, ExecutionState.CANCELLED))
def test_execution_error_or_cancellation_cannot_be_converted_to_product_fail(django_user_model, state):
    run = make_run(django_user_model, policy(rule("NO_RESURRECTION", observation_window_ms=50)))
    mutation(run, 0, "CREATE", 0, 1)
    delete = mutation(run, 1, "DELETE", 10, 3)
    observed(run, delete, EntityState.DELETED, 20, 3)
    observed(run, delete, EntityState.ACTIVE, 80, 2)
    Run.objects.filter(pk=run.pk).update(execution_state=state)

    result = evaluate_run(run.pk, ["NO_RESURRECTION"], now_elapsed_ms=80)

    run.refresh_from_db()
    assert result == {"evaluations": [], "run_outcome": None, "aggregate_reason_code": "EXECUTION_NOT_EVALUABLE"}
    assert run.test_outcome is None and not run.rule_evaluations.exists()
