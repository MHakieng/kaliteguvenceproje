from uuid import uuid4

from django.db import models


class LifecycleState(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    DELETED = "DELETED", "Deleted"


class ProfileRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    display_name = models.CharField(max_length=150)
    email_fake = models.EmailField()
    entity_version = models.PositiveIntegerField(default=1, editable=False)
    lifecycle_state = models.CharField(
        max_length=7, choices=LifecycleState.choices, default=LifecycleState.ACTIVE, editable=False
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True, editable=False)
