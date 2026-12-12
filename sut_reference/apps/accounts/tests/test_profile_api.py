from uuid import uuid4

import pytest
from apps.accounts.models import ProfileRecord
from apps.outbox.models import EventDelivery, EventType, OutboxEvent
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db
COLLECTION = "/api/v1/profiles/"
PAYLOAD = {"display_name": "Ada", "email_fake": "ada@example.test"}


@pytest.fixture
def client():
    return APIClient(HTTP_X_RUN_ID=str(uuid4()), HTTP_X_CORRELATION_ID="test-correlation")


def test_crud_and_transactional_outbox(client):
    created = client.post(COLLECTION, PAYLOAD, format="json")
    assert created.status_code == 201
    assert created["X-Correlation-ID"] == "test-correlation"
    body = created.json()
    assert body["entity_version"] == 1 and body["lifecycle_state"] == "ACTIVE"
    detail = f'{COLLECTION}{body["id"]}/'
    assert client.get(detail).json() == body

    update = client.patch(detail, {"display_name": "Ada Updated"}, format="json")
    assert update.status_code == 200
    assert update.json()["entity_version"] == 2 and update.json()["display_name"] == "Ada Updated"

    deleted = client.delete(detail)
    assert deleted.status_code == 200
    assert deleted.json() == {
        "id": body["id"], "entity_version": 3, "lifecycle_state": "DELETED", "scope": "primary_and_outbox"
    }
    assert client.delete(detail).json() == deleted.json()
    assert client.get(detail).status_code == 404
    rejected = client.patch(detail, {"display_name": "Reactivated"}, format="json")
    assert rejected.status_code == 409
    assert rejected.json()["error"]["code"] == "profile_deleted"

    events = list(OutboxEvent.objects.order_by("entity_version"))
    assert [(event.event_type, event.entity_version) for event in events] == [
        (EventType.USER_CREATED, 1), (EventType.PROFILE_UPDATED, 2), (EventType.USER_DELETED, 3)
    ]
    assert all(event.correlation_id == "test-correlation" for event in events)
    assert all(str(event.run_id) == client.defaults["HTTP_X_RUN_ID"] for event in events)
    assert EventDelivery.objects.count() == 6


def test_wrong_run_cannot_read_or_mutate_another_runs_profile(client):
    profile = client.post(COLLECTION, PAYLOAD, format="json").json()
    detail = f'{COLLECTION}{profile["id"]}/'
    other = APIClient(HTTP_X_RUN_ID=str(uuid4()))
    for response in (
        other.get(detail),
        other.patch(detail, {"display_name": "Other"}, format="json"),
        other.delete(detail),
    ):
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "profile_not_found"
    assert OutboxEvent.objects.count() == 1
    assert ProfileRecord.objects.get(pk=profile["id"]).entity_version == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"display_name": "Ada", "email_fake": "invalid"},
        {"display_name": "Ada", "email_fake": "someone@real-domain.com"},
        {"display_name": 123, "email_fake": "ada@example.test"},
        {"display_name": "Ada", "email_fake": "ada@example.test", "entity_version": 50},
        {},
    ],
)
def test_invalid_create_is_json_and_leaves_no_outbox(client, payload):
    response = client.post(COLLECTION, payload, format="json")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
    assert not ProfileRecord.objects.exists() and not OutboxEvent.objects.exists()


def test_malformed_request_and_empty_patch_are_rejected(client):
    missing_run = APIClient().post(COLLECTION, PAYLOAD, format="json")
    assert missing_run.status_code == 400 and "X-Run-ID" in missing_run.json()["error"]["details"]
    malformed = client.post(COLLECTION, "{", content_type="application/json")
    assert malformed.status_code == 400 and malformed.json()["error"]["code"] == "parse_error"
    profile = client.post(COLLECTION, PAYLOAD, format="json").json()
    detail = f'{COLLECTION}{profile["id"]}/'
    assert client.patch(detail, {}, format="json").status_code == 400
    assert OutboxEvent.objects.count() == 1


def test_post_idempotency_is_scoped_to_run_and_replays_original_snapshot(client):
    key = {"HTTP_IDEMPOTENCY_KEY": str(uuid4())}
    created = client.post(COLLECTION, PAYLOAD, format="json", **key)
    assert created.status_code == 201
    detail = f'{COLLECTION}{created.json()["id"]}/'
    assert client.patch(detail, {"display_name": "Changed"}, format="json").status_code == 200

    replay = client.post(COLLECTION, PAYLOAD, format="json", **key)
    assert replay.status_code == 200 and replay.json() == created.json()
    conflict = client.post(COLLECTION, PAYLOAD | {"display_name": "Other"}, format="json", **key)
    assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "idempotency_conflict"
    assert ProfileRecord.objects.count() == 1
    assert OutboxEvent.objects.count() == 2
    other_run = client.post(COLLECTION, PAYLOAD, format="json", HTTP_X_RUN_ID=str(uuid4()), **key)
    assert other_run.status_code == 201 and other_run.json()["id"] != created.json()["id"]
