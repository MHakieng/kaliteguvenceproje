from collections.abc import Collection
from uuid import UUID

from django.conf import settings
from django.db import DEFAULT_DB_ALIAS, DatabaseError, transaction
from django.db.models import F
from django.utils import timezone

from ..models import TEMPORARY_FAILURE_CODE, DeliveryState, EventDelivery
from .consumers import apply_delivery
from .variants import ConsumerVariant


@transaction.atomic(using=DEFAULT_DB_ALIAS)
def dispatch_delivery(
    delivery_id: UUID, *, run_id: UUID | None = None, variant: ConsumerVariant | None = None
) -> EventDelivery | None:
    """Process one pending delivery. Return None if it is missing or ineligible."""
    deliveries = EventDelivery.objects.using(DEFAULT_DB_ALIAS)
    if variant is not None and (run_id is None or not settings.LOCAL_TEST_MODE):
        raise ValueError("Consumer variants require a local test run.")
    if run_id is not None:
        deliveries = deliveries.filter(event__run_id=run_id)
    # Claim with the first write under SQLite's primary write lock. Consumer
    # commits are separate: if the primary write rolls back, replay is safe.
    claimed = deliveries.filter(pk=delivery_id, state=DeliveryState.PENDING).update(
        attempt_count=F("attempt_count") + 1
    )
    if not claimed:
        return None

    delivery = deliveries.select_related("event").get(pk=delivery_id)
    if settings.LOCAL_TEST_MODE and delivery.event.run_id is not None and delivery.temporary_failure_armed:
        delivery.state = DeliveryState.FAILED
        delivery.last_error = TEMPORARY_FAILURE_CODE
    else:
        _apply_projection(delivery, variant)
    delivery.processed_at = timezone.now()
    delivery.save(using=DEFAULT_DB_ALIAS, update_fields=("state", "last_error", "processed_at"))
    return delivery


def _apply_projection(delivery: EventDelivery, variant: ConsumerVariant | None) -> None:
    try:
        if variant is None:
            apply_delivery(delivery)
        else:
            apply_delivery(delivery, variant=variant)
    except (DatabaseError, KeyError, TypeError, ValueError) as error:
        delivery.state = DeliveryState.FAILED
        delivery.last_error = type(error).__name__
    else:
        # A stale or duplicate event is an acknowledged no-op.
        delivery.state = DeliveryState.DELIVERED
        delivery.last_error = ""


def dispatch_pending(*, delivery_ids: Collection[UUID] | None = None) -> list[EventDelivery]:
    """Process pending deliveries in event order, optionally restricted to specific IDs."""
    pending = EventDelivery.objects.using(DEFAULT_DB_ALIAS).filter(state=DeliveryState.PENDING)
    if delivery_ids is not None:
        pending = pending.filter(pk__in=delivery_ids)
    selected = list(pending.order_by("event__created_at", "delivery_id").values_list("pk", flat=True))
    results = []
    for delivery_id in selected:
        if (result := dispatch_delivery(delivery_id)) is not None:
            results.append(result)
    return results
