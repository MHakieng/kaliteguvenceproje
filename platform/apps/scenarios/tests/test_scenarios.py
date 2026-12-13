from hashlib import sha256

import pytest
from apps.scenarios.models import ScenarioRevision
from apps.scenarios.models import TestScenario as Scenario
from apps.scenarios.services.snapshot import create_revision
from apps.scenarios.services.validation import validate_scenario_definition
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

CREATE = {"action": "CREATE", "alias": "u"}
SELECT = {"event_type": "PROFILE_UPDATED", "consumer": "search"}


def test_documented_step_shapes_are_accepted():
    steps = [
        {"action": "RESET"},
        CREATE,
        {"action": "WAIT_UNTIL", "condition": "PROJECTIONS_CONVERGED", "timeout_ms": 1800, "poll_interval_ms": 50},
        *[
            {"action": action, **SELECT}
            for action in ("HOLD_DELIVERY", "RELEASE_DELIVERY", "DROP_DELIVERY", "DUPLICATE_DELIVERY",
                           "SET_FAILURE", "RESTORE_PROCESSING")
        ],
        {"action": "UPDATE", "alias": "u", "profile": {"display_name": "Synthetic"}},
        {"action": "DELETE", "alias": "u"},
        {"action": "OBSERVE", "components": ["primary", "cache", "search"]},
        {"action": "EVALUATE", "rules": ["NO_RESURRECTION"]},
        {"action": "CLEANUP"},
    ]
    validate_scenario_definition({"code": "T08", "requires": ["EVENT_HOLD", "EVENT_RELEASE"], "steps": steps})


@pytest.mark.parametrize(("prefix", "step", "message"), [
    ([], {"action": "SHELL", "command": "echo synthetic"}, r"steps\[0\].action"),
    ([], {"action": "PYTHON", "expression": "print('synthetic')"}, r"steps\[0\].action"),
    ([], {"action": "SQL", "query": "SELECT 1"}, r"steps\[0\].action"),
    ([], {"action": "RESET", "sql": "SELECT 1"}, "unsupported arguments"),
    ([], {"action": "CREATE", "alias": "users[0]"}, "simple identifier"),
    ([CREATE], CREATE, "already defined"),
    ([CREATE], {"action": "UPDATE", "alias": "missing", "profile": {"display_name": "x"}}, "earlier CREATE"),
    ([CREATE, {"action": "RESET"}], {"action": "DELETE", "alias": "u"}, "earlier CREATE"),
    ([CREATE], {"action": "UPDATE", "alias": "u"}, r"steps\[1\].profile is required"),
    ([CREATE], {"action": "UPDATE", "alias": "u", "profile": {"display_name": {"expression": "x"}}}, "text fields"),
    ([CREATE], {"action": "HOLD_DELIVERY", "event_type": "PROFILE_UPDATED"}, "consumer is required"),
    ([CREATE], {"action": "HOLD_DELIVERY", "event_type": "PROFILE_UPDATED", "consumer": "primary"}, "consumer"),
    ([CREATE], {"action": "RELEASE_DELIVERY", "event_type": "MISSING", "consumer": "cache"}, "event_type"),
    ([CREATE], {"action": "OBSERVE", "components": ["external"]}, "components"),
    ([CREATE, {"action": "CREATE", "alias": "v"}], {"action": "OBSERVE", "components": ["primary"]}, "exactly one"),
    ([CREATE], {"action": "WAIT_UNTIL", "condition": "eval(user_input)"}, "condition"),
    ([CREATE], {"action": "WAIT_UNTIL", "condition": "SEARCH_DELETED", "timeout_ms": True}, "timeout_ms"),
    ([CREATE], {"action": "WAIT_UNTIL", "condition": "SEARCH_DELETED", "poll_interval_ms": 0}, "poll_interval_ms"),
    ([CREATE], {"action": "EVALUATE", "rules": ["UNKNOWN"]}, "rules"),
])
def test_bad_steps_are_rejected_with_reference_to_the_argument(prefix, step, message):
    with pytest.raises(ValidationError, match=message):
        validate_scenario_definition({"code": "T08", "steps": [*prefix, step]})


@pytest.mark.django_db
def test_snapshot_creation_and_immutability():
    scenario = Scenario.objects.create(
        code="T08", name="Synthetic scenario", priority=Scenario.Priority.P0, required_mode=Scenario.Mode.INSTRUMENTED,
    )
    definition = {"code": "T08", "steps": [CREATE]}
    first = create_revision(scenario.pk, definition)
    assert first.sha256 == sha256(b'{"code":"T08","steps":[{"action":"CREATE","alias":"u"}]}').hexdigest()
    same_content = create_revision(scenario.pk, {"steps": [{"alias": "u", "action": "CREATE"}], "code": "T08"})
    assert same_content.sha256 == first.sha256
    latest = create_revision(scenario.pk, definition | {"steps": [CREATE, {"action": "DELETE", "alias": "u"}]})
    scenario.refresh_from_db()
    assert (first.version, same_content.version, latest.version, scenario.active_revision_id) == (1, 2, 3, latest.pk)
    assert latest.frozen and latest.sha256 != first.sha256
    with pytest.raises(IntegrityError, match="Scenario revisions are immutable"), transaction.atomic():
        ScenarioRevision.objects.filter(pk=first.pk).update(definition_json=latest.definition_json)
    first.refresh_from_db()
    assert first.definition_json == definition and first.frozen
    with pytest.raises(ValidationError, match="match the scenario code"):
        create_revision(scenario.pk, definition | {"code": "T01"})
    with pytest.raises(ValidationError, match="requires"):
        create_revision(scenario.pk, definition | {"requires": ["UNKNOWN"]})
    scenario.refresh_from_db()
    assert scenario.active_revision_id == latest.pk and scenario.revisions.count() == 3
