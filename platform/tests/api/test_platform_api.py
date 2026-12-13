from uuid import uuid4

import httpx
import pytest
from apps.policies.models import LifecyclePolicy, PolicyRevision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.catalog import load_catalog
from apps.targets.models import TestTarget as Target
from common.http import LocalHTTPClient
from rest_framework.test import APIClient

ROOT = "/api/v1/"
DEFINITION = {
    "schema_version": "1.0", "domain": "USER_PROFILE", "components": ["primary"],
    "rules": [{"code": "DELETE_PROPAGATION", "enabled": True, "deadline_ms": 1000}],
}
pytestmark = pytest.mark.django_db


@pytest.fixture
def client_and_user(django_user_model):
    owner = django_user_model.objects.create_user(username="owner")
    client = APIClient()
    client.force_login(owner)
    return client, owner


def test_authentication_csrf_and_invalid_identifiers(client_and_user):
    for resource in ("targets", "policies", "scenarios"):
        response = APIClient().get(f"{ROOT}{resource}/")
        assert response.status_code == 403
        assert set(response.json()) == {"error", "request_id"}
    client, owner = client_and_user
    strict = APIClient(enforce_csrf_checks=True)
    strict.force_login(owner)
    assert strict.post(f"{ROOT}policies/", {"name": "Policy"}, format="json").status_code == 403
    assert not LifecyclePolicy.objects.exists()
    for method, path in [
        ("get", "targets/not-a-uuid/"),
        ("get", "scenarios/not-a-uuid/"),
        ("post", "policies/not-a-uuid/revisions/"),
    ]:
        kwargs = {"data": {"definition_json": DEFINITION}, "format": "json"} if method == "post" else {}
        response = getattr(client, method)(ROOT + path, **kwargs)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"


def test_policy_api_owner_scope_validation_and_frozen_revisions(client_and_user, django_user_model):
    client, owner = client_and_user
    other = django_user_model.objects.create_user(username="other")
    other_policy = LifecyclePolicy.objects.create(name="Private", created_by=other)
    response = client.post(f"{ROOT}policies/", {"name": "Policy", "definition_json": DEFINITION}, format="json")
    assert response.status_code == 201
    policy = response.json()
    old = policy["active_revision"]
    url = f"{ROOT}policies/{policy['id']}/revisions/"
    bad = DEFINITION | {"rules": [{"code": "DELETE_PROPAGATION", "enabled": True, "deadline_ms": -1}]}
    assert client.post(url, {"definition_json": bad}, format="json").status_code == 400
    assert client.post(
        f"{ROOT}policies/{other_policy.pk}/revisions/", {"definition_json": DEFINITION}, format="json"
    ).status_code == 404
    new = client.post(url, {"definition_json": DEFINITION}, format="json")
    assert new.status_code == 201 and new.json()["frozen"] and new.json()["version"] == 2
    assert PolicyRevision.objects.get(pk=old["id"]).definition_hash == old["definition_hash"]
    assert PolicyRevision.objects.get(pk=old["id"]).definition_json == DEFINITION
    assert client.patch(url, {"definition_json": bad}, format="json").status_code == 405
    listing = client.get(f"{ROOT}policies/").json()
    assert listing["count"] == 1 and listing["results"][0]["active_revision"]["id"] == new.json()["id"]
    assert LifecyclePolicy.objects.get(pk=policy["id"]).created_by == owner


def test_catalog_detail_uses_current_owner_capabilities(client_and_user, django_user_model, monkeypatch):
    client, owner = client_and_user
    load_catalog()
    listing = client.get(f"{ROOT}scenarios/").json()
    assert listing["count"] == 16 and len(listing["results"]) == 16
    assert listing["next"] is None and listing["previous"] is None
    by_code = {item["code"]: item for item in listing["results"]}
    t08 = f"{ROOT}scenarios/{by_code['T08']['id']}/"
    t16 = f"{ROOT}scenarios/{by_code['T16']['id']}/"
    assert client.get(t08).json()["active_revision"]["frozen"]
    assert client.patch(t08, {}, format="json").status_code == 405
    assert "EVENT_HOLD" in by_code["T08"]["requires"]
    target = Target.objects.create(
        owner=owner, name="Secondary", kind="SECONDARY", mode="BLACK_BOX",
        base_url="http://127.0.0.1:8002", adapter_key="secondary",
    )
    other = django_user_model.objects.create_user(username="other")
    private_target = Target.objects.create(
        owner=other, name="Private", kind="SECONDARY", mode="BLACK_BOX",
        base_url=target.base_url, adapter_key="secondary",
    )
    assert client.get(t08, {"target_id": str(private_target.pk)}).status_code == 404
    assert client.get(t08, {"target_id": str(uuid4())}).status_code == 404
    assert client.get(t08, {"target_id": "invalid"}).status_code == 400
    assert client.get(t08, {"target_id": str(target.pk)}).status_code == 503

    def health(request):
        assert request.url.path == "/health/"
        return httpx.Response(200, json={"status": "ok"})

    monkeypatch.setenv("SUT_SECONDARY_PORT", "8002")
    monkeypatch.setattr(
        "apps.targets.connection.LocalHTTPClient", lambda: LocalHTTPClient(transport=httpx.MockTransport(health)),
    )
    assert client.post(f"{ROOT}targets/{target.pk}/check/").status_code == 200
    assert target.capability_snapshots.get().is_valid
    ready = client.get(t16, {"target_id": str(target.pk)})
    assert ready.status_code == 200 and ready.json()["active_revision"]["definition_json"]["code"] == "T16"
    skipped = client.get(t08, {"target_id": str(target.pk)})
    assert skipped.status_code == 422
    error = skipped.json()["error"]
    assert error["code"] == "SKIPPED_UNSUPPORTED_CAPABILITY"
    assert "EVENT_HOLD" in error["details"]["missing_capabilities"]
    assert error["details"]["required_mode"] == "INSTRUMENTED"
    assert client.patch(f"{ROOT}targets/{target.pk}/", {"endpoint_paths": {"health": "/new-health/"}}, format="json").status_code == 200
    assert client.get(t16, {"target_id": str(target.pk)}).status_code == 503
    assert Scenario.objects.count() == 16


def test_page_boundary_uses_common_collection_format(client_and_user):
    client, owner = client_and_user
    LifecyclePolicy.objects.bulk_create([LifecyclePolicy(name=f"Policy {i}", created_by=owner) for i in range(21)])
    first = client.get(f"{ROOT}policies/").json()
    second = client.get(f"{ROOT}policies/", {"page": 2}).json()
    assert first["count"] == second["count"] == 21
    assert first["next"] and second["previous"]
    assert len(first["results"]) == 20 and len(second["results"]) == 1
