from uuid import uuid4

import pytest
from apps.accounts.services.profile_service import (
    create_profile,
    delete_profile,
    update_profile,
)
from apps.outbox.models import Consumer, DeliveryState, EventDelivery
from apps.outbox.services.consumers import apply_delivery
from apps.outbox.services.variants import ConsumerVariant
from apps.projections.models import CacheProfile, ProjectionState, SearchProfile

pytestmark = pytest.mark.django_db(databases=["default", "cache_db", "search_db"])


@pytest.fixture
def lifecycle():
    profile = create_profile(display_name="Before", email_fake="profile@example.test")
    update_profile(profile.pk, display_name="After")
    delete_profile(profile.pk)
    return profile.pk


def deliveries(entity_id, consumer):
    return list(
        EventDelivery.objects.filter(event__entity_id=entity_id, consumer=consumer)
        .select_related("event")
        .order_by("event__entity_version")
    )


@pytest.mark.parametrize(
    ("consumer", "model", "other", "alias"),
    [
        (Consumer.CACHE, CacheProfile, SearchProfile, "cache_db"),
        (Consumer.SEARCH, SearchProfile, CacheProfile, "search_db"),
    ],
)
def test_projection_lifecycle_and_delivery_replay(lifecycle, consumer, model, other, alias):
    entity_id = lifecycle
    created, updated, deleted = deliveries(entity_id, consumer)

    for delivery, name, version, state in (
        (created, "Before", 1, ProjectionState.ACTIVE),
        (updated, "After", 2, ProjectionState.ACTIVE),
        (deleted, "", 3, ProjectionState.DELETED),
    ):
        assert apply_delivery(delivery)
        row = model.objects.get(pk=entity_id)
        assert row._state.db == alias
        assert (row.display_name, row.entity_version, row.state) == (name, version, state)
        timestamp = row.updated_at
        assert not apply_delivery(delivery)
        row.refresh_from_db()
        assert row.updated_at == timestamp

    assert not other.objects.filter(pk=entity_id).exists()
    assert not apply_delivery(updated)
    assert model.objects.get(pk=entity_id).state == ProjectionState.DELETED
    deleted.refresh_from_db()
    assert deleted.state == DeliveryState.PENDING and deleted.attempt_count == 0


@pytest.mark.parametrize(
    ("consumer", "model"), [(Consumer.CACHE, CacheProfile), (Consumer.SEARCH, SearchProfile)]
)
def test_delete_before_create_retains_tombstone(lifecycle, consumer, model):
    created, updated, deleted = deliveries(lifecycle, consumer)
    assert apply_delivery(deleted)
    assert not apply_delivery(created)
    assert not apply_delivery(updated)
    row = model.objects.get(pk=lifecycle)
    assert (row.display_name, row.entity_version, row.state) == ("", 3, ProjectionState.DELETED)


def test_same_event_in_another_delivery_and_stale_create_are_noops(lifecycle):
    created, updated, _ = deliveries(lifecycle, Consumer.SEARCH)
    assert apply_delivery(updated)
    assert not apply_delivery(created)

    duplicate = EventDelivery.objects.create(event=updated.event, consumer=Consumer.SEARCH)
    assert duplicate.pk != updated.pk
    original = SearchProfile.objects.get(pk=lifecycle)
    assert not apply_delivery(duplicate)
    assert SearchProfile.objects.count() == 1
    row = SearchProfile.objects.get(pk=lifecycle)
    assert (row.display_name, row.entity_version, row.updated_at) == ("After", 2, original.updated_at)


def test_non_idempotent_duplicate_fixture_regresses_only_the_selected_duplicate(settings):
    settings.LOCAL_TEST_MODE = True
    run_id = uuid4()
    profile = create_profile(display_name="Before", email_fake="duplicate@example.test", run_id=run_id)
    update_profile(profile.pk, display_name="After", run_id=run_id)
    update = EventDelivery.objects.get(
        event__entity_id=profile.pk, event__entity_version=2, consumer=Consumer.SEARCH
    )
    assert apply_delivery(update)
    update_profile(profile.pk, display_name="Newest", run_id=run_id)
    newest = EventDelivery.objects.get(
        event__entity_id=profile.pk, event__entity_version=3, consumer=Consumer.SEARCH
    )
    assert apply_delivery(newest)
    duplicate = EventDelivery.objects.create(event=update.event, consumer=Consumer.SEARCH)

    assert apply_delivery(duplicate, variant=ConsumerVariant.NON_IDEMPOTENT_DUPLICATE)
    row = SearchProfile.objects.get(pk=profile.pk)
    assert (row.display_name, row.entity_version, row.state) == ("After", 2, ProjectionState.ACTIVE)
