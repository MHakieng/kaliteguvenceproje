from dataclasses import asdict, dataclass, field

from common.clocks import elapsed_ms, monotonic_now_ns, utc_now
from common.errors import DataJourneyError, ErrorCode
from common.schemas import (
    Availability,
    CorrelationId,
    EntityRef,
    EntityState,
    NormalizedObservation,
    RunId,
)

from apps.scenarios.services.capabilities import DELIVERY_CAPABILITIES

from ..models import FaultAction
from .faults import DISPATCH_VARIANTS
from .observation import capture_observations

_SUPPORTED = {"RESET", "CREATE", "READ", "UPDATE", "DELETE", "OBSERVE", "WAIT_UNTIL", "CLEANUP"}


@dataclass
class StepResult:
    output: dict = field(default_factory=dict)
    observations: list[NormalizedObservation] = field(default_factory=list)
    error_code: str = ""
    fault_action: FaultAction | None = None


def unsupported_reason(action: str, params: dict) -> str:
    if action == "EVALUATE":
        rules = params.get("rules")
        if not isinstance(rules, list) or not rules or any(not isinstance(rule, str) for rule in rules):
            return "INVALID_EVALUATION_RULES"
        return ""
    if action in DELIVERY_CAPABILITIES:
        fixture = params.get("fixture")
        if fixture is not None and (
            action != "DISPATCH" or fixture not in DISPATCH_VARIANTS
        ):
            return "STEP_NOT_IMPLEMENTED"
        return ""
    if action == "OBSERVE" and params.get("fixture") == "observation_connection_failure":
        return ""
    if action not in _SUPPORTED or "fixture" in params:
        return "STEP_NOT_IMPLEMENTED"
    return ""


def execute_step(
    adapter, action: str, params: dict, aliases: dict[str, EntityRef],
    run_id: RunId, correlation_id: CorrelationId, *, instrumented: bool, run_started_ns: int, deadline: int,
) -> StepResult:
    if action == "RESET":
        reset = adapter.reset_fixture(run_id)
        aliases.clear()
        return StepResult({"removed": dict(reset.removed)})
    alias = params["alias"]
    if action == "CREATE":
        entity = adapter.create_entity(params.get("profile", {}), correlation_id, run_id=run_id)
        aliases[alias] = entity
        return StepResult({"entity_ref": asdict(entity)})

    entity = aliases[alias]
    if action in {"READ", "OBSERVE"}:
        components = ("primary",) if action == "READ" else params["components"]
        if params.get("fixture") == "observation_connection_failure":
            observations = [
                NormalizedObservation(
                    run_id, entity.entity_id, component, utc_now(),
                    elapsed_ms(run_started_ns, monotonic_now_ns()), Availability.UNAVAILABLE, EntityState.UNKNOWN,
                )
                for component in components
            ]
            return StepResult(
                {"observations": len(observations), "fixture": "observation_connection_failure"},
                observations,
            )
        observations, error = capture_observations(
            adapter, entity, components, run_id, read=action == "READ" or not instrumented,
            run_started_ns=run_started_ns, deadline=deadline,
        )
        return StepResult({"observations": len(observations)}, observations, error)
    if action == "UPDATE":
        receipt = adapter.update_entity(entity, params["profile"], correlation_id, run_id=run_id)
    elif action == "DELETE":
        receipt = adapter.delete_entity(entity, correlation_id, run_id=run_id)
    else:
        raise DataJourneyError(ErrorCode.UNSUPPORTED_CAPABILITY, "Unsupported execution step.")
    aliases[alias] = receipt.entity_ref
    return StepResult({"entity_ref": asdict(receipt.entity_ref), "status_code": receipt.status_code})
