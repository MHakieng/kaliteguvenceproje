from django.conf import settings
from django.db import router, transaction
from django.db.models import Q
from django.db.models.functions import Now

from apps.projections.models import CacheProfile, ProjectionState, SearchProfile

from ..models import Consumer, EventDelivery, EventType
from .variants import ConsumerVariant, stale_update_target

_PROJECTIONS = {Consumer.CACHE: CacheProfile, Consumer.SEARCH: SearchProfile}


def apply_delivery(delivery: EventDelivery, *, variant: ConsumerVariant | None = None) -> bool:
    """Apply a snapshot to its projection. Return False for a stale or repeated version."""
    model = _PROJECTIONS[Consumer(delivery.consumer)]
    event = delivery.event
    event_type = EventType(event.event_type)
    if variant is not None and (not settings.LOCAL_TEST_MODE or event.run_id is None):
        raise ValueError("Consumer variants require a local test run.")
    deleted = event_type == EventType.USER_DELETED
    fields = {
        "display_name": "" if deleted else event.payload_json["display_name"],
        "entity_version": event.entity_version,
        "state": ProjectionState.DELETED if deleted else ProjectionState.ACTIVE,
    }
    alias = router.db_for_write(model)
    profiles = model.objects.using(alias)
    eligible = Q(entity_version__lt=event.entity_version)
    unsafe_state = stale_update_target(variant, event_type)
    if unsafe_state is not None:
        eligible |= Q(state=unsafe_state, entity_version__gt=event.entity_version)
    with transaction.atomic(using=alias):
        # The version check is part of the first write, so SQLite needs no row lock.
        if profiles.filter(eligible, pk=event.entity_id).update(
            **fields, updated_at=Now()
        ):
            return True
        _, created = profiles.get_or_create(pk=event.entity_id, defaults=fields)
        return created
