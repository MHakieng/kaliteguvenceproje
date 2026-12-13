from uuid import uuid4

from django.conf import settings
from django.db import models


class LifecyclePolicy(models.Model):
    class Domain(models.TextChoices):
        USER_PROFILE = "USER_PROFILE", "User profile"

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    name = models.CharField(max_length=150)
    domain = models.CharField(max_length=12, choices=Domain.choices, default=Domain.USER_PROFILE)
    description = models.TextField(blank=True)
    active_revision = models.ForeignKey(
        "PolicyRevision", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)


class PolicyRevision(models.Model):
    policy = models.ForeignKey(LifecyclePolicy, on_delete=models.PROTECT, related_name="revisions")
    version = models.PositiveIntegerField()
    definition_json = models.JSONField()
    definition_hash = models.CharField(max_length=64, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    frozen = models.BooleanField(default=True, editable=False)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=("policy", "version"), name="policy_revision_unique_version"),
            models.CheckConstraint(condition=models.Q(version__gte=1, frozen=True), name="policy_revision_frozen"),
        )
