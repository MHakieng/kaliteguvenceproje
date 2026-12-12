from uuid import uuid4

import pytest
from apps.accounts.services.profile_service import (
    create_profile,
    delete_profile,
    update_profile,
)
from apps.outbox.models import Consumer, DeliveryState, EventDelivery
from apps.outbox.services.dispatcher import dispatch_delivery, dispatch_pending
from apps.projections.models import CacheProfile, ProjectionState, SearchProfile
from django.db import OperationalError

_DATABASES = ("default", "cache_db", "search_db")
pytestmark = pytest.mark.django_db(databases=_DATABASES)


def test_selected_delivery_targets_one_consumer_and_can_only_be_dispatched_once():
    profile = create_profile(display_name="Before", email_fake="profile@example.test")
    search = EventDelivery.objects.get(consumer=Consumer.SEARCH)
    cache = EventDelivery.objects.get(consumer=Consumer.CACHE)
    assert dispatch_pending(delivery_ids=[]) == []
    results = dispatch_pending(delivery_ids=[search.pk, search.pk, search.event_id, uuid4()])
    assert [delivery.pk for delivery in results] == [search.pk]
    assert results[0].event_id == cache.event_id
    assert results[0].state == DeliveryState.DELIVERED
    assert results[0].attempt_count == 1 and results[0].processed_at is not None
    assert SearchProfile.objects.get(pk=profile.pk).entity_version == 1
    assert not CacheProfile.objects.exists()

    cache.refresh_from_db()
    assert cache.state == DeliveryState.PENDING and cache.attempt_count == 0
    assert dispatch_delivery(search.pk) is None
    search.refresh_from_db()
    assert search.attempt_count == 1 and search.processed_at == results[0].processed_at


def test_held_search_update_does_not_block_delete_or_cache():
    profile = create_profile(display_name="Before", email_fake="profile@example.test")
    update_profile(profile.pk, display_name="After")
    delete_profile(profile.pk)
    held = EventDelivery.objects.get(event__entity_version=2, consumer=Consumer.SEARCH)
    EventDelivery.objects.filter(pk=held.pk).update(state=DeliveryState.HELD)

    results = dispatch_pending()
    assert [(row.event.entity_version, row.consumer) for row in results if row.consumer == Consumer.SEARCH] == [
        (1, Consumer.SEARCH), (3, Consumer.SEARCH)
    ]
    assert len(results) == 5 and all(row.state == DeliveryState.DELIVERED for row in results)
    held.refresh_from_db()
    assert (held.state, held.attempt_count, held.processed_at) == (DeliveryState.HELD, 0, None)
    search = SearchProfile.objects.get(pk=profile.pk)
    cache = CacheProfile.objects.get(pk=profile.pk)
    assert (search.state, search.entity_version) == (ProjectionState.DELETED, 3)
    assert (cache.state, cache.entity_version) == (ProjectionState.DELETED, 3)

    # Simulate a later release with a fixture write. No release API exists here.
    EventDelivery.objects.filter(pk=held.pk).update(state=DeliveryState.PENDING)
    late = dispatch_delivery(held.pk)
    assert late.state == DeliveryState.DELIVERED and late.attempt_count == 1
    search.refresh_from_db()
    assert (search.state, search.entity_version) == (ProjectionState.DELETED, 3)


def test_consumer_failure_is_recorded_without_blocking_other_deliveries(monkeypatch):
    profile = create_profile(display_name="Before", email_fake="profile@example.test")
    from apps.outbox.services import dispatcher

    original_apply = dispatcher.apply_delivery

    def fail_search(delivery):
        if delivery.consumer == Consumer.SEARCH:
            raise OperationalError("sensitive internal diagnostic")
        return original_apply(delivery)

    monkeypatch.setattr(dispatcher, "apply_delivery", fail_search)
    assert len(dispatch_pending()) == 2
    failed = EventDelivery.objects.get(consumer=Consumer.SEARCH)
    delivered = EventDelivery.objects.get(consumer=Consumer.CACHE)
    assert (failed.state, failed.attempt_count, failed.last_error) == (DeliveryState.FAILED, 1, "OperationalError")
    assert failed.processed_at is not None
    assert (delivered.state, delivered.attempt_count, delivered.last_error) == (DeliveryState.DELIVERED, 1, "")
    assert CacheProfile.objects.filter(pk=profile.pk).exists()
    assert not SearchProfile.objects.exists()
    assert dispatch_delivery(failed.pk) is None


def test_dropped_and_missing_deliveries_are_not_processed():
    create_profile(display_name="Before", email_fake="profile@example.test")
    dropped = EventDelivery.objects.get(consumer=Consumer.SEARCH)
    EventDelivery.objects.filter(pk=dropped.pk).update(state=DeliveryState.DROPPED)
    assert dispatch_delivery(dropped.pk) is None
    assert dispatch_delivery(uuid4()) is None
    assert dispatch_pending(delivery_ids=[dropped.pk]) == []
    dropped.refresh_from_db()
    assert (dropped.state, dropped.attempt_count, dropped.processed_at) == (DeliveryState.DROPPED, 0, None)


@pytest.mark.django_db(databases=_DATABASES, transaction=True)
def test_projection_commit_survives_primary_failure_and_retry_is_idempotent(monkeypatch):
    profile = create_profile(display_name="Before", email_fake="profile@example.test")
    delivery = EventDelivery.objects.get(consumer=Consumer.SEARCH)

    def fail_acknowledgement(*args, **kwargs):
        raise OperationalError("primary acknowledgement failed")

    with monkeypatch.context() as patch:
        patch.setattr(EventDelivery, "save", fail_acknowledgement)
        with pytest.raises(OperationalError, match="acknowledgement"):
            dispatch_delivery(delivery.pk)
    row = SearchProfile.objects.get(pk=profile.pk)
    delivery.refresh_from_db()
    assert (delivery.state, delivery.attempt_count) == (DeliveryState.PENDING, 0)

    retried = dispatch_delivery(delivery.pk)
    assert (retried.state, retried.attempt_count) == (DeliveryState.DELIVERED, 1)
    assert SearchProfile.objects.get(pk=profile.pk).updated_at == row.updated_at
