from uuid import uuid4

import pytest
from apps.accounts.models import LifecycleState, ProfileRecord
from apps.accounts.services.profile_service import (
    create_profile,
    delete_profile,
    get_active_profile,
    update_profile,
)
from apps.projections.models import CacheProfile, SearchProfile
from django.core.exceptions import ValidationError
from django.db import connections, transaction

pytestmark = pytest.mark.django_db


@pytest.fixture
def profile():
    return create_profile(display_name="Ada", email_fake="ada@example.test")


@pytest.mark.django_db(databases=["default", "cache_db", "search_db"])
def test_table_and_mutations_remain_on_primary(profile):
    table = ProfileRecord._meta.db_table
    for alias in ("default", "cache_db", "search_db"):
        assert (table in connections[alias].introspection.table_names()) == (alias == "default")
    assert profile._state.db == "default"
    update_profile(profile.id, display_name="Ada Updated")
    delete_profile(profile.id)
    assert not CacheProfile.objects.filter(pk=profile.id).exists()
    assert not SearchProfile.objects.filter(pk=profile.id).exists()


def test_create_update_delete_lifecycle(profile):
    assert get_active_profile(profile.id).id == profile.id
    assert (profile.lifecycle_state, profile.entity_version, profile.deleted_at) == (LifecycleState.ACTIVE, 1, None)
    assert profile.created_at and profile.updated_at

    updated = update_profile(profile.id, display_name=" Ada Updated ", email_fake="updated@example.test")
    assert (updated.display_name, updated.email_fake) == ("Ada Updated", "updated@example.test")
    assert (updated.lifecycle_state, updated.entity_version, updated.deleted_at) == (LifecycleState.ACTIVE, 2, None)
    assert updated.updated_at >= profile.updated_at

    deleted = delete_profile(profile.id)
    assert (deleted.lifecycle_state, deleted.entity_version) == (LifecycleState.DELETED, 3)
    assert deleted.deleted_at == deleted.updated_at
    assert deleted.created_at == profile.created_at
    tombstone = ProfileRecord.objects.get(pk=profile.id)
    assert tombstone.lifecycle_state == LifecycleState.DELETED and tombstone.entity_version == 3
    with pytest.raises(ProfileRecord.DoesNotExist):
        get_active_profile(profile.id)


def test_uuid_uniqueness_and_collision_do_not_overwrite(profile):
    second = create_profile(display_name="Another", email_fake="another@example.test")
    assert second.id != profile.id
    with pytest.raises(ValidationError) as error:
        create_profile(profile_id=profile.id, display_name="Overwrite", email_fake="other@example.test")
    assert error.value.error_dict["id"][0].code == "duplicate"
    assert ProfileRecord.objects.get(pk=profile.id).display_name == "Ada"
    assert ProfileRecord.objects.count() == 2


@pytest.mark.parametrize(
    "changes",
    [
        {"display_name": "Would change", "email_fake": "invalid"},
        {"display_name": "   "},
        {"display_name": None},
        {"entity_version": "100"},
        {"lifecycle_state": "DELETED"},
        {"id": "different"},
        {},
    ],
)
def test_failed_update_preserves_fields_and_version(profile, changes):
    with pytest.raises(ValidationError):
        update_profile(profile.id, **changes)
    unchanged = get_active_profile(profile.id)
    assert (unchanged.display_name, unchanged.email_fake, unchanged.entity_version) == ("Ada", "ada@example.test", 1)
    assert unchanged.updated_at == profile.updated_at


def test_invalid_create_does_not_insert():
    with pytest.raises(ValidationError):
        create_profile(display_name="Ada", email_fake="invalid")
    assert not ProfileRecord.objects.exists()


def test_deleted_profile_rejects_update_and_repeated_delete_is_a_noop(profile):
    first = delete_profile(profile.id)
    with pytest.raises(ValidationError) as error:
        update_profile(profile.id, display_name="Reactivated")
    assert error.value.code == "profile_deleted"
    repeat = delete_profile(profile.id)
    assert (repeat.lifecycle_state, repeat.entity_version) == (LifecycleState.DELETED, 2)
    assert (repeat.deleted_at, repeat.updated_at) == (first.deleted_at, first.updated_at)
    assert repeat.display_name == profile.display_name


@pytest.mark.parametrize("operation", [get_active_profile, delete_profile, update_profile])
def test_missing_profile(operation):
    fields = {"display_name": "Missing"} if operation is update_profile else {}
    with pytest.raises(ProfileRecord.DoesNotExist):
        operation(uuid4(), **fields)
    assert not ProfileRecord.objects.exists()


def test_primary_mutation_rolls_back_in_caller_transaction(profile):
    with pytest.raises(RuntimeError, match="rollback"), transaction.atomic(using="default"):
        update_profile(profile.id, display_name="Transient")
        raise RuntimeError("rollback")
    restored = get_active_profile(profile.id)
    assert (restored.display_name, restored.entity_version) == ("Ada", 1)
