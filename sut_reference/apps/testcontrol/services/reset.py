from uuid import UUID

from django.db import DEFAULT_DB_ALIAS, transaction

from apps.accounts.models import ProfileRecord
from apps.outbox.models import EventType, OutboxEvent
from apps.projections.models import CacheProfile, SearchProfile


@transaction.atomic(using=DEFAULT_DB_ALIAS)
def reset_run(run_id: UUID) -> dict[str, int]:
    events = OutboxEvent.objects.using(DEFAULT_DB_ALIAS)
    owned = events.filter(run_id=run_id, event_type=EventType.USER_CREATED, entity_version=1).values_list(
        "entity_id", flat=True
    )
    # Lock primary writes before cleanup. Keep ownership events until both
    # projections succeed so partial cleanup can be retried safely.
    primary, _ = ProfileRecord.objects.filter(pk__in=owned).delete()
    entity_ids = list(owned)
    cache, _ = CacheProfile.objects.filter(pk__in=entity_ids).delete()
    search, _ = SearchProfile.objects.filter(pk__in=entity_ids).delete()
    _, removed = events.filter(run_id=run_id, entity_id__in=entity_ids).delete()
    return {
        "primary": primary,
        "cache": cache,
        "search": search,
        "events": removed.get("outbox.OutboxEvent", 0),
        "deliveries": removed.get("outbox.EventDelivery", 0),
    }
