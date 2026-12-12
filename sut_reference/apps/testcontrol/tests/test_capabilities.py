from importlib import reload
from uuid import uuid4

import pytest
from apps.accounts.models import ProfileRecord
from apps.accounts.services.profile_service import create_profile, delete_profile
from apps.outbox.models import Consumer, DeliveryState, EventDelivery, OutboxEvent
from apps.outbox.services.dispatcher import dispatch_pending
from apps.projections.models import CacheProfile, SearchProfile
from config import urls
from django.db import OperationalError
from django.db.models import QuerySet
from django.test import override_settings
from django.urls import Resolver404, clear_url_caches, resolve
from rest_framework.test import APIClient

PATH = "/test-control/v1/capabilities/"
_LOCAL = {"HTTP_HOST": "127.0.0.1:8001", "SERVER_PORT": "8001", "REMOTE_ADDR": "127.0.0.1"}
_TOKEN = "test-suite-token"


@pytest.fixture
def configure_control():
    def configure(**overrides):
        return override_settings(**({
            "LOCAL_TEST_MODE": True,
            "SUT_REFERENCE_TEST_TOKEN": _TOKEN,
        } | overrides))

    yield configure
    reload(urls)
    clear_url_caches()


def refresh_urls():
    reload(urls)
    clear_url_caches()


def test_mode_off_has_no_route_even_with_token(configure_control):
    with configure_control(LOCAL_TEST_MODE=False):
        refresh_urls()
        with pytest.raises(Resolver404):
            resolve(PATH)
        client = APIClient(HTTP_X_TEST_TOKEN=_TOKEN)
        assert client.get(PATH, **_LOCAL).status_code == 404
        assert client.post(PATH, **_LOCAL).status_code == 404
        assert client.get("/health/", **_LOCAL).status_code == 200


@pytest.mark.parametrize("token", [None, "wrong", ""])
def test_mode_on_rejects_missing_or_invalid_token(configure_control, token):
    with configure_control():
        refresh_urls()
        headers = {} if token is None else {"HTTP_X_TEST_TOKEN": token}
        client = APIClient(**headers)
        assert client.get(PATH, **_LOCAL).status_code == 403
        assert client.post(PATH, **_LOCAL).status_code == 403


def test_blank_server_token_fails_closed(configure_control):
    with configure_control(SUT_REFERENCE_TEST_TOKEN=""):
        refresh_urls()
        assert APIClient().get(PATH, **_LOCAL).status_code == 403


@pytest.mark.parametrize(
    "overrides",
    [
        {"REMOTE_ADDR": "192.0.2.9", "HTTP_X_FORWARDED_FOR": "127.0.0.1"},
        {"HTTP_HOST": "external.test:8001"},
        {"HTTP_HOST": "127.0.0.1:8000", "HTTP_X_FORWARDED_PORT": "8001"},
        {"SERVER_PORT": "8000"},
    ],
)
def test_nonlocal_peer_host_or_port_is_rejected(configure_control, overrides):
    with configure_control(ALLOWED_HOSTS=["*"]):
        refresh_urls()
        client = APIClient(HTTP_X_TEST_TOKEN=_TOKEN)
        assert client.get(PATH, **(_LOCAL | overrides)).status_code == 403


@pytest.mark.parametrize("port", ["8001", "8201"])
def test_authorized_capabilities_discloses_only_supported_operations(configure_control, port):
    with configure_control(SUT_REFERENCE_PORT=port):
        refresh_urls()
        client = APIClient(HTTP_X_TEST_TOKEN=_TOKEN)
        connection = _LOCAL | {"HTTP_HOST": f"localhost:{port}", "SERVER_PORT": port}
        response = client.get(PATH, **connection)
        assert response.status_code == 200
        assert response.json() == {"capabilities": ["CREATE", "READ", "UPDATE", "DELETE", "RESET", "COMPONENT_OBSERVATION", "EVENT_TRACE", "EVENT_HOLD", "EVENT_RELEASE"]}
        assert _TOKEN.encode() not in response.content
        assert client.post(PATH, **connection).status_code == 405
        assert client.post("/test-control/v1/reset/", **connection).status_code == 400


