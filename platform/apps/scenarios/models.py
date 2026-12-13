from uuid import uuid4

from django.db import models

SCENARIO_CODES = tuple(f"T{number:02d}" for number in range(1, 17))


class TestScenario(models.Model):
    class Priority(models.TextChoices):
        P0 = "P0", "P0"
        P1 = "P1", "P1"

    class Mode(models.TextChoices):
        INSTRUMENTED = "INSTRUMENTED", "Instrumented"
        BLACK_BOX = "BLACK_BOX", "Black box"

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    code = models.CharField(max_length=3, unique=True, choices=[(code, code) for code in SCENARIO_CODES])
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    priority = models.CharField(max_length=2, choices=Priority.choices)
    required_mode = models.CharField(max_length=12, choices=Mode.choices)
    active_revision = models.ForeignKey(
        "ScenarioRevision", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )


class ScenarioRevision(models.Model):
    scenario = models.ForeignKey(TestScenario, on_delete=models.PROTECT, related_name="revisions")
    version = models.PositiveIntegerField()
    definition_json = models.JSONField()
    sha256 = models.CharField(max_length=64, editable=False)
    frozen = models.BooleanField(default=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=("scenario", "version"), name="scenario_revision_unique_version"),
            models.CheckConstraint(condition=models.Q(version__gte=1, frozen=True), name="scenario_revision_frozen"),
        )
