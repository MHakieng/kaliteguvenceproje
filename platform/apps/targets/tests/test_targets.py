import pytest
from apps.targets.models import TargetCapabilitySnapshot
from apps.targets.models import TestTarget as Target
from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db
TARGETS = "/api/v1/targets/"
REFERENCE = {
    "name": "Reference",
    "kind": "REFERENCE",
    "mode": "INSTRUMENTED",
    "base_url": "http://localhost:8001/",
    "adapter_key": "reference",
    "endpoint_paths": {"create": "/api/v1/profiles/", "read": "/api/v1/profiles/{id}/"},
    "auth_env_key": "SUT_REFERENCE_TEST_TOKEN",
}


@pytest.fixture(autouse=True)
def local_ports(monkeypatch):
    monkeypatch.setenv("PLATFORM_PORT", "8000")
    monkeypatch.setenv("SUT_REFERENCE_PORT", "8001")
    monkeypatch.setenv("SUT_SECONDARY_PORT", "8002")


@pytest.fixture
def owner_client(django_user_model):
    client = APIClient()
    client.force_login(django_user_model.objects.create_user(username="owner"))
    return client


def test_register_list_and_update_target_configuration(owner_client, monkeypatch):
    monkeypatch.setenv("SUT_REFERENCE_TEST_TOKEN", "private-value-123")
    created = owner_client.post(TARGETS, REFERENCE, format="json")
    assert created.status_code == 201
    body = created.json()
    assert body["base_url"] == "http://127.0.0.1:8001"
    assert body["last_health_status"] == "UNCHECKED" and body["last_health_at"] is None
    target = Target.objects.get(pk=body["id"])
    assert target.auth_env_key == "SUT_REFERENCE_TEST_TOKEN"
    assert "private-value-123" not in str(target.__dict__) and b"private-value-123" not in created.content
    assert not target.capability_snapshots.exists()

    secondary = owner_client.post(TARGETS, REFERENCE | {
        "name": "Secondary", "kind": "SECONDARY", "mode": "BLACK_BOX",
        "base_url": "http://127.0.0.1:8002", "adapter_key": "secondary", "auth_env_key": "",
        "endpoint_paths": {"read": "/v2/members/{member_id}/status/"},
    }, format="json")
    assert secondary.status_code == 201
    assert {item["name"] for item in owner_client.get(TARGETS).json()["results"]} == {"Reference", "Secondary"}
    changed = owner_client.patch(
        f'{TARGETS}{body["id"]}/', {"endpoint_paths": {"health": "/health/"}}, format="json"
    )
    assert changed.status_code == 200 and changed.json()["endpoint_paths"] == {"health": "/health/"}


@pytest.mark.parametrize("bad_url", [
    "http://external.test:8001", "http://localhost:8000", "http://localhost:9999",
    "https://localhost:8001", "http://user:secret@localhost:8001",
    "http://localhost.example.test:8001", "http://127.1:8001", "http://localhost:8001/redirect",
    "http://localhost:8001?token=secret", " http://localhost:8001",
])
def test_disallowed_origins_are_never_registered(owner_client, bad_url):
    response = owner_client.post(TARGETS, REFERENCE | {"base_url": bad_url}, format="json")
    assert response.status_code == 400
    assert "base_url" in response.json()["error"]["details"]
    assert not Target.objects.exists()


@pytest.mark.parametrize("change", [
    {"environment_label": "production"},
    {"mode": "BLACK_BOX"},
    {"token": "private-value"},
    {"auth_env_key": "Bearer private-value"},
    {"endpoint_paths": {"health": "//external.test/"}},
    {"endpoint_paths": {"health": "/health/?token=value"}},
    {"endpoint_paths": {"read": "/v2/../status/"}},
    {"last_health_status": "HEALTHY"},
])
def test_invalid_configuration_is_rejected(owner_client, change):
    assert owner_client.post(TARGETS, REFERENCE | change, format="json").status_code == 400
    assert not Target.objects.exists()


