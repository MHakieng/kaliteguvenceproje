from uuid import uuid4

from django.db import models

TEMPORARY_FAILURE_CODE = "TEMPORARY_FAILURE"


class EventType(models.TextChoices):
    USER_CREATED = "USER_CREATED", "User created"
    PROFILE_UPDATED = "PROFILE_UPDATED", "Profile updated"
    USER_DELETED = "USER_DELETED", "User deleted"


class Consumer(models.TextChoices):
    CACHE = "cache", "Cache"
    SEARCH = "search", "Search"


class DeliveryState(models.TextChoices):
    PENDING = "PENDING", "Pending"
    HELD = "HELD", "Held"
    DELIVERED = "DELIVERED", "Delivered"
    DROPPED = "DROPPED", "Dropped"
    FAILED = "FAILED", "Failed"


class OutboxEvent(models.Model):
    event_id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    entity_id = models.UUIDField()
    entity_version = models.PositiveIntegerField()
    event_type = models.CharField(max_length=15, choices=EventType.choices)
    payload_json = models.JSONField()
    run_id = models.UUIDField(null=True, blank=True)
    correlation_id = models.CharField(max_length=128, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=("entity_id", "entity_version"), name="outbox_entity_version_unique"),
        )


class EventDelivery(models.Model):
    delivery_id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    event = models.ForeignKey(OutboxEvent, related_name="deliveries", on_delete=models.CASCADE)
    consumer = models.CharField(max_length=6, choices=Consumer.choices)
    state = models.CharField(max_length=9, choices=DeliveryState.choices, default=DeliveryState.PENDING)
    attempt_count = models.PositiveIntegerField(default=0)
    processed_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default="")
    temporary_failure_armed = models.BooleanField(default=False)
