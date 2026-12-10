import pytest
from django.contrib.contenttypes.models import ContentType
from rest_framework.parsers import JSONParser
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory


@pytest.mark.django_db
def test_django_orm_uses_the_test_database():
    content_type = ContentType.objects.create(app_label="smoke", model="record")

    assert ContentType.objects.get(pk=content_type.pk).model == "record"


def test_drf_parses_a_json_request():
    factory = APIRequestFactory()
    request = Request(
        factory.post("/", {"ready": True}, format="json"),
        parsers=[JSONParser()],
    )

    assert request.data == {"ready": True}
