from common.adapters.base import Capability

from ..models import TestScenario

DELIVERY_CAPABILITIES = {
    "HOLD_DELIVERY": Capability.EVENT_HOLD,
    "RELEASE_DELIVERY": Capability.EVENT_RELEASE,
    "DROP_DELIVERY": Capability.EVENT_DROP,
    "DUPLICATE_DELIVERY": Capability.EVENT_DUPLICATE,
    "SET_FAILURE": Capability.TEMPORARY_FAILURE,
    "RESTORE_PROCESSING": Capability.RESTORE,
    "DISPATCH": Capability.EVENT_REORDER,
}
_ACTION_CAPABILITIES = {
    "RESET": Capability.RESET,
    "CREATE": Capability.CREATE,
    "READ": Capability.READ,
    "UPDATE": Capability.UPDATE,
    "DELETE": Capability.DELETE,
    **DELIVERY_CAPABILITIES,
}


def required_capabilities(definition: dict, required_mode: str) -> frozenset[Capability]:
    """Combine declared requirements with capabilities implied by the plan."""
    required = {Capability(value) for value in definition.get("requires", ())}
    policy = definition.get("policy", {})
    evaluated = set()
    for step in definition["steps"]:
        action = step["action"]
        capability = _ACTION_CAPABILITIES.get(action)
        if capability is not None:
            required.add(capability)
        if action == "CLEANUP":
            if required_mode == TestScenario.Mode.INSTRUMENTED:
                required.add(Capability.RESET)
            else:
                required.update((Capability.READ, Capability.DELETE))
        if action in DELIVERY_CAPABILITIES:
            required.add(Capability.EVENT_TRACE)
        if action in {"OBSERVE", "WAIT_UNTIL"}:
            if action == "WAIT_UNTIL":
                internal = step["condition"] != "ENTITY_ABSENT"
            else:
                internal = required_mode == TestScenario.Mode.INSTRUMENTED or any(
                    component != "primary" for component in step["components"]
                )
            required.add(Capability.COMPONENT_OBSERVATION if internal else Capability.READ)
        if action == "EVALUATE":
            evaluated.update(step["rules"])
    for rule in policy.get("rules", ()):
        if rule["enabled"] and rule["code"] in evaluated:
            required.update(Capability(value) for value in rule.get("required_capabilities", ()))
    return frozenset(required)
