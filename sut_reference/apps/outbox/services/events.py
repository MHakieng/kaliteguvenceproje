from typing import TYPE_CHECKING
from uuid import UUID

from django.db import DEFAULT_DB_ALIAS

from ..models import Consumer, EventDelivery, EventType, OutboxEvent

if TYPE_CHECKING:
    from apps.accounts.models import ProfileRecord


def record_profile_event(
    profile: "ProfileRecord",
    event_type: EventType,
    *,
    run_id: UUID | None,
    correlation_id: str,
) -> OutboxEvent:
    """Store the snapshot and both delivery rows inside the caller's primary transaction."""
    event = OutboxEvent.objects.using(DEFAULT_DB_ALIAS).create(
        entity_id=profile.pk,
        entity_version=profile.entity_version,
        event_type=event_type,
        run_id=run_id,
        correlation_id=correlation_id,
        payload_json={
            "entity_id": str(profile.pk),
            "entity_version": profile.entity_version,
            "display_name": profile.display_name,
            "email_fake": profile.email_fake,
            "lifecycle_state": profile.lifecycle_state,
            "created_at": profile.created_at.isoformat(),
            "updated_at": profile.updated_at.isoformat(),
            "deleted_at": profile.deleted_at.isoformat() if profile.deleted_at else None,
        },
    )
    for consumer in Consumer:
        EventDelivery.objects.using(DEFAULT_DB_ALIAS).create(event=event, consumer=consumer)
    return event
