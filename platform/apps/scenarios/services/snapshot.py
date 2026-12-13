import json
from hashlib import sha256
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Max

from ..models import ScenarioRevision, TestScenario
from .validation import validate_scenario_definition


def create_revision(scenario_id: UUID, definition: dict) -> ScenarioRevision:
    validate_scenario_definition(definition)
    try:
        canonical = json.dumps(definition, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        digest = sha256(canonical.encode("utf-8")).hexdigest()
    except (TypeError, ValueError):
        raise ValidationError("Scenario definition must contain JSON values.") from None

    with transaction.atomic():
        scenario = TestScenario.objects.filter(pk=scenario_id)
        # Acquire SQLite's write lock before allocating a version, as for policy revisions.
        if not scenario.update(name=F("name")):
            raise TestScenario.DoesNotExist
        if scenario.values_list("code", flat=True).get() != definition["code"]:
            raise ValidationError("Definition code must match the scenario code.")
        latest = ScenarioRevision.objects.filter(scenario_id=scenario_id).aggregate(latest=Max("version"))["latest"]
        revision = ScenarioRevision.objects.create(
            scenario_id=scenario_id, version=(latest or 0) + 1,
            definition_json=json.loads(canonical), sha256=digest,
        )
        scenario.update(active_revision=revision)
    return revision
