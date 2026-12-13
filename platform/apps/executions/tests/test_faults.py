from types import SimpleNamespace

from apps.executions.models import FaultAction
from apps.executions.services.faults import execute_delivery, fault_record
from common.adapters.base import Capability, FaultReceipt
from common.schemas import DeliveryState, EntityRef


def test_fault_rejects_mismatched_acknowledgement():
    row = SimpleNamespace(
        run_id="run", event_id="event", delivery_id="delivery", entity_id="entity", entity_version=2,
        consumer="search", event_type="PROFILE_UPDATED", correlation_id="event-correlation",
    )

    class WrongAck:
        def read_event_trace(self, run_id):
            return [row]

        def inject_fault(self, run_id, capability, delivery_id):
            return FaultReceipt(delivery_id, Capability.EVENT_HOLD, "wrong-event", "search", DeliveryState.HELD)

    params = {"event_type": row.event_type, "consumer": row.consumer, "entity_version": row.entity_version}
    fault = fault_record("HOLD_DELIVERY", params, row.run_id, "step-correlation")
    result = execute_delivery(WrongAck(), "HOLD_DELIVERY", params, EntityRef(row.entity_id), fault, {})
    assert result == "INVALID_RESPONSE"
    assert fault.status == FaultAction.Status.FAILED and fault.ack_json == {}
