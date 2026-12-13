from uuid import UUID, uuid4

import pytest
from apps.profiles.models import Member
from django.db import connections
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db
MEMBERS = "/v2/members/"


def test_black_box_member_crud():
    client = APIClient()
    created = client.post(MEMBERS, {"fullName": "Ada Test"}, format="json")
    assert created.status_code == 201
    member_id = created.json()["memberId"]
    assert UUID(member_id).version == 4
    assert created.json() == {"memberId": member_id, "fullName": "Ada Test", "accountStatus": "ACTIVE"}
    detail = f"{MEMBERS}{member_id}/"
    assert client.get(f"{detail}status/").json() == created.json()

    updated = client.patch(detail, {"fullName": "Ada Updated"}, format="json")
    assert updated.status_code == 200
    assert updated.json()["fullName"] == "Ada Updated"
    assert client.get(f"{detail}status/").json() == updated.json()
    assert client.delete(detail).status_code == 204
    assert client.get(f"{detail}status/").status_code == 404
    assert client.delete(detail).status_code == 404
    assert not Member.objects.filter(pk=member_id).exists()


@pytest.mark.parametrize("payload", [{}, {"fullName": " "}, {"fullName": 17}, {"display_name": "Ada"}])
def test_member_validation_uses_secondary_field_names(payload):
    response = APIClient().post(MEMBERS, payload, format="json")
    assert response.status_code == 400
    assert not Member.objects.exists()


def test_missing_member_and_read_only_fields():
    member = Member.objects.create(full_name="Ada")
    client = APIClient()
    detail = f"{MEMBERS}{member.pk}/"
    invalid = client.patch(detail, {"fullName": "Changed", "accountStatus": "DELETED"}, format="json")
    assert invalid.status_code == 400 and "accountStatus" in invalid.json()
    assert client.patch(f"{MEMBERS}{uuid4()}/", {"fullName": "Missing"}, format="json").status_code == 404
    member.refresh_from_db()
    assert member.full_name == "Ada"


def test_secondary_database_has_member_table():
    assert list(connections) == ["default"]
    assert Member._meta.db_table in connections["default"].introspection.table_names()
    assert "accounts_profilerecord" not in connections["default"].introspection.table_names()