def test_targets_are_owner_scoped(owner_client, django_user_model):
    created = owner_client.post(TARGETS, REFERENCE, format="json").json()
    detail = f'{TARGETS}{created["id"]}/'
    other = APIClient()
    assert other.post(TARGETS, REFERENCE, format="json").status_code == 403
    other.force_login(django_user_model.objects.create_user(username="another"))
    assert other.get(TARGETS).json() == {"count": 0, "next": None, "previous": None, "results": []}
    assert other.get(detail).status_code == 404
    assert other.patch(detail, {"enabled": False}, format="json").status_code == 404


def test_snapshot_is_linked_and_configuration_change_clears_health(owner_client):
    key = owner_client.post(TARGETS, REFERENCE, format="json").json()["id"]
    target = Target.objects.get(pk=key)
    record = TargetCapabilitySnapshot.objects.create(
        target=target, capabilities_json={"read": True}, source=TargetCapabilitySnapshot.Source.MANUAL
    )
    assert not record.is_valid and record.captured_at is not None
    assert target.capability_snapshots.get().capabilities_json == {"read": True}
    target.last_health_status = Target.Health.HEALTHY
    target.last_health_at = timezone.now()
    target.save(update_fields=("last_health_status", "last_health_at"))
    response = owner_client.patch(f"{TARGETS}{key}/", {"adapter_key": "new-reference"}, format="json")
    assert response.status_code == 200
    target.refresh_from_db()
    assert target.last_health_status == Target.Health.UNCHECKED and target.last_health_at is None


def test_configured_nondefault_port_and_model_validation(owner_client, monkeypatch):
    monkeypatch.setenv("SUT_REFERENCE_PORT", "8101")
    payload = REFERENCE | {"base_url": "http://LOCALHOST:8101"}
    response = owner_client.post(TARGETS, payload, format="json")
    assert response.status_code == 201 and response.json()["base_url"] == "http://127.0.0.1:8101"
    target = Target.objects.get(pk=response.json()["id"])
    target.base_url = "http://localhost:8001"
    with pytest.raises(ValidationError, match="allowed loopback"):
        target.full_clean()


@pytest.mark.parametrize(("adapter_key", "fails", "error"), [
    ("mapped-http", False, None),
    ("mapped-http", True, "CONNECTION_ERROR"),
    ("unregistered", False, "UNSUPPORTED_CAPABILITY"),
])
def test_target_check_persists_status_and_normalized_snapshot(owner_client, monkeypatch, adapter_key, fails, error):
    import httpx
    from common.http import LocalHTTPClient

    def respond(request):
        if fails:
            raise httpx.ConnectError("private transport details")
        if request.url.path == "/features/":
            return httpx.Response(200, json={"capabilities": ["read", "EVENT_DROP"]})
        assert request.url.path == "/health/"
        return httpx.Response(200)

    monkeypatch.setattr(
        "apps.targets.connection.LocalHTTPClient", lambda: LocalHTTPClient(transport=httpx.MockTransport(respond))
    )
    created = owner_client.post(TARGETS, REFERENCE | {
        "adapter_key": adapter_key, "auth_env_key": "",
        "endpoint_paths": {"read": "/records/{id}/", "capabilities": "/features/"},
        "response_mapping": {"state": "condition"},
    }, format="json")
    assert created.status_code == 201
    target = Target.objects.get(pk=created.json()["id"])
    result = owner_client.post(f"{TARGETS}{target.pk}/check/")
    status = "UNHEALTHY" if error else "HEALTHY"
    capabilities = [] if error else ["READ"]
    assert result.status_code == 200
    assert result.json() == {"status": status, "capabilities": capabilities, "error_code": error}
    snapshot = target.capability_snapshots.get()
    assert snapshot.is_valid == (error is None)
    assert snapshot.capabilities_json == {"capabilities": capabilities}
    assert snapshot.validation_message == (error or "")
    target.refresh_from_db()
    assert target.last_health_status == status and target.last_health_at is not None
