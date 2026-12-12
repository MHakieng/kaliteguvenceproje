import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import pytest
from apps.accounts.models import LifecycleState, ProfileRecord
from apps.accounts.services.profile_service import (
    create_profile,
    delete_profile,
    update_profile,
)
from apps.outbox.models import (
    Consumer,
    DeliveryState,
    EventDelivery,
    EventType,
    OutboxEvent,
)
from apps.projections.models import CacheProfile, ProjectionState, SearchProfile
from django.core.exceptions import ValidationError
from django.db import OperationalError, connections
from django.db.models import QuerySet

pytestmark = pytest.mark.django_db


@pytest.mark.django_db(databases=["default", "cache_db", "search_db"])
def test_outbox_tables_and_lifecycle_snapshots():
    for alias in ("default", "cache_db", "search_db"):
        tables = connections[alias].introspection.table_names()
        for model in (OutboxEvent, EventDelivery):
            assert (model._meta.db_table in tables) == (alias == "default")

    run_id = uuid4()
    profile_id = uuid4()
    for projection in (CacheProfile, SearchProfile):
        projection.objects.create(
            entity_id=profile_id, display_name="Existing", entity_version=1, state=ProjectionState.ACTIVE
        )
    profile = create_profile(
        profile_id=profile_id, display_name="Ada", email_fake="ada@example.test",
        run_id=run_id, correlation_id="create-corr"
    )
    original = OutboxEvent.objects.get()
    update_profile(profile.pk, display_name="Ada Updated", run_id=run_id, correlation_id="update-corr")
    deleted = delete_profile(profile.pk, run_id=run_id, correlation_id="delete-corr")
    assert deleted.lifecycle_state == LifecycleState.DELETED

    events = list(OutboxEvent.objects.order_by("entity_version"))
    assert [event.entity_version for event in events] == [1, 2, 3]
    assert [event.event_type for event in events] == [
        EventType.USER_CREATED, EventType.PROFILE_UPDATED, EventType.USER_DELETED
    ]
    assert [event.correlation_id for event in events] == ["create-corr", "update-corr", "delete-corr"]
    assert len({event.event_id for event in events}) == 3
    assert events[0].payload_json == original.payload_json
    assert [event.payload_json["display_name"] for event in events] == ["Ada", "Ada Updated", "Ada Updated"]
    assert [event.payload_json["lifecycle_state"] for event in events] == ["ACTIVE", "ACTIVE", "DELETED"]
    assert events[2].payload_json["deleted_at"] == deleted.deleted_at.isoformat()
    assert all(event.run_id == run_id and event.entity_id == profile.pk for event in events)

    delivery_ids = set()
    for event in events:
        assert event.payload_json["entity_id"] == str(profile.pk)
        assert event.payload_json["entity_version"] == event.entity_version
        deliveries = list(event.deliveries.all())
        assert len(deliveries) == 2
        assert {delivery.consumer for delivery in deliveries} == set(Consumer.values)
        for delivery in deliveries:
            assert delivery.event_id == event.event_id
            assert delivery.state == DeliveryState.PENDING and delivery.attempt_count == 0
            assert delivery.processed_at is None and delivery.last_error == ""
            delivery_ids.add(delivery.delivery_id)
    assert len(delivery_ids) == 6
    assert not delivery_ids.intersection(event.event_id for event in events)
    for projection in (CacheProfile, SearchProfile):
        stored = projection.objects.get()
        assert (stored.pk, stored.display_name, stored.entity_version, stored.state) == (
            profile_id, "Existing", 1, ProjectionState.ACTIVE
        )


def test_delivery_can_reference_same_event_and_consumer_again():
    create_profile(display_name="Ada", email_fake="ada@example.test")
    delivery = EventDelivery.objects.get(consumer=Consumer.CACHE)
    second = EventDelivery.objects.create(event=delivery.event, consumer=Consumer.CACHE)
    assert delivery.event_id == second.event_id and delivery.pk != second.pk


