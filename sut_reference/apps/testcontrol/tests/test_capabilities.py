from importlib import reload

import pytest
from config import urls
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
        assert response.json() == {"capabilities": ["CREATE", "READ", "UPDATE", "DELETE"]}
        assert _TOKEN.encode() not in response.content
        assert client.post(PATH, **connection).status_code == 405
        assert client.post("/test-control/v1/reset/", **connection).status_code == 404
