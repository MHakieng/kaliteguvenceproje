from uuid import uuid4

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

from .validators import (
    validate_base_url,
    validate_endpoint_paths,
    validate_response_mapping,
)


class TestTarget(models.Model):
    class Kind(models.TextChoices):
        REFERENCE = "REFERENCE", "Reference"
        SECONDARY = "SECONDARY", "Secondary"

    class Mode(models.TextChoices):
        INSTRUMENTED = "INSTRUMENTED", "Instrumented"
        BLACK_BOX = "BLACK_BOX", "Black box"

    class Environment(models.TextChoices):
        LOCAL = "local", "Local"
        TEST = "test", "Test"

    class Health(models.TextChoices):
        UNCHECKED = "UNCHECKED", "Unchecked"
        HEALTHY = "HEALTHY", "Healthy"
        UNHEALTHY = "UNHEALTHY", "Unhealthy"

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    name = models.CharField(max_length=150)
    kind = models.CharField(max_length=9, choices=Kind.choices)
    mode = models.CharField(max_length=12, choices=Mode.choices)
    base_url = models.CharField(max_length=255, validators=[validate_base_url])
    environment_label = models.CharField(max_length=5, choices=Environment.choices, default=Environment.LOCAL)
    adapter_key = models.SlugField(max_length=64)
    endpoint_paths = models.JSONField(default=dict, blank=True, validators=[validate_endpoint_paths])
    response_mapping = models.JSONField(default=dict, blank=True, validators=[validate_response_mapping])
    auth_env_key = models.CharField(
        max_length=128,
        blank=True,
        validators=[RegexValidator(r"\A[A-Z_][A-Z0-9_]*\Z", "Use an environment variable name.")],
    )
    enabled = models.BooleanField(default=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_health_status = models.CharField(max_length=9, choices=Health.choices, default=Health.UNCHECKED)
    last_health_at = models.DateTimeField(null=True, blank=True)


class TargetCapabilitySnapshot(models.Model):
    class Source(models.TextChoices):
        DISCOVERED = "DISCOVERED", "Discovered"
        MANUAL = "MANUAL", "Manual"
        MIXED = "MIXED", "Mixed"

    target = models.ForeignKey(TestTarget, related_name="capability_snapshots", on_delete=models.CASCADE)
    captured_at = models.DateTimeField(auto_now_add=True)
    capabilities_json = models.JSONField(default=dict)
    source = models.CharField(max_length=10, choices=Source.choices)
    is_valid = models.BooleanField(default=False)
    validation_message = models.TextField(blank=True)
