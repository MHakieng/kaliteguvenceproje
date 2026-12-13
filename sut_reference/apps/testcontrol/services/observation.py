from uuid import UUID

from django.db import DEFAULT_DB_ALIAS, DatabaseError, transaction

from apps.accounts.models import ProfileRecord
from apps.outbox.models import EventDelivery, OutboxEvent
from apps.projections.models import CacheProfile, SearchProfile


def observe_entity(entity_id: UUID) -> dict:
    components = {}
    for name, model, state_field in (
        ("primary", ProfileRecord, "lifecycle_state"),
        ("cache", CacheProfile, "state"),
        ("search", SearchProfile, "state"),
    ):
        try:
            row = model.objects.filter(pk=entity_id).values_list(state_field, "entity_version").first()
        except DatabaseError:
            components[name] = {"availability": "UNAVAILABLE", "state": "UNKNOWN", "entity_version": None}
            continue
        state, version = row if row is not None else ("ABSENT", None)
        components[name] = {"availability": "AVAILABLE", "state": state, "entity_version": version}
    return components


@transaction.atomic(using=DEFAULT_DB_ALIAS)
def event_trace(run_id: UUID, correlation_id: str | None = None) -> list[dict]:
    events = OutboxEvent.objects.filter(run_id=run_id)
    if correlation_id is not None:
        events = events.filter(correlation_id=correlation_id)

    deliveries = {}
    for row in EventDelivery.objects.filter(event__in=events).order_by("consumer", "delivery_id").values(
        "event_id", "delivery_id", "consumer", "state", "attempt_count", "processed_at", "last_error"
    ):
        deliveries.setdefault(row.pop("event_id"), []).append(row)

    trace = list(events.order_by("entity_id", "entity_version").values(
        "event_id", "entity_id", "entity_version", "event_type", "run_id", "correlation_id", "created_at"
    ))
    for event in trace:
        event["deliveries"] = deliveries.get(event["event_id"], [])
    return trace