_CONTROL = "/test-control/v1/"
_DATABASES = ("default", "cache_db", "search_db")


def test_new_routes_require_local_mode_and_token(configure_control):
    for mode, expected in ((False, 404), (True, 403)):
        with configure_control(LOCAL_TEST_MODE=mode):
            refresh_urls()
            client = APIClient()
            assert client.post(f"{_CONTROL}reset/", {}, format="json", **_LOCAL).status_code == expected
            assert client.get(f"{_CONTROL}state/{uuid4()}/", **_LOCAL).status_code == expected
            assert client.get(f"{_CONTROL}events/", **_LOCAL).status_code == expected


@pytest.mark.django_db(databases=_DATABASES)
def test_reset_cleans_only_the_selected_run_and_is_repeatable(configure_control):
    first_run, second_run = uuid4(), uuid4()
    first = create_profile(display_name="First", email_fake="first@example.test", run_id=first_run)
    second = create_profile(display_name="Second", email_fake="second@example.test", run_id=second_run)
    unowned = create_profile(display_name="Unowned", email_fake="unowned@example.test")
    delete_profile(first.pk, run_id=first_run)
    dispatch_pending()

    with configure_control():
        refresh_urls()
        client = APIClient(HTTP_X_TEST_TOKEN=_TOKEN)
        assert client.post(f"{_CONTROL}reset/", {}, format="json", **_LOCAL).status_code == 400
        response = client.post(f"{_CONTROL}reset/", {"run_id": str(first_run)}, format="json", **_LOCAL)
        assert response.status_code == 200
        assert response.json()["removed"] == {"primary": 1, "cache": 1, "search": 1, "events": 2, "deliveries": 4}
        repeat = client.post(f"{_CONTROL}reset/", {"run_id": str(first_run)}, format="json", **_LOCAL)
        assert repeat.status_code == 200 and sum(repeat.json()["removed"].values()) == 0

    for model in (ProfileRecord, CacheProfile, SearchProfile):
        assert set(model.objects.values_list("pk", flat=True)) == {second.pk, unowned.pk}
    assert set(OutboxEvent.objects.values_list("entity_id", flat=True)) == {second.pk, unowned.pk}
    assert EventDelivery.objects.count() == 4


@pytest.mark.django_db(databases=_DATABASES)
def test_state_reports_versions_absence_and_unavailability(configure_control, monkeypatch):
    profile = create_profile(display_name="First", email_fake="first@example.test")
    dispatch_pending()
    delete_profile(profile.pk)
    dispatch_pending(delivery_ids=list(EventDelivery.objects.filter(
        consumer=Consumer.SEARCH, event__entity_version=2
    ).values_list("pk", flat=True)))

    with configure_control():
        refresh_urls()
        client = APIClient(HTTP_X_TEST_TOKEN=_TOKEN)
        path = f"{_CONTROL}state/{profile.pk}/"
        response = client.get(path, **_LOCAL)
        assert response.status_code == 200
        assert response.json()["components"] == {
            "primary": {"availability": "AVAILABLE", "state": "DELETED", "entity_version": 2},
            "cache": {"availability": "AVAILABLE", "state": "ACTIVE", "entity_version": 1},
            "search": {"availability": "AVAILABLE", "state": "DELETED", "entity_version": 2},
        }
        absent = client.get(f"{_CONTROL}state/{uuid4()}/", **_LOCAL).json()
        assert all(value == {"availability": "AVAILABLE", "state": "ABSENT", "entity_version": None}
                   for value in absent["components"].values())

        original = QuerySet.first

        def fail_search(queryset):
            if queryset.model is SearchProfile:
                raise OperationalError("unavailable")
            return original(queryset)

        monkeypatch.setattr(QuerySet, "first", fail_search)
        unavailable = client.get(path, **_LOCAL).json()["components"]
        assert unavailable["search"] == {"availability": "UNAVAILABLE", "state": "UNKNOWN", "entity_version": None}
        assert unavailable["primary"]["entity_version"] == 2


