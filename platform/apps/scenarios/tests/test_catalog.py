import json
from collections import Counter
from shutil import copytree

import pytest
from apps.scenarios.models import SCENARIO_CODES, ScenarioRevision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.catalog import CATALOG_DIR, load_catalog, read_catalog
from django.core.exceptions import ValidationError
from django.core.management import call_command


def test_catalog_and_independent_expectations_cover_all_scenarios():
    entries = {entry["definition"]["code"]: entry for entry in read_catalog()}
    assert tuple(entries) == SCENARIO_CODES
    assert Counter(entry["priority"] for entry in entries.values()) == {"P0": 12, "P1": 4}
    manifest = json.loads((CATALOG_DIR.parent / "docs/experiments/ground_truth.json").read_text())
    assert manifest["scenarios"].keys() == entries.keys()
    for code, expected in manifest["scenarios"].items():
        definition = entries[code]["definition"]
        assert expected.keys() == definition.get("variants", {"default": {}}).keys()
        policy_codes = {rule["code"] for rule in definition["policy"]["rules"]}
        assert all(case["rule"] in policy_codes and case["evidence"] for case in expected.values())

    t08 = entries["T08"]["definition"]
    actions = [step["action"] for step in t08["steps"]]
    hold, delete, release = map(actions.index, ("HOLD_DELIVERY", "DELETE", "RELEASE_DELIVERY"))
    assert hold < delete < release
    assert t08["steps"][hold]["entity_version"] == t08["steps"][release]["entity_version"] == 2
    assert t08["steps"][release - 1]["action"] == "OBSERVE"
    assert t08["steps"][release + 1]["action"] == "DISPATCH"
    assert t08["variants"]["faulty"]["step"] == release + 2
    assert manifest["scenarios"]["T08"]["healthy"]["statuses"] == ["PASS"]
    assert manifest["scenarios"]["T08"]["faulty"]["statuses"] == ["FAIL"]
    assert manifest["scenarios"]["T14"]["faulty"]["statuses"] == ["INCONCLUSIVE"]
    assert set(entries["T16"]["definition"]["requires"]) == {"CREATE", "READ", "DELETE"}


@pytest.mark.django_db
def test_management_command_is_repeatable_and_keeps_current_revision_ids(capsys):
    call_command("load_scenario_catalog")
    ids = dict(Scenario.objects.values_list("code", "active_revision_id"))
    assert len(ids) == 16 and ScenarioRevision.objects.count() == 16
    assert "16 new revisions" in capsys.readouterr().out
    call_command("load_scenario_catalog")
    assert dict(Scenario.objects.values_list("code", "active_revision_id")) == ids
    assert ScenarioRevision.objects.count() == 16
    assert "0 new revisions" in capsys.readouterr().out


@pytest.mark.django_db
def test_catalog_rejects_invalid_policy_before_saving_and_versions_valid_changes(tmp_path):
    directory = tmp_path / "catalog"
    copytree(CATALOG_DIR, directory)
    assert load_catalog(directory) == (16, 16)
    row = Scenario.objects.get(code="T08")
    first_id = row.active_revision_id
    file = directory / "T08.json"
    entry = json.loads(file.read_text(encoding="utf-8"))
    entry["definition"]["policy"]["rules"][0]["observation_window_ms"] = -1
    file.write_text(json.dumps(entry), encoding="utf-8")
    with pytest.raises(ValidationError, match="T08.json.*observation_window_ms"):
        load_catalog(directory)
    assert ScenarioRevision.objects.count() == 16
    entry["definition"]["policy"]["rules"][0]["observation_window_ms"] = 4000
    next(step for step in entry["definition"]["steps"] if "window_ms" in step)["window_ms"] = 4000
    file.write_text(json.dumps(entry), encoding="utf-8")
    assert load_catalog(directory) == (16, 1)
    row.refresh_from_db()
    assert row.active_revision.version == 2
    assert ScenarioRevision.objects.get(pk=first_id).definition_json["policy"]["rules"][0]["observation_window_ms"] == 3000
    assert load_catalog(directory) == (16, 0)
