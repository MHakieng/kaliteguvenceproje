from hashlib import sha256

import pytest
from apps.policies.models import LifecyclePolicy, PolicyRevision
from apps.policies.services.snapshot import create_revision
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

pytestmark = pytest.mark.django_db


@pytest.fixture
def policy(django_user_model):
    user = django_user_model.objects.create_user(username="policy-author")
    return LifecyclePolicy.objects.create(name="Profile lifecycle", created_by=user)


def test_create_revision_preserves_previous_snapshot_and_advances_active_pointer(policy):
    definition = {
        "schema_version": "1.0",
        "domain": "USER_PROFILE",
        "rules": [{"deadline_ms": 3000, "code": "DELETE_PROPAGATION", "enabled": True}],
        "components": ["primary", "cache"],
    }
    first = create_revision(policy.pk, definition)
    policy.refresh_from_db()
    assert policy.active_revision_id == first.pk
    first_hash = sha256(
        b'{"components":["primary","cache"],"domain":"USER_PROFILE","rules":'
        b'[{"code":"DELETE_PROPAGATION","deadline_ms":3000,"enabled":true}],"schema_version":"1.0"}'
    ).hexdigest()
    assert first.definition_hash == first_hash
    assert first.frozen and first.created_at is not None

    # Keep the original revision ID as a historical run would.
    historical_revision_id = first.pk
    definition["rules"][0]["deadline_ms"] = 5000
    second = create_revision(policy.pk, definition)
    assert (first.version, second.version) == (1, 2)
    assert second.definition_hash != first_hash
    assert second.definition_json == definition
    previous = PolicyRevision.objects.get(pk=historical_revision_id)
    assert previous.definition_hash == first_hash
    assert previous.definition_json["rules"][0]["deadline_ms"] == 3000
    policy.refresh_from_db()
    assert policy.active_revision_id == second.pk


def test_hash_is_independent_of_json_object_key_order(policy):
    base = {"domain": "USER_PROFILE", "components": ["primary"], "schema_version": "1.0"}
    first = create_revision(policy.pk, base | {"rules": [{"enabled": True, "code": "NO_STALE_OVERWRITE"}]})
    second = create_revision(policy.pk, {"rules": [{"code": "NO_STALE_OVERWRITE", "enabled": True}]} | base)
    assert second.definition_hash == first.definition_hash
    assert second.version == 2


def test_existing_revision_cannot_be_edited_by_model_or_queryset(policy):
    definition = {
        "schema_version": "1.0", "domain": "USER_PROFILE", "components": ["primary"],
        "rules": [{"code": "NO_STALE_OVERWRITE", "enabled": True}],
    }
    revision = create_revision(policy.pk, definition)
    revision.definition_json = {"rules": [{"enabled": True}]}
    with pytest.raises(IntegrityError, match="Policy revisions are immutable"), transaction.atomic():
        revision.save(update_fields=["definition_json"])
    with pytest.raises(IntegrityError, match="Policy revisions are immutable"), transaction.atomic():
        PolicyRevision.objects.filter(pk=revision.pk).update(frozen=False)
    revision.refresh_from_db()
    assert revision.definition_json == definition and revision.frozen


def test_invalid_definition_leaves_active_revision_unmodified(policy):
    definition = {
        "schema_version": "1.0", "domain": "USER_PROFILE", "components": ["primary"],
        "rules": [{"code": "NO_STALE_OVERWRITE", "enabled": True}],
    }
    revision = create_revision(policy.pk, definition)
    with pytest.raises(ValidationError, match="non-negative integer"):
        create_revision(policy.pk, definition | {
            "rules": [{"code": "DELETE_PROPAGATION", "enabled": True, "deadline_ms": float("nan")}],
        })
    policy.refresh_from_db()
    assert policy.active_revision_id == revision.pk
    assert policy.revisions.count() == 1
