from common.adapters.base import SKIPPED_UNSUPPORTED_CAPABILITY
from common.errors import DataJourneyError, ErrorCode
from common.schemas import DeliveryState
from django.utils import timezone

from apps.scenarios.services.capabilities import DELIVERY_CAPABILITIES

from ..models import FaultAction

_KINDS = {
    "HOLD_DELIVERY": FaultAction.Kind.DELAY,
    "RELEASE_DELIVERY": FaultAction.Kind.DELAY,
    "DROP_DELIVERY": FaultAction.Kind.DROP,
    "DUPLICATE_DELIVERY": FaultAction.Kind.DUPLICATE,
    "DISPATCH": FaultAction.Kind.REORDER,
    "SET_FAILURE": FaultAction.Kind.TEMPORARY_FAILURE,
    "RESTORE_PROCESSING": FaultAction.Kind.TEMPORARY_FAILURE,
}
DISPATCH_VARIANTS = {"stale_update_after_delete", "ignore_version_on_update", "non_idempotent_duplicate"}
_EXPECTED_STATES = {
    "HOLD_DELIVERY": DeliveryState.HELD,
    "RELEASE_DELIVERY": DeliveryState.PENDING,
    "DROP_DELIVERY": DeliveryState.DROPPED,
    "DUPLICATE_DELIVERY": DeliveryState.PENDING,
    "SET_FAILURE": DeliveryState.PENDING,
    "RESTORE_PROCESSING": DeliveryState.PENDING,
}


def fault_record(action, params, run_id, correlation_id, *, skipped=False):
    return FaultAction(
        run_id=run_id, fault_kind=_KINDS[action], target_component=params.get("consumer", ""),
        request_json={"action": action, "run_id": run_id, "correlation_id": correlation_id},
        status=FaultAction.Status.SKIPPED if skipped else FaultAction.Status.PENDING,
    )


def execute_delivery(adapter, action, params, entity, fault, duplicates) -> str:
    run_id = fault.request_json["run_id"]
    consumer, event_type, version = params.get("consumer"), params.get("event_type"), params.get("entity_version")
    if (
        consumer not in ("cache", "search")
        or event_type not in ("USER_CREATED", "PROFILE_UPDATED", "USER_DELETED")
        or type(version) is not int or not 1 <= version <= 2**63 - 1
        or params.get("delivery", "original") not in ("original", "duplicate")
        or params.get("expected_state", "DELIVERED") not in ("DELIVERED", "FAILED")
    ):
        fault.status = FaultAction.Status.FAILED
        return "INVALID_DELIVERY_SELECTOR"

    key = entity.entity_id, event_type, version, consumer
    copies = duplicates.get(key, [])
    selected = params.get("delivery") == "duplicate"
    try:
        matches = [
            row for row in adapter.read_event_trace(run_id)
            if (row.entity_id, row.event_type, row.entity_version, row.consumer) == key and row.run_id == run_id
            and (row.delivery_id == copies[-1] if selected and copies else not selected and row.delivery_id not in copies)
        ]
        if len(matches) != 1:
            fault.status = FaultAction.Status.FAILED
            return "DELIVERY_REFERENCE_UNRESOLVED"
        row = matches[0]
        fault.request_json.update(event_id=row.event_id, delivery_id=row.delivery_id, entity_version=version)
        if action == "DISPATCH":
            variant = params.get("fixture")
            if variant:
                fault.request_json["variant"] = variant
            acknowledged = adapter.dispatch(run_id, [row.delivery_id], variant=variant)
            state = acknowledged.get(row.delivery_id)
            result_id = row.delivery_id
            expected_state = params.get("expected_state", DeliveryState.DELIVERED)
        else:
            receipt = adapter.inject_fault(run_id, DELIVERY_CAPABILITIES[action], row.delivery_id)
            result_id, state = receipt.delivery_id, receipt.state
            if (
                receipt.event_id != row.event_id or receipt.consumer != consumer
                or receipt.correlation_id != row.correlation_id or receipt.capability != DELIVERY_CAPABILITIES[action]
                or (result_id != row.delivery_id) != (action == "DUPLICATE_DELIVERY")
                or result_id in copies
            ):
                raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Fault acknowledgement does not match delivery.")
            expected_state = _EXPECTED_STATES[action]
    except DataJourneyError as exc:
        skipped = exc.code == ErrorCode.UNSUPPORTED_CAPABILITY
        fault.status = FaultAction.Status.SKIPPED if skipped else FaultAction.Status.FAILED
        return SKIPPED_UNSUPPORTED_CAPABILITY if skipped else exc.code.value

    if state is not None:
        fault.ack_json = {
            "run_id": run_id, "event_id": row.event_id, "delivery_id": result_id,
            "correlation_id": row.correlation_id, "consumer": consumer, "state": state,
        }
        fault.applied_at = timezone.now()
    if state != expected_state:
        fault.status = FaultAction.Status.FAILED
        return "DELIVERY_STATE_MISMATCH"
    if action == "DUPLICATE_DELIVERY":
        duplicates.setdefault(key, []).append(result_id)
    if action in ("RELEASE_DELIVERY", "RESTORE_PROCESSING"):
        fault.status = FaultAction.Status.RELEASED
        fault.released_at = fault.applied_at
    elif state == DeliveryState.FAILED:
        fault.status = FaultAction.Status.FAILED  # Expected consumer failure, confirmed by dispatch.
    else:
        fault.status = FaultAction.Status.APPLIED
    return ""
