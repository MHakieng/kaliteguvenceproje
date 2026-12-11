from rest_framework.test import APIClient


def test_health_returns_service_identity():
    response = APIClient().get("/health/", HTTP_ACCEPT="application/json")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "sut_secondary"}


def test_health_rejects_post():
    assert APIClient().post("/health/").status_code == 405
