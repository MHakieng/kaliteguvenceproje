import httpx
import pytest
from apps.scenarios.services.catalog import read_catalog
from apps.scenarios.services.planning import plan_scenario
from apps.targets.connection import registry
from common.adapters.base import (
    SKIPPED_UNSUPPORTED_CAPABILITY,
    Capability,
    CapabilitySet,
)
from common.adapters.registry import AdapterConfig
from common.http import LocalHTTPClient
from django.core.exceptions import ValidationError


@pytest.fixture
def catalog():
    return {entry["definition"]["code"]: entry for entry in read_catalog()}


@pytest.fixture
def targets(monkeypatch):
    monkeypatch.setenv("SUT_REFERENCE_PORT", "8001")
    monkeypatch.setenv("SUT_SECONDARY_PORT", "8002")
    monkeypatch.setenv("G027_TEST_TOKEN", "synthetic-token")
    calls = []

    def respond(request):
        calls.append(request.url.path)
        assert request.url.path == "/test-control/v1/capabilities/"
        advertised = [
            "CREATE", "READ", "UPDATE", "DELETE", "RESET", "COMPONENT_OBSERVATION", "EVENT_TRACE",
            "EVENT_HOLD", "EVENT_RELEASE", "EVENT_DROP", "EVENT_DUPLICATE", "EVENT_REORDER",
            "TEMPORARY_FAILURE", "RESTORE",
        ]
        return httpx.Response(200, json={"capabilities": advertised})

    with LocalHTTPClient(transport=httpx.MockTransport(respond)) as client:
        reference = registry.build(
            "reference", AdapterConfig("http://127.0.0.1:8001", {}, {}, "G027_TEST_TOKEN"), client,
        ).capabilities()
        secondary = registry.build(
            "secondary", AdapterConfig("http://127.0.0.1:8002", {}, {}), client,
        ).capabilities()
    assert calls == ["/test-control/v1/capabilities/"]
    return {"INSTRUMENTED": reference, "BLACK_BOX": secondary}


def _plan(entry, target_mode, capabilities, *, variant=None):
    return plan_scenario(
        entry["definition"], required_mode=entry["required_mode"], target_mode=target_mode,
        capabilities=capabilities, variant=variant,
    )


def test_catalog_plans_against_appropriate_adapters(catalog, targets):
    for entry in catalog.values():
        mode = entry["required_mode"]
        assert _plan(entry, mode, targets[mode]).status == "READY", entry["definition"]["code"]
    plan = _plan(catalog["T08"], "INSTRUMENTED", targets["INSTRUMENTED"], variant="faulty")
    hold = next(step for step in plan.steps if step["action"] == "HOLD_DELIVERY")
    dispatch = next(step for step in plan.steps if "fixture" in step)
    assert hold["alias"] == dispatch["alias"] == "u"
    assert hold["entity_version"] == dispatch["entity_version"] == 2
    assert dispatch["action"] == "DISPATCH" and dispatch["fixture"] == "stale_update_after_delete"
    assert not any("fixture" in step for step in _plan(catalog["T08"], "INSTRUMENTED", targets["INSTRUMENTED"]).steps)
    assert not any("alias" in step for step in catalog["T08"]["definition"]["steps"] if step["action"] == "DISPATCH")
    black_box = _plan(catalog["T16"], "BLACK_BOX", targets["BLACK_BOX"])
    assert [step["action"] for step in black_box.steps] == ["CREATE", "OBSERVE", "DELETE", "WAIT_UNTIL", "OBSERVE", "EVALUATE"]
    assert black_box.steps[3]["alias"] == "u"


def test_t08_is_skipped_on_secondary_with_explainable_requirements(catalog, targets):
    result = _plan(catalog["T08"], "BLACK_BOX", targets["BLACK_BOX"])
    assert result.status == "SKIPPED" and result.reason_code == SKIPPED_UNSUPPORTED_CAPABILITY
    assert result.required_mode == "INSTRUMENTED"
    assert Capability.EVENT_HOLD in result.missing_capabilities and not result.steps
    assert _plan(catalog["T16"], "INSTRUMENTED", targets["INSTRUMENTED"]).status == "SKIPPED"


def test_discovery_unavailable_is_distinct_from_known_lack_of_support(catalog):
    unavailable = _plan(catalog["T08"], "INSTRUMENTED", None)
    unsupported = _plan(catalog["T08"], "INSTRUMENTED", CapabilitySet(frozenset()))
    assert unavailable.status == "BLOCKED" and unavailable.reason_code == "TARGET_CAPABILITIES_UNAVAILABLE"
    assert not unavailable.missing_capabilities
    assert unsupported.status == "SKIPPED" and unsupported.missing_capabilities


@pytest.mark.parametrize(("extra_steps", "message"), [
    ([{"action": "UPDATE", "alias": "missing", "profile": {"display_name": "Synthetic"}}], "earlier CREATE"),
    ([{"action": "DELETE", "alias": "u"}, {"action": "UPDATE", "alias": "u", "profile": {"display_name": "x"}}], "active alias"),
    ([{"action": "HOLD_DELIVERY", "event_type": "PROFILE_UPDATED", "consumer": "search"}], "earlier event"),
    ([{"action": "RELEASE_DELIVERY", "event_type": "USER_CREATED", "consumer": "search"}], "required prior state"),
    ([{"action": "RESTORE_PROCESSING", "event_type": "USER_CREATED", "consumer": "search"}], "required prior state"),
    ([{"action": "EVALUATE", "rules": ["NO_RESURRECTION"]}], "enabled policy rule"),
])
def test_invalid_order_or_dependencies_are_rejected(extra_steps, message):
    definition = {"code": "T08", "steps": [{"action": "CREATE", "alias": "u"}, *extra_steps]}
    with pytest.raises(ValidationError, match=message):
        plan_scenario(definition, required_mode="INSTRUMENTED", target_mode="INSTRUMENTED", capabilities=None)


def test_requirements_include_implied_actions_and_enabled_policy_rules(catalog, targets):
    entry = catalog["T16"]
    definition = entry["definition"]
    definition["requires"] = []
    definition["policy"]["rules"][0]["required_capabilities"] = ["EVENT_TRACE"]
    result = _plan(entry, "BLACK_BOX", CapabilitySet(frozenset({Capability.CREATE, Capability.DELETE})))
    assert set(result.missing_capabilities) == {Capability.READ, Capability.EVENT_TRACE}
    assert _plan(entry, "BLACK_BOX", targets["BLACK_BOX"]).missing_capabilities == (Capability.EVENT_TRACE,)