@pytest.mark.django_db(databases=_DATABASES)
def test_event_trace_is_scoped_and_filters_correlation(configure_control):
    owned, other = uuid4(), uuid4()
    profile = create_profile(display_name="First", email_fake="first@example.test", run_id=owned, correlation_id="same")
    delete_profile(profile.pk, run_id=owned, correlation_id="delete")
    create_profile(display_name="Second", email_fake="second@example.test", run_id=other, correlation_id="same")
    dispatch_pending()

    with configure_control():
        refresh_urls()
        client = APIClient(HTTP_X_TEST_TOKEN=_TOKEN)
        path = f"{_CONTROL}events/"
        assert client.get(path, **_LOCAL).status_code == 400
        trace = client.get(path, {"run_id": str(owned)}, **_LOCAL).json()["events"]
        filtered = client.get(path, {"run_id": str(owned), "correlation_id": "same"}, **_LOCAL).json()["events"]

    assert [row["entity_version"] for row in trace] == [1, 2]
    assert filtered == trace[:1]
    assert filtered[0]["entity_id"] == str(profile.pk)
    assert {row["consumer"] for row in filtered[0]["deliveries"]} == {"cache", "search"}
    assert all(row["state"] == "DELIVERED" and row["attempt_count"] == 1 and row["processed_at"]
               and row["delivery_id"] != filtered[0]["event_id"] for row in filtered[0]["deliveries"])


@pytest.mark.django_db(databases=_DATABASES, transaction=True)
def test_partial_reset_keeps_ownership_for_retry(configure_control, monkeypatch):
    run_id = uuid4()
    profile = create_profile(display_name="First", email_fake="first@example.test", run_id=run_id)
    dispatch_pending()
    original = QuerySet.delete

    def fail_search(queryset):
        if queryset.model is SearchProfile:
            raise OperationalError("search unavailable")
        return original(queryset)

    with configure_control():
        refresh_urls()
        client = APIClient(HTTP_X_TEST_TOKEN=_TOKEN)
        with monkeypatch.context() as patch:
            patch.setattr(QuerySet, "delete", fail_search)
            failed = client.post(f"{_CONTROL}reset/", {"run_id": str(run_id)}, format="json", **_LOCAL)
        assert failed.status_code == 503 and failed.json()["code"] == "reset_incomplete"
        assert ProfileRecord.objects.filter(pk=profile.pk).exists()
        assert OutboxEvent.objects.filter(run_id=run_id).exists()
        assert not CacheProfile.objects.filter(pk=profile.pk).exists()
        retry = client.post(f"{_CONTROL}reset/", {"run_id": str(run_id)}, format="json", **_LOCAL)
        assert retry.status_code == 200 and retry.json()["removed"]["search"] == 1
        assert not OutboxEvent.objects.filter(run_id=run_id).exists()





