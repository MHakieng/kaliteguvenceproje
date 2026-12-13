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

_SUPPORTED = {"RESET", "CREATE", "READ", "UPDATE", "DELETE", "OBSERVE"}
_TRANSPORT_ERRORS = {ErrorCode.CONNECTION_ERROR, ErrorCode.TIMEOUT, ErrorCode.OBSERVATION_UNAVAILABLE}


@dataclass
class StepResult:
    output: dict = field(default_factory=dict)
    observations: list[NormalizedObservation] = field(default_factory=list)
    error_code: str = ""
    fault_action: FaultAction | None = None


def unsupported_reason(action: str, params: dict) -> str:
    if action == "EVALUATE":
        # G036 connects policy evaluation here.
        return "EVALUATION_NOT_IMPLEMENTED"
    if action in DELIVERY_CAPABILITIES:
        fixture = params.get("fixture")
        if params.get("hold_ms") or fixture is not None and (
            action != "DISPATCH" or fixture not in DISPATCH_VARIANTS
        ):
            return "STEP_NOT_IMPLEMENTED"
        return ""
    if action not in _SUPPORTED or "fixture" in params or params.get("window_ms"):
        return "STEP_NOT_IMPLEMENTED"
    return ""


def _observe(adapter, action, entity, params, run_id, instrumented) -> StepResult:
    result = StepResult()
    components = ("primary",) if action == "READ" else params["components"]
    for component in components:
        start = monotonic_now_ns()
        try:
            if action == "READ" or not instrumented and component == "primary":
                observed = adapter.read_entity(entity, run_id=run_id)
            else:
                observed = adapter.observe_component(entity, component, run_id=run_id)
        except DataJourneyError as exc:
            result.error_code = exc.code.value
            if exc.code not in _TRANSPORT_ERRORS:
                break
            observed = NormalizedObservation(
                run_id, entity.entity_id, component, utc_now(), elapsed_ms(start, monotonic_now_ns()),
                Availability.UNAVAILABLE, EntityState.UNKNOWN,
            )
        result.observations.append(observed)
        if result.error_code:
            break
    result.output["observations"] = len(result.observations)
    return result


def execute_step(
    adapter, action: str, params: dict, aliases: dict[str, EntityRef],
    run_id: RunId, correlation_id: CorrelationId, *, instrumented: bool,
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
        return _observe(adapter, action, entity, params, run_id, instrumented)
    if action == "UPDATE":
        receipt = adapter.update_entity(entity, params["profile"], correlation_id, run_id=run_id)
    elif action == "DELETE":
        receipt = adapter.delete_entity(entity, correlation_id, run_id=run_id)
    else:
        raise DataJourneyError(ErrorCode.UNSUPPORTED_CAPABILITY, "Unsupported execution step.")
    aliases[alias] = receipt.entity_ref
    return StepResult({"entity_ref": asdict(receipt.entity_ref), "status_code": receipt.status_code})