def test_rejected_mutations_and_repeat_delete_do_not_emit_events():
    profile = create_profile(display_name="Ada", email_fake="ada@example.test")
    with pytest.raises(ValidationError):
        create_profile(profile_id=profile.pk, display_name="Other", email_fake="other@example.test")
    with pytest.raises(ValidationError):
        update_profile(profile.pk, email_fake="invalid")
    with pytest.raises(ProfileRecord.DoesNotExist):
        delete_profile(uuid4())
    assert (OutboxEvent.objects.count(), EventDelivery.objects.count()) == (1, 2)
    first = delete_profile(profile.pk)
    repeat = delete_profile(profile.pk)
    assert first.entity_version == repeat.entity_version == 2
    with pytest.raises(ValidationError, match="Deleted profiles"):
        update_profile(profile.pk, display_name="Reopened")
    assert (OutboxEvent.objects.count(), EventDelivery.objects.count()) == (2, 4)


@pytest.mark.parametrize("operation", ["create", "update", "delete"])
@pytest.mark.parametrize("failed_model", [OutboxEvent, EventDelivery])
def test_primary_and_outbox_roll_back_together(monkeypatch, operation, failed_model):
    created = None
    if operation != "create":
        created = create_profile(display_name="Ada", email_fake="ada@example.test")

    original_create = QuerySet.create
    failure_seen = []

    def fail_write(queryset, **kwargs):
        if queryset.model is failed_model:
            if failed_model is OutboxEvent:
                failure_seen.append(True)
                raise OperationalError("injected outbox write failure")
            if kwargs["consumer"] == Consumer.SEARCH:
                assert EventDelivery.objects.filter(event=kwargs["event"], consumer=Consumer.CACHE).exists()
                failure_seen.append(True)
                raise OperationalError("injected delivery write failure")
        return original_create(queryset, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(QuerySet, "create", fail_write)
        with pytest.raises(OperationalError, match="injected"):
            if operation == "create":
                create_profile(display_name="Ada", email_fake="ada@example.test")
            elif operation == "update":
                update_profile(created.pk, display_name="Changed")
            else:
                delete_profile(created.pk)

    assert failure_seen == [True]
    existing = int(created is not None)
    assert (ProfileRecord.objects.count(), OutboxEvent.objects.count(), EventDelivery.objects.count()) == (
        existing, existing, 2 * existing
    )
    if created is not None:
        restored = ProfileRecord.objects.get(pk=created.pk)
        assert restored.display_name == "Ada" and restored.entity_version == 1
        assert restored.lifecycle_state == LifecycleState.ACTIVE and restored.deleted_at is None


def test_concurrent_updates_use_matching_outbox_versions():
    script = """
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import sys

import django
from django.conf import settings
from django.core.management import call_command
from django.db import connections

settings.DATABASES["default"]["NAME"] = sys.argv[1]
django.setup()

from apps.accounts.services.profile_service import create_profile, get_active_profile, update_profile
from apps.outbox.models import EventDelivery, OutboxEvent

call_command("migrate", database="default", interactive=False, verbosity=0)
profile = create_profile(display_name="initial", email_fake="initial@example.test")
barrier = Barrier(2)

def write(field):
    try:
        results = []
        for index in range(6):
            value = f"name-{index}" if field == "display_name" else f"email-{index}@example.test"
            barrier.wait(timeout=10)
            updated = update_profile(profile.pk, **{field: value})
            results.append((updated.entity_version, updated.display_name, updated.email_fake))
        return results
    finally:
        connections.close_all()

with ThreadPoolExecutor(max_workers=2) as pool:
    batches = list(pool.map(write, ("display_name", "email_fake")))
versions = sorted(batches[0] + batches[1])
assert [item[0] for item in versions] == list(range(2, 14))
events = OutboxEvent.objects.filter(entity_id=profile.pk, entity_version__gt=1).order_by("entity_version")
assert [(row.entity_version, row.payload_json["display_name"], row.payload_json["email_fake"])
        for row in events] == versions
assert EventDelivery.objects.count() == 26
final = get_active_profile(profile.pk)
assert (final.entity_version, final.display_name, final.email_fake) == (13, "name-5", "email-5@example.test")
connections.close_all()
"""
    project = Path(__file__).resolve().parents[3]
    temp_root = project.parent / "tmp"
    temp_root.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="g008-", dir=temp_root) as directory:
        result = subprocess.run(
            [sys.executable, "-c", script, str(Path(directory) / "outbox.sqlite3")],
            cwd=project,
            env=os.environ | {"DJANGO_SETTINGS_MODULE": "config.settings.test"},
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    assert result.returncode == 0, result.stderr
