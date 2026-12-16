import pytest
from django.test import Client
from django.utils import timezone

from apps.dashboard.forms import RunStartForm
from apps.evaluations.models import RuleEvaluation
from apps.executions.models import ExecutionState
from apps.executions.models import TestRun as Run
from apps.policies.models import LifecyclePolicy
from apps.policies.services.snapshot import create_revision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.catalog import load_catalog
from apps.targets.models import TargetCapabilitySnapshot
from apps.targets.models import TestTarget as Target


@pytest.fixture
def run_page(django_user_model):
    user = django_user_model.objects.create_user(username="run-ui", password="local-password")
    load_catalog()
    scenario = Scenario.objects.get(code="T16")
    policy = LifecyclePolicy.objects.create(created_by=user, name="Run UI policy")
    revision = create_revision(policy.pk, scenario.active_revision.definition_json["policy"])
    target = Target.objects.create(
        owner=user, name="Run UI secondary", kind=Target.Kind.SECONDARY, mode=Target.Mode.BLACK_BOX,
        base_url="http://127.0.0.1:8002", adapter_key="secondary", last_health_status=Target.Health.HEALTHY,
        last_health_at=timezone.now(),
    )
    TargetCapabilitySnapshot.objects.create(
        target=target, source=TargetCapabilitySnapshot.Source.MANUAL, is_valid=True,
        capabilities_json={"capabilities": ["CREATE", "READ", "UPDATE", "DELETE"]},
    )
    client = Client(enforce_csrf_checks=True)
    client.get("/accounts/login/")
    token = client.cookies["csrftoken"].value
    assert client.post("/accounts/login/", {
        "username": user.username, "password": "local-password", "csrfmiddlewaretoken": token,
    }).status_code == 302
    return client, user, target, revision, scenario


def _queue_from_form(client, target, revision, scenario):
    return client.post("/runs/", {
        "target": target.pk, "policy_revision": revision.pk, "scenario": scenario.pk,
        "variant": "", "seed": "", "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
    })


@pytest.mark.django_db
def test_run_form_queues_and_detail_keeps_error_separate_from_verdict(run_page):
    client, user, target, revision, scenario = run_page
    assert client.get("/runs/").status_code == 200
    started = _queue_from_form(client, target, revision, scenario)
    assert started.status_code == 302
    run = Run.objects.get(requested_by=user)
    assert started.url == f"/runs/{run.pk}/" and run.execution_state == ExecutionState.QUEUED

    RuleEvaluation.objects.create(
        run=run, rule_code="DELETE_PROPAGATION", status="PASS", reason_code="DELETE_CONFIRMED",
        decided_at=timezone.now(), confidence=RuleEvaluation.Confidence.SUPPORTED,
    )
    run.execution_state = ExecutionState.ERROR
    run.terminal_reason = "CONNECTION_ERROR"
    run.save(update_fields=("execution_state", "terminal_reason"))
    detail = client.get(f"/runs/{run.pk}/")
    assert detail.status_code == 200
    content = detail.content.decode()
    assert "CONNECTION_ERROR" in content and "DELETE_PROPAGATION" in content
    assert "data-run-status-url" in content and "Ürün sonucu: <strong data-test-outcome>—" in content
    assert 'aria-live="polite"' in content and "data-run-status-error" in content
    assert "FAIL" not in content
    assert run.test_outcome is None


@pytest.mark.django_db
def test_run_cancel_form_marks_queued_run_cancelled(run_page):
    client, user, target, revision, scenario = run_page
    _queue_from_form(client, target, revision, scenario)
    run = Run.objects.get(requested_by=user)
    cancelled = client.post(
        f"/runs/{run.pk}/cancel/", {"csrfmiddlewaretoken": client.cookies["csrftoken"].value},
    )
    assert cancelled.status_code == 302
    run.refresh_from_db()
    assert run.execution_state == ExecutionState.CANCELLED and run.test_outcome is None


