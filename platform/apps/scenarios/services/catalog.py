import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from ..models import SCENARIO_CODES, TestScenario
from .snapshot import create_revision
from .validation import validate_scenario_definition

CATALOG_DIR = Path(__file__).resolve().parents[4] / "scenario_catalog"
_P1 = {"T06", "T11", "T13", "T15"}
_METADATA = {"name", "description", "priority", "required_mode"}


def read_catalog(directory=CATALOG_DIR):
    entries = []
    paths = sorted(directory.glob("*.json"))
    if [path.stem for path in paths] != list(SCENARIO_CODES):
        raise ValidationError("Catalog must contain exactly T01.json through T16.json.")
    for path in paths:
        try:
            entry = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(entry, dict) or entry.keys() != _METADATA | {"definition"}:
                raise ValidationError("Catalog entry has missing or unknown fields.")
            definition = entry["definition"]
            validate_scenario_definition(definition)
            if definition["code"] != path.stem or "policy" not in definition:
                raise ValidationError("Definition must match the file code and include a policy.")
            if (
                not isinstance(entry["name"], str) or not entry["name"].strip() or len(entry["name"]) > 150
                or not isinstance(entry["description"], str)
                or entry["priority"] != ("P1" if path.stem in _P1 else "P0")
                or entry["required_mode"] != ("BLACK_BOX" if path.stem == "T16" else "INSTRUMENTED")
            ):
                raise ValidationError("Invalid catalog metadata.")
            enabled = {rule["code"] for rule in definition["policy"]["rules"] if rule["enabled"]}
            for step in definition["steps"]:
                if step["action"] == "EVALUATE" and set(step["rules"]) - enabled:
                    raise ValidationError("Evaluation requires an enabled policy rule.")
                if step["action"] == "OBSERVE" and set(step["components"]) - set(definition["policy"]["components"]):
                    raise ValidationError("Observation references components outside the policy.")
        except (OSError, ValueError, ValidationError) as exc:
            raise ValidationError(f"{path.name}: {exc}") from exc
        entries.append(entry)
    return entries


def load_catalog(directory=CATALOG_DIR):
    entries = read_catalog(directory)
    created_revisions = 0
    with transaction.atomic():
        # Serialize SQLite catalog writers before update_or_create reads existing rows.
        TestScenario.objects.filter(code=SCENARIO_CODES[0]).update(name=F("name"))
        for entry in entries:
            definition = entry["definition"]
            scenario, _ = TestScenario.objects.update_or_create(
                code=definition["code"], defaults={field: entry[field] for field in _METADATA},
            )
            if scenario.active_revision_id and scenario.active_revision.definition_json == definition:
                continue
            create_revision(scenario.pk, definition)
            created_revisions += 1
    return len(entries), created_revisions