@pytest.mark.django_db(databases=_DATABASES)
def test_hold_delete_release_keeps_the_search_tombstone(configure_control):
    run_id = str(uuid4())
    body = {"run_id": run_id}
    profile_headers = _LOCAL | {"HTTP_X_RUN_ID": run_id}
    with configure_control():
        refresh_urls()
        client = APIClient(HTTP_X_TEST_TOKEN=_TOKEN)
        root = "/api/v1/profiles/"
        created = client.post(
            root, {"display_name": "Before", "email_fake": "before@example.test"}, format="json", **profile_headers
        )
        assert created.status_code == 201
        entity_id = created.json()["id"]
        detail = f"{root}{entity_id}/"
        assert len(dispatch_pending()) == 2
        assert SearchProfile.objects.get(pk=entity_id).entity_version == 1

        updated = client.patch(detail, {"display_name": "After"}, format="json", **profile_headers)
        assert updated.status_code == 200 and updated.json()["entity_version"] == 2
        delivery = EventDelivery.objects.get(event__entity_id=entity_id, event__entity_version=2, consumer=Consumer.SEARCH)
        actions = f"{_CONTROL}deliveries/{delivery.pk}/"
        held = client.post(f"{actions}hold/", body, format="json", **_LOCAL)
        assert held.status_code == 200
        assert held.json() == {
            "action": "HOLD", "run_id": run_id, "event_id": str(delivery.event_id),
            "delivery_id": str(delivery.pk), "correlation_id": updated["X-Correlation-ID"],
            "consumer": "search", "state": "HELD",
        }

        deleted = client.delete(detail, **profile_headers)
        assert deleted.status_code == 200 and deleted.json()["entity_version"] == 3
        passed = dispatch_pending()
        assert len(passed) == 3
        assert [(item.event.entity_version, item.consumer) for item in passed if item.consumer == Consumer.SEARCH] == [
            (3, Consumer.SEARCH)
        ]
        state_path = f"{_CONTROL}state/{entity_id}/"
        search = client.get(state_path, **_LOCAL).json()["components"]["search"]
        assert search == {"availability": "AVAILABLE", "state": "DELETED", "entity_version": 3}
        before = SearchProfile.objects.get(pk=entity_id)
        delivery.refresh_from_db()
        assert (delivery.state, delivery.attempt_count) == (DeliveryState.HELD, 0)

        released = client.post(f"{actions}release/", body, format="json", **_LOCAL)
        assert released.status_code == 200
        assert released.json() == held.json() | {"action": "RELEASE", "state": "PENDING"}
        assert [item.pk for item in dispatch_pending(delivery_ids=[delivery.pk])] == [delivery.pk]
        assert client.get(state_path, **_LOCAL).json()["components"]["search"] == search

        events = client.get(f"{_CONTROL}events/", body, **_LOCAL).json()["events"]
        trace = next(event for event in events if event["event_id"] == str(delivery.event_id))
        traced = next(item for item in trace["deliveries"] if item["delivery_id"] == str(delivery.pk))
        assert trace["run_id"] == run_id and traced["state"] == "DELIVERED" and traced["attempt_count"] == 1
        assert trace["entity_version"] == 2
        assert SearchProfile.objects.get(pk=entity_id).updated_at == before.updated_at


@pytest.mark.django_db(databases=_DATABASES)
def test_hold_release_reject_wrong_scope_permissions_and_invalid_states(configure_control):
    run_id = uuid4()
    profile = create_profile(display_name="Test", email_fake="fixture@example.test", run_id=run_id)
    delivery = EventDelivery.objects.get(event__entity_id=profile.pk, consumer=Consumer.SEARCH)
    actions = f"{_CONTROL}deliveries/{delivery.pk}/"
    body = {"run_id": str(run_id)}
    with configure_control(LOCAL_TEST_MODE=False):
        refresh_urls()
        assert APIClient(HTTP_X_TEST_TOKEN=_TOKEN).post(f"{actions}hold/", body, format="json", **_LOCAL).status_code == 404
    with configure_control():
        refresh_urls()
        client = APIClient(HTTP_X_TEST_TOKEN=_TOKEN)

        def action(name, scope):
            return client.post(f"{actions}{name}/", scope, format="json", **_LOCAL)

        for name in ("hold", "release"):
            assert APIClient().post(f"{actions}{name}/", body, format="json", **_LOCAL).status_code == 403
            assert action(name, {"run_id": str(uuid4())}).status_code == 404
        assert action("hold", {}).status_code == 400
        assert action("release", body).status_code == 409
        assert action("hold", body).status_code == 200
        assert action("hold", body).status_code == 409
        assert action("release", body).status_code == 200
        assert dispatch_pending(delivery_ids=[delivery.pk])[0].state == DeliveryState.DELIVERED
        assert action("hold", body).status_code == 409
