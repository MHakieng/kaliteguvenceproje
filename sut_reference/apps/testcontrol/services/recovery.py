from uuid import UUID

from django.db import DEFAULT_DB_ALIAS, transaction
from django.db.models import Case, F, Value, When

from apps.outbox.models import TEMPORARY_FAILURE_CODE, DeliveryState, EventDelivery


@transaction.atomic(using=DEFAULT_DB_ALIAS)
def set_temporary_failure(
    run_id: UUID, delivery_id: UUID, *, restore: bool
) -> tuple[EventDelivery, bool]:
    scoped = EventDelivery.objects.using(DEFAULT_DB_ALIAS).filter(pk=delivery_id, event__run_id=run_id)
    if restore:
        changed = scoped.filter(temporary_failure_armed=True).update(
            temporary_failure_armed=False,
            state=Case(
                When(state=DeliveryState.FAILED, last_error=TEMPORARY_FAILURE_CODE, then=Value(DeliveryState.PENDING)),
                default=F("state"),
            ),
        )
    else:
        changed = scoped.filter(state=DeliveryState.PENDING, temporary_failure_armed=False).update(
            temporary_failure_armed=True
        )
    return scoped.select_related("event").get(), bool(changed)
