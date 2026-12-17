from uuid import UUID

import pytest
from config.urls import urlpatterns as platform_urls
from django.apps import apps
from django.test import Client, override_settings
from django.urls import path
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.test import APIClient

LOGIN = "/accounts/login/"
PROBE = "/api/v1/auth-probe/"


@api_view(["POST"])
def protected_post(request):
    if "name" not in request.data:
        raise ValidationError({"name": ["Required."]})
    return Response({"user": request.user.get_username()})


urlpatterns = [*platform_urls, path("api/v1/auth-probe/", protected_post)]


@pytest.fixture
def credentials(django_user_model):
    credentials = {"username": "platform-tester", "password": "local-test-password"}
    django_user_model.objects.create_user(**credentials)
    return credentials


def test_platform_registers_the_planned_apps():
    labels = {app.label for app in apps.get_app_configs()}
    assert {"targets", "policies", "scenarios", "executions", "evaluations", "evidence", "dashboard"} <= labels
    assert not labels.intersection({"accounts", "profiles", "outbox", "testcontrol"})


@pytest.mark.django_db
def test_django_login_logout_and_form_csrf(credentials):
    client = Client(enforce_csrf_checks=True)
    assert client.get("/").url == f"{LOGIN}?next=/"
    form = client.get(LOGIN)
    assert form.status_code == 200
    assert b"csrfmiddlewaretoken" in form.content
    assert client.post(LOGIN, credentials).status_code == 403
    token = client.cookies["csrftoken"].value
    assert client.post(LOGIN, credentials | {"csrfmiddlewaretoken": token}).url == "/targets/"
    assert client.get("/").url == "/targets/"

    assert client.post("/accounts/logout/").status_code == 403
    token = client.cookies["csrftoken"].value
    assert client.post("/accounts/logout/", {"csrfmiddlewaretoken": token}).url == LOGIN
    assert client.get("/").url == f"{LOGIN}?next=/"


@pytest.mark.django_db
@override_settings(ROOT_URLCONF=__name__)
def test_platform_api_defaults_require_session_and_csrf(credentials):
    client = APIClient(enforce_csrf_checks=True)
    anonymous = client.post(PROBE, {"name": "probe"}, format="json")
    assert anonymous.status_code == 403
    assert anonymous.json()["error"]["code"] == "NOT_AUTHENTICATED"
    assert UUID(anonymous.json()["request_id"]).version == 4

    client.get(LOGIN)
    token = client.cookies["csrftoken"].value
    assert client.post(LOGIN, credentials | {"csrfmiddlewaretoken": token}).status_code == 302
    assert client.post(PROBE, {"name": "probe"}, format="json").status_code == 403
    token = client.cookies["csrftoken"].value
    valid = client.post(PROBE, {"name": "probe"}, format="json", HTTP_X_CSRFTOKEN=token)
    assert valid.status_code == 200 and valid.json() == {"user": credentials["username"]}

    invalid = client.post(PROBE, {}, format="json", HTTP_X_CSRFTOKEN=token)
    assert invalid.status_code == 400
    assert invalid.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "name" in invalid.json()["error"]["details"]
