from copy import deepcopy
from dataclasses import dataclass

from common.adapters.base import (
    SKIPPED_UNSUPPORTED_CAPABILITY,
    Capability,
    CapabilitySet,
)
from django.core.exceptions import ValidationError

from ..models import TestScenario
from .capabilities import DELIVERY_CAPABILITIES, required_capabilities
from .validation import validate_scenario_definition

_EVENTS = {"CREATE": "USER_CREATED", "UPDATE": "PROFILE_UPDATED", "DELETE": "USER_DELETED"}
_EXPECTED_DELIVERY_STATE = {
    "HOLD_DELIVERY": {"pending"},
    "RELEASE_DELIVERY": {"held"},
    "DROP_DELIVERY": {"pending", "held"},
    "SET_FAILURE": {"pending"},
    "RESTORE_PROCESSING": {"failure_armed"},
    "DISPATCH": {"pending", "failure_armed"},
}
_NEXT_DELIVERY_STATE = {
    "HOLD_DELIVERY": "held",
    "RELEASE_DELIVERY": "pending",
    "DROP_DELIVERY": "dropped",
    "SET_FAILURE": "failure_armed",
    "RESTORE_PROCESSING": "pending",
}


@dataclass(frozen=True)
class ScenarioPlan:
    code: str
    status: str
    reason_code: str | None = None
    missing_capabilities: tuple[Capability, ...] = ()
    required_mode: str | None = None
    steps: tuple[dict, ...] = ()
    policy: dict | None = None


def plan_scenario(
    definition: dict, *, required_mode: str, target_mode: str, capabilities: CapabilitySet | None,
    variant: str | None = None,
) -> ScenarioPlan:
    """Build a symbolic plan without contacting the target."""
    validate_scenario_definition(definition)
    if required_mode not in TestScenario.Mode.values or target_mode not in TestScenario.Mode.values:
        raise ValidationError("Unknown scenario or target mode.")
    code = definition["code"]
    variants = definition.get("variants", {})
    if variants and variant is None:
        variant = "healthy" if "healthy" in variants else "faulty"
    if variant is not None and variant not in variants:
        raise ValidationError("Unknown scenario variant.")
    policy = definition.get("policy")
    selected_variant = variants.get(variant, {})
    steps = _plan_steps(definition["steps"], policy, selected_variant)
    if capabilities is None:
        return ScenarioPlan(code, "BLOCKED", "TARGET_CAPABILITIES_UNAVAILABLE")
    missing = tuple(sorted(required_capabilities(definition, required_mode) - capabilities.supported))
    mode_mismatch = target_mode != required_mode
    if missing or mode_mismatch:
        return ScenarioPlan(
            code, "SKIPPED", SKIPPED_UNSUPPORTED_CAPABILITY, missing, required_mode if mode_mismatch else None
        )
    return ScenarioPlan(code, "READY", steps=steps, policy=deepcopy(policy))


def _plan_steps(steps: list[dict], policy: dict | None, variant: dict) -> tuple[dict, ...]:
    aliases = {}
    deleted = set()
    deliveries = {}
    observed = set()
    rules = {rule["code"]: rule for rule in (policy or {}).get("rules", []) if rule["enabled"]}
    planned = []
    for index, source in enumerate(steps, start=1):
        step = deepcopy(source)
        action = step["action"]
        path = f"steps[{index - 1}]"
        if "alias" not in step and (action in DELIVERY_CAPABILITIES or action in {"OBSERVE", "WAIT_UNTIL"}):
            step["alias"] = next(iter(aliases))
        alias = step.get("alias")

        if action in _EVENTS:
            if alias in deleted:
                raise ValidationError(f"{path}.{action} requires an active alias.")
            if alias not in aliases:
                aliases[alias] = []
            aliases[alias].append(_EVENTS[action])
            if action == "DELETE":
                deleted.add(alias)
        if action in DELIVERY_CAPABILITIES:
            _plan_delivery(step, aliases[alias], deliveries, path)
        if action == "OBSERVE":
            components = set(step["components"])
            if policy is not None and components - set(policy["components"]):
                raise ValidationError(f"{path}.components includes a component outside the policy.")
            observed.update(components)
        if action == "EVALUATE":
            for code in step["rules"]:
                if code not in rules:
                    raise ValidationError(f"{path}.rules requires an enabled policy rule: {code}.")
                scope = rules[code].get("scope", policy["components"])
                if set(scope) - observed:
                    raise ValidationError(f"{path}.{code} requires prior observation steps for its scope.")
        if action in {"RESET", "CLEANUP"}:
            aliases.clear()
            deleted.clear()
            deliveries.clear()
            observed.clear()
        if variant.get("step") == index:
            step["fixture"] = variant["fixture"]
        planned.append(step)
    return tuple(planned)


def _plan_delivery(step: dict, events: list[str], deliveries: dict, path: str) -> None:
    version = step.get("entity_version")
    candidates = [
        number for number, event in enumerate(events, start=1)
        if event == step["event_type"] and (version is None or version == number)
    ]
    if len(candidates) != 1:
        raise ValidationError(f"{path} must select exactly one earlier event for alias {step['alias']}.")
    step["entity_version"] = candidates[0]
    original_key = step["alias"], step["consumer"], candidates[0], "original"
    key = (*original_key[:3], step.get("delivery", "original"))
    action = step["action"]
    state = deliveries.get(key, "pending")
    if key[-1] == "duplicate" and key not in deliveries:
        raise ValidationError(f"{path} requires an earlier DUPLICATE_DELIVERY.")
    allowed = _EXPECTED_DELIVERY_STATE.get(action)
    if allowed is not None and state not in allowed:
        raise ValidationError(f"{path}.{action} has no matching delivery in the required prior state.")
    if action == "DUPLICATE_DELIVERY":
        deliveries[(*original_key[:3], "duplicate")] = "pending"
    elif action == "DISPATCH":
        failure_expected = step.get("expected_state", "DELIVERED") == "FAILED"
        if failure_expected != (state == "failure_armed"):
            raise ValidationError(f"{path}.expected_state must match the temporary failure configuration.")
        deliveries[key] = "failure_armed" if failure_expected else "delivered"
    elif action in _NEXT_DELIVERY_STATE:
        deliveries[key] = _NEXT_DELIVERY_STATE[action]
