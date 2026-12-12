from uuid import UUID

from django.db import DEFAULT_DB_ALIAS, transaction

from apps.outbox.models import DeliveryState, EventDelivery


@transaction.atomic(using=DEFAULT_DB_ALIAS)
def drop_delivery(run_id: UUID, delivery_id: UUID) -> tuple[EventDelivery, bool]:
    scoped = EventDelivery.objects.using(DEFAULT_DB_ALIAS).filter(pk=delivery_id, event__run_id=run_id)
    changed = scoped.filter(state__in=(DeliveryState.PENDING, DeliveryState.HELD)).update(
        state=DeliveryState.DROPPED
    )
    return scoped.select_related("event").get(), bool(changed)


@transaction.atomic(using=DEFAULT_DB_ALIAS)
def duplicate_delivery(run_id: UUID, delivery_id: UUID) -> EventDelivery:
    deliveries = EventDelivery.objects.using(DEFAULT_DB_ALIAS)
    source = deliveries.select_related("event").get(pk=delivery_id, event__run_id=run_id)
    return deliveries.create(event=source.event, consumer=source.consumer)
