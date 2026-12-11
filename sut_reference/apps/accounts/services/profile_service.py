from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import DEFAULT_DB_ALIAS, IntegrityError, transaction
from django.db.models import F
from django.db.models.functions import Greatest, Now

from ..models import LifecycleState, ProfileRecord

_PROFILE_FIELDS = frozenset({"display_name", "email_fake"})


def _validate_fields(changes):
    if not changes or changes.keys() - _PROFILE_FIELDS:
        raise ValidationError("Provide only display_name or email_fake to change profile fields.")
    cleaned = {}
    for name, value in changes.items():
        if not isinstance(value, str):
            raise ValidationError({name: "A text value is required."})
        cleaned[name] = ProfileRecord._meta.get_field(name).clean(value.strip(), None)
    return cleaned


def _active_profiles():
    return ProfileRecord.objects.filter(lifecycle_state=LifecycleState.ACTIVE)


def get_active_profile(profile_id: UUID) -> ProfileRecord:
    return _active_profiles().get(pk=profile_id)


def create_profile(*, display_name: str, email_fake: str, profile_id: UUID | None = None) -> ProfileRecord:
    fields = _validate_fields({"display_name": display_name, "email_fake": email_fake})
    profile = ProfileRecord(**fields)
    if profile_id is not None:
        profile.pk = ProfileRecord._meta.pk.clean(profile_id, profile)
    try:
        with transaction.atomic(using=DEFAULT_DB_ALIAS):
            profile.save(force_insert=True, using=DEFAULT_DB_ALIAS)
    except IntegrityError:
        if ProfileRecord.objects.filter(pk=profile.pk).exists():
            raise ValidationError({"id": ValidationError("Profile ID already exists.", code="duplicate")}) from None
        raise
    return profile


@transaction.atomic(using=DEFAULT_DB_ALIAS)
def update_profile(profile_id: UUID, **changes: str) -> ProfileRecord:
    fields = _validate_fields(changes)
    # SQLite serializes the write. Check the state and increment in that same statement.
    updated = _active_profiles().filter(pk=profile_id).update(
        **fields, entity_version=F("entity_version") + 1, updated_at=Greatest(Now(), F("updated_at"))
    )
    profile = ProfileRecord.objects.get(pk=profile_id)
    if not updated:
        raise ValidationError("Deleted profiles cannot be updated.", code="profile_deleted")
    return profile


@transaction.atomic(using=DEFAULT_DB_ALIAS)
def delete_profile(profile_id: UUID) -> ProfileRecord:
    timestamp = Greatest(Now(), F("updated_at"))
    _active_profiles().filter(pk=profile_id).update(
        lifecycle_state=LifecycleState.DELETED,
        entity_version=F("entity_version") + 1,
        updated_at=timestamp,
        deleted_at=timestamp,
    )
    return ProfileRecord.objects.get(pk=profile_id)
