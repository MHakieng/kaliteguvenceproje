from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from ..errors import DataJourneyError, ErrorCode
from ..schemas import (
    CorrelationId,
    DeliveryId,
    DeliveryState,
    EntityRef,
    EventId,
    EventTraceRecord,
    NormalizedObservation,
    RunId,
)


class Capability(StrEnum):
    CREATE = "CREATE"
    READ = "READ"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    RESET = "RESET"
    COMPONENT_OBSERVATION = "COMPONENT_OBSERVATION"
    EVENT_TRACE = "EVENT_TRACE"
    EVENT_HOLD = "EVENT_HOLD"
    EVENT_RELEASE = "EVENT_RELEASE"
    EVENT_DROP = "EVENT_DROP"
    EVENT_DUPLICATE = "EVENT_DUPLICATE"
    EVENT_REORDER = "EVENT_REORDER"
    TEMPORARY_FAILURE = "TEMPORARY_FAILURE"
    RESTORE = "RESTORE"


SKIPPED_UNSUPPORTED_CAPABILITY = "SKIPPED_UNSUPPORTED_CAPABILITY"


@dataclass(frozen=True)
class CapabilitySet:
    supported: frozenset[Capability]

    def require(self, capability: Capability) -> None:
        if capability not in self.supported:
            raise DataJourneyError(
                ErrorCode.UNSUPPORTED_CAPABILITY, f"{SKIPPED_UNSUPPORTED_CAPABILITY}: {capability.value}"
            )


@dataclass(frozen=True)
class OperationReceipt:
    entity_ref: EntityRef
    status_code: int


@dataclass(frozen=True)
class ResetResult:
    run_id: RunId
    removed: Mapping[str, int]


@dataclass(frozen=True)
class FaultReceipt:
    delivery_id: DeliveryId
    capability: Capability
    event_id: EventId | None = None
    consumer: str | None = None
    state: DeliveryState | None = None
    correlation_id: CorrelationId | None = None


class TargetAdapter(Protocol):
    def create_entity(self, payload: Mapping[str, object], correlation_id: CorrelationId, *, run_id: RunId | None = None) -> EntityRef: ...
    def update_entity(
        self, entity: EntityRef, payload: Mapping[str, object], correlation_id: CorrelationId, *, run_id: RunId | None = None
    ) -> OperationReceipt: ...
    def delete_entity(self, entity: EntityRef, correlation_id: CorrelationId, *, run_id: RunId | None = None) -> OperationReceipt: ...
    def read_entity(self, entity: EntityRef, *, run_id: RunId) -> NormalizedObservation: ...
    def list_observable_components(self) -> tuple[str, ...]: ...
    def observe_component(self, entity: EntityRef, component: str, *, run_id: RunId) -> NormalizedObservation: ...
    def healthcheck(self) -> None: ...
    def capabilities(self) -> CapabilitySet: ...
    def reset_fixture(self, run_id: RunId) -> ResetResult: ...
    def inject_fault(self, run_id: RunId, capability: Capability, delivery_id: DeliveryId) -> FaultReceipt: ...
    def read_event_trace(self, run_id: RunId) -> Sequence[EventTraceRecord]: ...
