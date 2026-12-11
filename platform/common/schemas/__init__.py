from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import NewType

RunId = NewType("RunId", str)
EntityId = NewType("EntityId", str)
EventId = NewType("EventId", str)
DeliveryId = NewType("DeliveryId", str)
CorrelationId = NewType("CorrelationId", str)


class Availability(StrEnum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"


class EntityState(StrEnum):
    ACTIVE = "ACTIVE"
    DELETED = "DELETED"
    ABSENT = "ABSENT"
    UNKNOWN = "UNKNOWN"


class DeliveryState(StrEnum):
    PENDING = "PENDING"
    HELD = "HELD"
    DELIVERED = "DELIVERED"
    DROPPED = "DROPPED"
    FAILED = "FAILED"


class VerdictStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    PENDING = "PENDING"
    INCONCLUSIVE = "INCONCLUSIVE"
    SKIPPED = "SKIPPED"


@dataclass(frozen=True)
class EntityRef:
    entity_id: EntityId
    entity_version: int | None = None


@dataclass(frozen=True)
class NormalizedObservation:
    run_id: RunId
    entity_id: EntityId
    component: str
    observed_at_utc: datetime
    elapsed_ms: int
    availability: Availability
    state: EntityState
    entity_version: int | None = None
    payload_digest: str | None = None
    raw_evidence_ref: str | None = None

    def __post_init__(self):
        if self.observed_at_utc.utcoffset() != timedelta(0):
            raise ValueError("observed_at_utc must be an aware UTC timestamp")
        if self.elapsed_ms < 0:
            raise ValueError("elapsed_ms must be non-negative")
        if self.availability == Availability.UNAVAILABLE and self.state != EntityState.UNKNOWN:
            raise ValueError("An unavailable observation must have UNKNOWN state")

    def as_payload(self) -> dict:
        payload = asdict(self)
        payload["observed_at_utc"] = self.observed_at_utc.isoformat()
        return payload


@dataclass(frozen=True)
class EventTraceRecord:
    run_id: RunId
    entity_id: EntityId
    event_id: EventId
    delivery_id: DeliveryId
    correlation_id: CorrelationId
    event_type: str
    consumer: str
    delivery_status: DeliveryState
    created_at: datetime
    entity_version: int | None = None
    dispatched_at: datetime | None = None
    processed_at: datetime | None = None


@dataclass(frozen=True)
class RuleVerdict:
    rule_code: str
    status: VerdictStatus
    reason_code: str
    evidence_refs: tuple[str, ...] = ()
