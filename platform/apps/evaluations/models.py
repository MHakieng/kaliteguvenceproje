from common.schemas import VerdictStatus
from django.db import models

_VERDICTS = tuple((value.value, value.name.title()) for value in VerdictStatus)


class RuleEvaluation(models.Model):
    class Confidence(models.TextChoices):
        CONFIRMED_VIOLATION = "CONFIRMED_VIOLATION", "Confirmed violation"
        SUPPORTED = "SUPPORTED", "Supported"
        INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE", "Insufficient evidence"
        NOT_APPLICABLE = "NOT_APPLICABLE", "Not applicable"

    run = models.ForeignKey("executions.TestRun", on_delete=models.CASCADE, related_name="rule_evaluations")
    rule_code = models.CharField(max_length=32)
    status = models.CharField(max_length=12, choices=_VERDICTS)
    decided_at = models.DateTimeField()
    reason_code = models.CharField(max_length=96)
    expected_json = models.JSONField(default=dict, blank=True)
    observed_json = models.JSONField(default=dict, blank=True)
    evidence_refs = models.JSONField(default=list, blank=True)
    confidence = models.CharField(max_length=24, choices=Confidence.choices)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=("run", "rule_code"), name="rule_evaluation_unique_run_rule"),
        )


class RuleViolation(models.Model):
    evaluation = models.ForeignKey(RuleEvaluation, on_delete=models.CASCADE, related_name="violations")
    violation_code = models.CharField(max_length=96)
    component = models.CharField(max_length=16, blank=True)
    entity_ref = models.CharField(max_length=255, blank=True)
    first_observed_at = models.DateTimeField(null=True, blank=True)
    last_observed_at = models.DateTimeField(null=True, blank=True)
    description = models.TextField()
    evidence_refs = models.JSONField(default=list, blank=True)
