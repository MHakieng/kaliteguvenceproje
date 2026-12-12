from importlib import reload
from uuid import uuid4

import pytest
from apps.accounts.models import ProfileRecord
from apps.accounts.services.profile_service import create_profile, delete_profile
from apps.outbox.models import Consumer, EventDelivery, OutboxEvent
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
        assert response.json() == {"capabilities": ["CREATE", "READ", "UPDATE", "DELETE", "RESET", "COMPONENT_OBSERVATION", "EVENT_TRACE"]}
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
