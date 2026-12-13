from common.adapters.base import Capability
from django.core.exceptions import ValidationError

COMPONENTS = ("primary", "cache", "search")
RULE_TIMING = {
    "DELETE_PROPAGATION": "deadline_ms",
    "NO_RESURRECTION": "observation_window_ms",
    "NO_STALE_OVERWRITE": None,
    "CONVERGENCE_DEADLINE": "deadline_ms",
    "RECOVERY_CONSISTENCY": "deadline_ms",
}
DELETION_SEMANTICS = "TOMBSTONE_PRIMARY_AND_NO_ACTIVE_PROJECTIONS"

_REQUIRED_FIELDS = {"schema_version", "domain", "components", "rules"}
_TIMING_FIELDS = {"deadline_ms", "observation_window_ms", "timeout_ms"}
_RULE_FIELDS = {"code", "enabled", "scope", "required_capabilities", "params"} | _TIMING_FIELDS
_CAPABILITIES = frozenset(capability.value for capability in Capability)


def _validate_choices(value, choices, path, *, allow_empty=False):
    if (
        not isinstance(value, list)
        or (not value and not allow_empty)
        or any(not isinstance(item, str) or item not in choices for item in value)
        or len(value) != len(set(value))
    ):
        raise ValidationError(f"{path} must be a list of distinct supported values.")


def _validate_timings(values, path):
    for name in _TIMING_FIELDS & values.keys():
        if type(values[name]) is not int or values[name] < 0:
            raise ValidationError(f"{path}.{name} must be a non-negative integer in milliseconds.")


def validate_policy_definition(definition):
    if not isinstance(definition, dict) or not _REQUIRED_FIELDS <= definition.keys():
        raise ValidationError("Policy definition requires schema_version, domain, components and rules.")
    if definition.keys() - (_REQUIRED_FIELDS | {"deletion_semantics"}):
        raise ValidationError("Unknown policy definition field.")
    if definition["schema_version"] != "1.0" or definition["domain"] != "USER_PROFILE":
        raise ValidationError("Expected schema_version 1.0 and domain USER_PROFILE.")
    if definition.get("deletion_semantics", DELETION_SEMANTICS) != DELETION_SEMANTICS:
        raise ValidationError("Unsupported deletion_semantics.")

    components = definition["components"]
    _validate_choices(components, COMPONENTS, "components")
    rules = definition["rules"]
    if not isinstance(rules, list) or not rules:
        raise ValidationError("rules must contain at least one rule.")
    seen = set()
    for index, rule in enumerate(rules):
        path = f"rules[{index}]"
        if not isinstance(rule, dict) or rule.keys() - _RULE_FIELDS:
            raise ValidationError(f"{path} must be an object with supported rule fields.")
        code = rule.get("code")
        if not isinstance(code, str) or code not in RULE_TIMING or code in seen:
            raise ValidationError(f"{path}.code must be a unique supported rule code.")
        seen.add(code)
        if type(rule.get("enabled")) is not bool:
            raise ValidationError(f"{path}.enabled must be a boolean.")
        if "scope" in rule:
            _validate_choices(rule["scope"], components, f"{path}.scope")
        if "required_capabilities" in rule:
            _validate_choices(
                rule["required_capabilities"], _CAPABILITIES, f"{path}.required_capabilities", allow_empty=True
            )

        _validate_timings(rule, path)
        params = rule.get("params", {})
        if not isinstance(params, dict) or params.keys() - _TIMING_FIELDS:
            raise ValidationError(f"{path}.params must be an object with supported timing fields.")
        _validate_timings(params, f"{path}.params")
        if _TIMING_FIELDS & rule.keys() & params.keys():
            raise ValidationError(f"{path} repeats a timing field in params.")
        timing = RULE_TIMING[code]
        if rule["enabled"] and timing and timing not in rule and timing not in params:
            raise ValidationError(f"{path}.{timing} is required for enabled rules.")
