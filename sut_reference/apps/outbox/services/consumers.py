from django.db import router, transaction
from django.db.models.functions import Now

from apps.projections.models import CacheProfile, ProjectionState, SearchProfile

from ..models import Consumer, EventDelivery, EventType

_PROJECTIONS = {Consumer.CACHE: CacheProfile, Consumer.SEARCH: SearchProfile}


def apply_delivery(delivery: EventDelivery) -> bool:
    """Apply a snapshot to its projection. Return False for a stale or repeated version."""
    model = _PROJECTIONS[Consumer(delivery.consumer)]
    event = delivery.event
    deleted = EventType(event.event_type) == EventType.USER_DELETED
    fields = {
        "display_name": "" if deleted else event.payload_json["display_name"],
        "entity_version": event.entity_version,
        "state": ProjectionState.DELETED if deleted else ProjectionState.ACTIVE,
    }
    alias = router.db_for_write(model)
    profiles = model.objects.using(alias)
    with transaction.atomic(using=alias):
        # The version check is part of the first write, so SQLite needs no row lock.
        if profiles.filter(pk=event.entity_id, entity_version__lt=event.entity_version).update(
            **fields, updated_at=Now()
        ):
            return True
        _, created = profiles.get_or_create(pk=event.entity_id, defaults=fields)
        return created
