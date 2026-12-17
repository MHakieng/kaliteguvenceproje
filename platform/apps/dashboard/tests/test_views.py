import pytest
from django.test import Client
from django.utils import timezone

from apps.scenarios.services.catalog import load_catalog
from apps.targets.models import TargetCapabilitySnapshot
from apps.targets.models import TestTarget as Target


@pytest.fixture
def client_and_user(django_user_model, monkeypatch):
    monkeypatch.setenv("SUT_REFERENCE_PORT", "8001")
    user = django_user_model.objects.create_user(username="ui-user", password="local-password")
    client = Client(enforce_csrf_checks=True)
    client.get("/accounts/login/")
    token = client.cookies["csrftoken"].value
    assert client.post("/accounts/login/", {
        "username": user.username, "password": "local-password", "csrfmiddlewaretoken": token,
    }).status_code == 302
    return client, user


@pytest.mark.django_db
def test_template_flow_creates_target_policy_and_shows_catalog(client_and_user, monkeypatch):
    client, user = client_and_user
    home = client.get("/")
    assert home.status_code == 302 and home.url == "/targets/"
    target_page = client.get("/targets/")
    assert target_page.status_code == 200 and b"csrfmiddlewaretoken" in target_page.content
    target_response = client.post("/targets/", {
        "name": "Secondary UI", "kind": "SECONDARY", "mode": "BLACK_BOX",
        "base_url": "http://127.0.0.1:8002", "environment_label": "local", "adapter_key": "secondary",
        "endpoint_paths": "{}", "response_mapping": "{}", "auth_env_key": "", "enabled": "on",
        "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
    })
    assert target_response.status_code == 302
    target = Target.objects.get(owner=user)
    monkeypatch.setattr(
        "apps.dashboard.views.check_target",
        lambda checked: {"status": "HEALTHY", "capabilities": ["READ"], "error_code": None},
    )
    checked = client.post(
        f"/targets/{target.pk}/check/", {"csrfmiddlewaretoken": client.cookies["csrftoken"].value},
    )
    assert checked.status_code == 302

    policy_response = client.post("/policies/", {
        "name": "UI policy", "description": "Template form", "components": ["primary", "cache"],
        "DELETE_PROPAGATION": "on", "DELETE_PROPAGATION_deadline_ms": "500",
        "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
    })
    assert policy_response.status_code == 302
    assert user.lifecyclepolicy_set.get().active_revision is not None

    load_catalog()
    target.last_health_status = Target.Health.HEALTHY
    target.last_health_at = timezone.now()
    target.save(update_fields=("last_health_status", "last_health_at"))
    TargetCapabilitySnapshot.objects.create(
        target=target, source=TargetCapabilitySnapshot.Source.MANUAL, is_valid=True,
        capabilities_json={"capabilities": ["CREATE", "READ", "UPDATE", "DELETE"]},
    )
    catalog = client.get(f"/scenarios/?target={target.pk}")
    assert catalog.status_code == 200
    assert b"T16" in catalog.content and b"READY" in catalog.content


@pytest.mark.django_db
def test_target_form_explains_incompatible_mode(client_and_user):
    client, _ = client_and_user
    response = client.post("/targets/", {
        "name": "Wrong mode", "kind": "REFERENCE", "mode": "BLACK_BOX",
        "base_url": "http://127.0.0.1:8001", "environment_label": "local", "adapter_key": "reference",
        "endpoint_paths": "{}", "response_mapping": "{}", "auth_env_key": "", "enabled": "on",
        "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
    })
    assert response.status_code == 200
    assert b"INSTRUMENTED modu gerekir" in response.content
    assert not Target.objects.exists()
