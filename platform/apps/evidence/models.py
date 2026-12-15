from common.schemas import DeliveryState
from django.conf import settings
from django.db import models


class EventTrace(models.Model):
    run = models.ForeignKey("executions.TestRun", on_delete=models.CASCADE, related_name="event_traces")
    event_id = models.CharField(max_length=64)
    delivery_id = models.CharField(max_length=64)
    correlation_id = models.CharField(max_length=255)
    entity_ref = models.CharField(max_length=255)
    event_type = models.CharField(max_length=32)
    entity_version = models.PositiveBigIntegerField(null=True, blank=True)
    consumer = models.CharField(max_length=32)
    created_at = models.DateTimeField()
    dispatched_at = models.DateTimeField(null=True, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    delivery_status = models.CharField(max_length=12, choices=tuple((item.value, item.name.title()) for item in DeliveryState))
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=("run", "delivery_id"), name="event_trace_unique_run_delivery"),
        )


class EvidenceArtifact(models.Model):
    class Kind(models.TextChoices):
        REQUEST_META = "REQUEST_META", "Request metadata"
        RESPONSE_META = "RESPONSE_META", "Response metadata"
        OBSERVATION = "OBSERVATION", "Observation"
        EVENT_TRACE = "EVENT_TRACE", "Event trace"
        FAULT_ACK = "FAULT_ACK", "Fault acknowledgement"
        EXPORT = "EXPORT", "Export"

    run = models.ForeignKey("executions.TestRun", on_delete=models.CASCADE, related_name="evidence_artifacts")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    relative_path = models.CharField(max_length=512, blank=True)
    payload_json = models.JSONField(null=True, blank=True)
    sha256 = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    redacted = models.BooleanField(default=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=("run", "kind", "sha256"), name="evidence_artifact_unique_payload"),
            models.CheckConstraint(
                condition=models.Q(relative_path__gt="") | models.Q(payload_json__isnull=False),
                name="evidence_artifact_has_location_or_payload",
            ),
        )


class ReportSnapshot(models.Model):
    run = models.OneToOneField("executions.TestRun", on_delete=models.CASCADE, related_name="report_snapshot")
    summary_json = models.JSONField()
    schema_version = models.CharField(max_length=16)
    created_at = models.DateTimeField(auto_now_add=True)


class ReplayRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        RUNNING = "RUNNING", "Running"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"

    source_run = models.ForeignKey("executions.TestRun", on_delete=models.PROTECT, related_name="replay_sources")
    new_run = models.ForeignKey(
        "executions.TestRun", on_delete=models.SET_NULL, null=True, blank=True, related_name="replay_results",
    )
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="replay_requests")
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
