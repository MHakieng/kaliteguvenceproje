from django.template.loader import render_to_string
from rest_framework.test import APIClient


def test_health_returns_service_identity():
    response = APIClient().get("/health/", HTTP_ACCEPT="application/json")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "platform"}


def test_health_rejects_post():
    assert APIClient().post("/health/").status_code == 405


def test_platform_base_template_renders():
    assert "<title>DataJourney</title>" in render_to_string("base.html")
