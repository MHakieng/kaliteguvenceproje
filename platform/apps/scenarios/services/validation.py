import re

from common.adapters.base import Capability
from django.core.exceptions import ValidationError

from apps.policies.services.validation import (
    COMPONENTS,
    RULE_TIMING,
    validate_policy_definition,
)

from ..models import SCENARIO_CODES

_CAPABILITIES = frozenset(capability.value for capability in Capability)
_EVENTS = {"USER_CREATED", "PROFILE_UPDATED", "USER_DELETED"}
_CONSUMERS = {"cache", "search"}
_CONDITIONS = {"PROJECTIONS_CONVERGED", "SEARCH_DELETED", "CACHE_DELETED", "ENTITY_ABSENT"}
_PROFILE_FIELDS = {"display_name", "email_fake"}
_ALIAS = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
_DELIVERY_ACTIONS = {
    "HOLD_DELIVERY", "RELEASE_DELIVERY", "DROP_DELIVERY", "DUPLICATE_DELIVERY", "SET_FAILURE", "RESTORE_PROCESSING", "DISPATCH",
}
_ACTION_FIELDS = {
    "RESET": ((), ()),
    "CREATE": (("alias",), ("profile",)),
    "READ": (("alias",), ()),
    "UPDATE": (("alias", "profile"), ()),
    "DELETE": (("alias",), ()),
    "OBSERVE": (("components",), ("alias", "window_ms", "poll_interval_ms")),
    "WAIT_UNTIL": (("condition",), ("alias", "timeout_ms", "poll_interval_ms")),
    "EVALUATE": (("rules",), ()),
    "CLEANUP": ((), ()),
}
_ACTION_FIELDS.update(dict.fromkeys(_DELIVERY_ACTIONS, (("event_type", "consumer"), ("alias", "entity_version"))))
_ACTION_FIELDS["RELEASE_DELIVERY"] = (("event_type", "consumer"), ("alias", "entity_version", "hold_ms"))
_ACTION_FIELDS["DISPATCH"] = (("event_type", "consumer"), ("alias", "entity_version", "delivery", "expected_state"))
_VARIANT_ACTIONS = {
    "stale_update_after_delete": {"RELEASE_DELIVERY", "DISPATCH"},
    "ignore_version_on_update": {"RELEASE_DELIVERY", "DISPATCH"},
    "non_idempotent_duplicate": {"DUPLICATE_DELIVERY"},
    "observation_connection_failure": {"OBSERVE"},
}
_INTEGER_FIELDS = {"entity_version": 1, "hold_ms": 0, "window_ms": 0, "timeout_ms": 0, "poll_interval_ms": 1}


def _choice_list(value, choices, path, *, allow_empty=False):
    if (
        not isinstance(value, list)
        or (not value and not allow_empty)
        or any(not isinstance(item, str) or item not in choices for item in value)
        or len(value) != len(set(value))
    ):
        raise ValidationError(f"{path} must be a list of distinct supported values.")


def _choice(step, field, choices, path):
    value = step[field]
    if not isinstance(value, str) or value not in choices:
        raise ValidationError(f"{path}.{field} has an unsupported value.")


def validate_scenario_definition(definition):
    if not isinstance(definition, dict) or definition.keys() - {"code", "requires", "steps", "policy", "variants"}:
        raise ValidationError("Scenario definition must be an object with code, requires and steps fields.")
    if definition.get("code") not in SCENARIO_CODES:
        raise ValidationError("Scenario code must be T01 through T16.")
    _choice_list(definition.get("requires", []), _CAPABILITIES, "requires", allow_empty=True)
    steps = definition.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValidationError("steps must be a non-empty list.")
    if "policy" in definition:
        validate_policy_definition(definition["policy"])
    aliases = set()
    for index, step in enumerate(steps):
        path = f"steps[{index}]"
        action = step.get("action") if isinstance(step, dict) else None
        if not isinstance(action, str) or action not in _ACTION_FIELDS:
            raise ValidationError(f"{path}.action is missing or unsupported.")
        required, optional = _ACTION_FIELDS[action]
        for field in required:
            if field not in step:
                raise ValidationError(f"{path}.{field} is required for {action}.")
        if step.keys() - {"action", *required, *optional}:
            raise ValidationError(f"{path} contains unsupported arguments for {action}.")

        if "alias" in step:
            alias = step["alias"]
            if not isinstance(alias, str) or not _ALIAS.fullmatch(alias):
                raise ValidationError(f"{path}.alias must be a simple identifier.")
            if action == "CREATE":
                if alias in aliases:
                    raise ValidationError(f"{path}.alias is already defined.")
                aliases.add(alias)
            elif alias not in aliases:
                raise ValidationError(f"{path}.alias must refer to an earlier CREATE.")
        elif len(aliases) != 1 and (action in _DELIVERY_ACTIONS or action in {"OBSERVE", "WAIT_UNTIL"}):
            raise ValidationError(f"{path}.alias is required unless exactly one entity is in scope.")

        if "profile" in step:
            profile = step["profile"]
            if (
                not isinstance(profile, dict) or not profile or profile.keys() - _PROFILE_FIELDS
                or any(not isinstance(value, str) or not value.strip() for value in profile.values())
            ):
                raise ValidationError(f"{path}.profile must contain supported non-empty text fields.")
        if action in _DELIVERY_ACTIONS:
            _choice(step, "event_type", _EVENTS, path)
            _choice(step, "consumer", _CONSUMERS, path)
        if action == "DISPATCH":
            if "delivery" in step:
                _choice(step, "delivery", {"original", "duplicate"}, path)
            if "expected_state" in step:
                _choice(step, "expected_state", {"DELIVERED", "FAILED"}, path)
        if action == "OBSERVE":
            _choice_list(step["components"], COMPONENTS, f"{path}.components")
        if action == "EVALUATE":
            _choice_list(step["rules"], RULE_TIMING, f"{path}.rules")
        if action == "WAIT_UNTIL":
            _choice(step, "condition", _CONDITIONS, path)
        for field, minimum in _INTEGER_FIELDS.items():
            if field in step and (type(step[field]) is not int or not minimum <= step[field] <= 2**63 - 1):
                raise ValidationError(f"{path}.{field} must be an integer >= {minimum}.")
        if action in {"RESET", "CLEANUP"}:
            aliases.clear()

    if "variants" in definition:
        variants = definition["variants"]
        if not isinstance(variants, dict) or not variants or variants.keys() - {"healthy", "faulty"}:
            raise ValidationError("variants must define healthy or faulty configurations.")
        for name, variant in variants.items():
            if name == "healthy" and variant == {}:
                continue
            if name != "faulty" or not isinstance(variant, dict) or variant.keys() != {"fixture", "step"}:
                raise ValidationError(f"variants.{name} has unsupported fields.")
            fixture, step = variant["fixture"], variant["step"]
            if (
                not isinstance(fixture, str) or fixture not in _VARIANT_ACTIONS
                or type(step) is not int or not 1 <= step <= len(steps)
                or steps[step - 1]["action"] not in _VARIANT_ACTIONS[fixture]
            ):
                raise ValidationError(f"variants.{name} must refer to a compatible fixture and step.")