@pytest.mark.django_db
def test_run_form_uses_human_labels_without_changing_choice_values(run_page):
    _, user, target, revision, _ = run_page
    t08 = Scenario.objects.get(code="T08")
    form = RunStartForm(user=user)

    labels = {
        name: {str(value): label for value, label in form.fields[name].choices if value != ""}
        for name in ("target", "policy_revision", "scenario")
    }

    assert labels["target"][str(target.pk)] == target.name
    assert labels["policy_revision"][str(revision.pk)] == f"{revision.policy.name} — Revizyon {revision.version}"
    assert labels["scenario"][str(t08.pk)] == f"T08 — {t08.name}"


def _t08_form_data(user, *, components):
    load_catalog()
    scenario = Scenario.objects.get(code="T08")
    target = Target.objects.create(
        owner=user, name="T08 reference", kind=Target.Kind.REFERENCE, mode=Target.Mode.INSTRUMENTED,
        base_url="http://127.0.0.1:8001", adapter_key="reference", auth_env_key="SUT_REFERENCE_TEST_TOKEN",
        last_health_status=Target.Health.HEALTHY, last_health_at=timezone.now(),
    )
    TargetCapabilitySnapshot.objects.create(
        target=target, source=TargetCapabilitySnapshot.Source.DISCOVERED, is_valid=True,
        capabilities_json={"capabilities": scenario.active_revision.definition_json["requires"]},
    )
    policy = LifecyclePolicy.objects.create(created_by=user, name="T08 policy")
    revision = create_revision(policy.pk, {
        "schema_version": "1.0", "domain": "USER_PROFILE", "components": components,
        "rules": [{"code": "NO_RESURRECTION", "enabled": True, "observation_window_ms": 3000}],
    })
    return target, revision, scenario


@pytest.mark.django_db
def test_t08_scope_mismatch_is_a_form_error_without_creating_a_run(django_user_model):
    user = django_user_model.objects.create_user(username="t08-form-error")
    target, revision, scenario = _t08_form_data(user, components=["primary", "cache", "search"])
    client = Client()
    client.force_login(user)

    response = client.post("/runs/", {
        "target": target.pk, "policy_revision": revision.pk, "scenario": scenario.pk,
        "variant": "healthy", "seed": "11",
    })

    assert response.status_code == 200
    assert "requires prior observation steps for its scope" in response.content.decode()
    assert not Run.objects.filter(requested_by=user).exists()


@pytest.mark.django_db
def test_t08_healthy_form_submission_queues_a_run_for_search_scope(django_user_model):
    user = django_user_model.objects.create_user(username="t08-form-ready")
    target, revision, scenario = _t08_form_data(user, components=["search"])
    client = Client()
    client.force_login(user)

    response = client.post("/runs/", {
        "target": target.pk, "policy_revision": revision.pk, "scenario": scenario.pk,
        "variant": "healthy", "seed": "11",
    })

    assert response.status_code == 302, response.context["form"].errors.as_text()
    run = Run.objects.get(requested_by=user)
    assert run.target == target and run.policy_revision == revision
    assert run.variant == "healthy" and run.requested_seed == 11 and run.scenario_revision.scenario == scenario


@pytest.mark.django_db
def test_run_list_filters_and_accessible_summary_preserve_run_scope(run_page):
    client, user, target, revision, scenario = run_page
    _queue_from_form(client, target, revision, scenario)
    completed = Run.objects.get(requested_by=user)
    Run.objects.filter(pk=completed.pk).update(execution_state=ExecutionState.COMPLETED, test_outcome="FAIL")
    _queue_from_form(client, target, revision, scenario)
    queued = Run.objects.exclude(pk=completed.pk).get()

    response = client.get("/runs/?state=COMPLETED&outcome=FAIL")
    assert response.status_code == 200
    assert list(response.context["runs"].values_list("pk", flat=True)) == [completed.pk]
    content = response.content.decode()
    assert "Koşu özeti" in content and 'aria-label="Koşu filtreleri"' in content
    assert "Ana içeriğe geç" in content and 'id="main-content"' in content

    invalid = client.get("/runs/?state=NOT_A_STATE")
    assert invalid.status_code == 200
    assert "Geçersiz yürütme filtresi yok sayıldı." in invalid.content.decode()
    assert queued.pk in invalid.context["runs"].values_list("pk", flat=True)
