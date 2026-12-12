from uuid import UUID

from django.db import DEFAULT_DB_ALIAS, transaction

from apps.outbox.models import DeliveryState, EventDelivery


@transaction.atomic(using=DEFAULT_DB_ALIAS)
def set_delivery_hold(
    run_id: UUID, delivery_id: UUID, *, hold: bool
) -> tuple[EventDelivery, bool]:
    """Change a run-owned delivery if it is still in the required state."""
    source, target = (
        (DeliveryState.PENDING, DeliveryState.HELD)
        if hold
        else (DeliveryState.HELD, DeliveryState.PENDING)
    )
    delivery = EventDelivery.objects.using(DEFAULT_DB_ALIAS).filter(pk=delivery_id, event__run_id=run_id)
    changed = delivery.filter(state=source).update(state=target)
    return delivery.select_related("event").get(), bool(changed)
