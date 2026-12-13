from uuid import uuid4

from common.schemas import Availability, EntityState, VerdictStatus
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.policies.services.validation import COMPONENTS
from apps.targets.models import TestTarget


class ExecutionState(models.TextChoices):
    QUEUED = "QUEUED", "Queued"
    PREPARING = "PREPARING", "Preparing"
    RUNNING = "RUNNING", "Running"
    EVALUATING = "EVALUATING", "Evaluating"
    CLEANING = "CLEANING", "Cleaning"
    COMPLETED = "COMPLETED", "Completed"
    ERROR = "ERROR", "Error"
    CANCELLED = "CANCELLED", "Cancelled"


class CleanupState(models.TextChoices):
    PENDING = "PENDING", "Pending"
    COMPLETED = "COMPLETED", "Completed"
    FAILED = "FAILED", "Failed"
    SKIPPED = "SKIPPED", "Skipped"


_OUTCOMES = tuple((value.value, value.name.title()) for value in VerdictStatus if value != VerdictStatus.PENDING)
_COMPONENT_CHOICES = tuple((name, name) for name in COMPONENTS)


class TestRun(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    target = models.ForeignKey(TestTarget, on_delete=models.PROTECT, related_name="runs")
    scenario_revision = models.ForeignKey("scenarios.ScenarioRevision", on_delete=models.PROTECT, related_name="runs")
    policy_revision = models.ForeignKey("policies.PolicyRevision", on_delete=models.PROTECT, related_name="runs")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="test_runs")
    mode = models.CharField(max_length=12, choices=TestTarget.Mode.choices)
    variant = models.CharField(max_length=64, blank=True)
    requested_seed = models.BigIntegerField(null=True, blank=True)
    environment_label = models.CharField(max_length=5, choices=TestTarget.Environment.choices)
    target_snapshot = models.JSONField()
    target_capability_snapshot = models.JSONField()
    policy_snapshot = models.JSONField()
    scenario_snapshot = models.JSONField()
    timeout_budget_ms = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    execution_state = models.CharField(
        max_length=10, choices=ExecutionState.choices, default=ExecutionState.QUEUED, db_index=True
    )
    test_outcome = models.CharField(max_length=12, choices=_OUTCOMES, null=True, blank=True)
    cancel_requested_at = models.DateTimeField(null=True, blank=True)
    cleanup_result = models.JSONField(null=True, blank=True)
    cleanup_state = models.CharField(max_length=9, choices=CleanupState.choices, default=CleanupState.PENDING)
    terminal_reason = models.TextField(blank=True)
    attempt_no = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=models.Q(execution_state__in=ExecutionState.values), name="test_run_valid_execution_state"
            ),
            models.CheckConstraint(
                condition=models.Q(test_outcome__isnull=True) | models.Q(test_outcome__in=[value for value, _ in _OUTCOMES]),
                name="test_run_valid_outcome",
            ),
            models.CheckConstraint(
                condition=models.Q(timeout_budget_ms__gt=0, attempt_no__gt=0), name="test_run_positive_budget_and_attempt"
            ),
        )


class RunStep(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        RUNNING = "RUNNING", "Running"
        COMPLETED = "COMPLETED", "Completed"
        ERROR = "ERROR", "Error"
        SKIPPED = "SKIPPED", "Skipped"
        CANCELLED = "CANCELLED", "Cancelled"

    run = models.ForeignKey(TestRun, on_delete=models.CASCADE, related_name="steps")
    index = models.PositiveIntegerField()
    action = models.CharField(max_length=32)
    input_snapshot = models.JSONField(default=dict, blank=True)
    output_snapshot = models.JSONField(default=dict, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.PENDING)
    error_code = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ("index",)
        constraints = (models.UniqueConstraint(fields=("run", "index"), name="run_step_unique_index"),)


class Observation(models.Model):
    run = models.ForeignKey(TestRun, on_delete=models.CASCADE, related_name="observations")
    step = models.ForeignKey(RunStep, on_delete=models.SET_NULL, null=True, blank=True, related_name="observations")
    entity_ref = models.CharField(max_length=255)
    component = models.CharField(max_length=16, choices=_COMPONENT_CHOICES)
    observed_at = models.DateTimeField()
    elapsed_ms = models.PositiveBigIntegerField()
    availability = models.CharField(max_length=11, choices=tuple((v.value, v.name.title()) for v in Availability))
    state = models.CharField(max_length=7, choices=tuple((v.value, v.name.title()) for v in EntityState))
    entity_version = models.PositiveBigIntegerField(null=True, blank=True)
    digest = models.CharField(max_length=64, null=True, blank=True)
    raw_evidence_ref = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=(
                    models.Q(availability=Availability.AVAILABLE.value, state__in=[state.value for state in EntityState])
                    | models.Q(availability=Availability.UNAVAILABLE.value, state=EntityState.UNKNOWN.value)
                ),
                name="observation_valid_availability_state",
            ),
        )

    def clean(self):
        if self.step_id is not None and RunStep.objects.filter(pk=self.step_id).exclude(run_id=self.run_id).exists():
            raise ValidationError({"step": "Observation step must belong to the same run."})


class FaultAction(models.Model):
    class Kind(models.TextChoices):
        DELAY = "DELAY", "Delay"
        DROP = "DROP", "Drop"
        DUPLICATE = "DUPLICATE", "Duplicate"
        REORDER = "REORDER", "Reorder"
        TEMPORARY_FAILURE = "TEMPORARY_FAILURE", "Temporary failure"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPLIED = "APPLIED", "Applied"
        RELEASED = "RELEASED", "Released"
        FAILED = "FAILED", "Failed"
        SKIPPED = "SKIPPED", "Skipped"

    run = models.ForeignKey(TestRun, on_delete=models.CASCADE, related_name="fault_actions")
    fault_kind = models.CharField(max_length=17, choices=Kind.choices)
    target_component = models.CharField(max_length=16, choices=_COMPONENT_CHOICES)
    request_json = models.JSONField(default=dict, blank=True)
    ack_json = models.JSONField(default=dict, blank=True)
    applied_at = models.DateTimeField(null=True, blank=True)
    released_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)


class RunLease(models.Model):
    run = models.OneToOneField(TestRun, on_delete=models.CASCADE, related_name="lease")
    worker_id = models.CharField(max_length=128)
    leased_at = models.DateTimeField()
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        constraints = (
            models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("leased_at")), name="run_lease_valid_window"),
        )
