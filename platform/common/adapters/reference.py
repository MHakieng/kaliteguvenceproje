import os
from collections.abc import Mapping, Sequence
from datetime import datetime
from urllib.parse import urlencode, urlsplit
from uuid import UUID

import httpx

from ..clocks import elapsed_ms, monotonic_now_ns, utc_now
from ..errors import DataJourneyError, ErrorCode
from ..http import LocalHTTPClient
from ..schemas import (
    Availability,
    CorrelationId,
    DeliveryId,
    DeliveryState,
    EntityId,
    EntityRef,
    EntityState,
    EventId,
    EventTraceRecord,
    NormalizedObservation,
    RunId,
)
from ..security.targets import local_target
from .base import Capability, CapabilitySet, FaultReceipt, OperationReceipt, ResetResult
from .mapped import json_object, normalize_capabilities
from .registry import AdapterConfig

_COMPONENTS = ("primary", "cache", "search")
_CRUD = frozenset({Capability.CREATE, Capability.READ, Capability.UPDATE, Capability.DELETE})
_TRANSITIONS = {
    Capability.EVENT_HOLD: "hold", Capability.EVENT_RELEASE: "release",
    Capability.EVENT_DROP: "drop", Capability.EVENT_DUPLICATE: "duplicate",
}


def _uuid(value: str | None) -> str:
    try:
        return str(UUID(value or ""))
    except ValueError:
        raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Expected a UUID identifier.") from None


def _invalid() -> DataJourneyError:
    return DataJourneyError(ErrorCode.INVALID_RESPONSE, "Invalid reference SUT response.")


class ReferenceAdapter:
    def __init__(self, config: AdapterConfig, client: LocalHTTPClient):
        port = int(os.environ.get("SUT_REFERENCE_PORT", "8001"))
        target = local_target(config.base_url, frozenset({port}))
        parts = urlsplit(target)
        if parts.path not in ("", "/") or parts.query:
            raise DataJourneyError(ErrorCode.TARGET_NOT_ALLOWED, "Expected a reference SUT origin.")
        self._origin = f"{parts.scheme}://{parts.netloc}"
        self._client = client
        self._token_key = config.auth_env_key or "SUT_REFERENCE_TEST_TOKEN"
        self._discovery: tuple[CapabilitySet, frozenset[str]] | None = None

    def _request(
        self, method: str, path: str, *, payload=None, headers=None, allow_absent: bool = False
    ) -> httpx.Response:
        response = self._client.request(method, self._origin + path, json=payload, headers=headers)
        if not response.is_success and not (allow_absent and response.status_code == 404):
            raise DataJourneyError(ErrorCode.INVALID_RESPONSE, f"Reference SUT returned HTTP {response.status_code}.")
        return response

    def _token(self) -> str:
        return os.environ.get(self._token_key, "").strip()

    def _control(self, method: str, path: str, *, payload=None) -> dict:
        token = self._token()
        if not token or any(not 33 <= ord(char) <= 126 for char in token):
            raise DataJourneyError(ErrorCode.UNSUPPORTED_CAPABILITY, "Reference SUT test token is unavailable.")
        response = self._client.request(
            method, self._origin + "/test-control/v1/" + path, json=payload, headers={"X-Test-Token": token},
        )
        if response.status_code in (401, 403) or (path == "capabilities/" and response.status_code == 404):
            self._discovery = None
            raise DataJourneyError(ErrorCode.UNSUPPORTED_CAPABILITY, "Reference SUT test control access denied.")
        if not response.is_success:
            raise DataJourneyError(ErrorCode.INVALID_RESPONSE, f"Reference test control returned HTTP {response.status_code}.")
        return json_object(response)

    def healthcheck(self) -> None:
        data = json_object(self._request("GET", "/health/"))
        if data.get("status") != "ok" or data.get("service") != "sut_reference":
            raise _invalid()

    def capabilities(self) -> CapabilitySet:
        if not self._token():
            self._discovery = None
            return CapabilitySet(_CRUD)
        data = self._control("GET", "capabilities/")
        capabilities = normalize_capabilities(data)
        variants = data.get("consumer_variants", [])
        if not isinstance(variants, list) or any(not isinstance(value, str) for value in variants):
            raise _invalid()
        self._discovery = capabilities, frozenset(variants)
        return capabilities

    def _require(self, capability: Capability) -> None:
        capabilities = self.capabilities() if self._discovery is None or not self._token() else self._discovery[0]
        capabilities.require(capability)

    def _profile(
        self, method: str, run_id: RunId | None, *, entity: EntityRef | None = None,
        correlation_id: CorrelationId | None = None, payload: Mapping[str, object] | None = None,
    ) -> httpx.Response:
        path = "/api/v1/profiles/"
        if entity is not None:
            path += _uuid(entity.entity_id) + "/"
        headers = {"X-Run-ID": _uuid(run_id)}
        if correlation_id is not None:
            headers["X-Correlation-ID"] = correlation_id
        return self._request(
            method, path, headers=headers, payload=dict(payload) if payload is not None else None,
            allow_absent=method == "GET",
        )

    def _entity(self, data: dict) -> EntityRef:
        entity_id, version = data.get("id"), data.get("entity_version")
        if not isinstance(entity_id, str) or type(version) is not int or version < 1:
            raise _invalid()
        return EntityRef(EntityId(_uuid(entity_id)), version)

    def create_entity(
        self, payload: Mapping[str, object], correlation_id: CorrelationId, *, run_id: RunId | None = None
    ) -> EntityRef:
        return self._entity(json_object(self._profile("POST", run_id, correlation_id=correlation_id, payload=payload)))

    def update_entity(
        self, entity: EntityRef, payload: Mapping[str, object], correlation_id: CorrelationId,
        *, run_id: RunId | None = None,
    ) -> OperationReceipt:
        response = self._profile("PATCH", run_id, entity=entity, correlation_id=correlation_id, payload=payload)
        return OperationReceipt(self._entity(json_object(response)), response.status_code)

    def delete_entity(
        self, entity: EntityRef, correlation_id: CorrelationId, *, run_id: RunId | None = None
    ) -> OperationReceipt:
        response = self._profile("DELETE", run_id, entity=entity, correlation_id=correlation_id)
        return OperationReceipt(self._entity(json_object(response)), response.status_code)

    def _observation(self, run_id, entity, component, start, data, state_key="state"):
        if not isinstance(data, dict):
            raise _invalid()
        try:
            version = data.get("entity_version")
            if version is not None and (type(version) is not int or version < 1):
                raise ValueError
            return NormalizedObservation(
                run_id, entity.entity_id, component, utc_now(), elapsed_ms(start, monotonic_now_ns()),
                Availability(data["availability"]), EntityState(data[state_key]), version,
            )
        except (KeyError, TypeError, ValueError):
            raise _invalid() from None

    def read_entity(self, entity: EntityRef, *, run_id: RunId) -> NormalizedObservation:
        start = monotonic_now_ns()
        response = self._profile("GET", run_id, entity=entity)
        data = {"lifecycle_state": "ABSENT"} if response.status_code == 404 else json_object(response)
        return self._observation(
            run_id, entity, "primary", start, data | {"availability": "AVAILABLE"}, "lifecycle_state"
        )

    def list_observable_components(self) -> tuple[str, ...]:
        capabilities = self._discovery[0] if self._discovery and self._token() else self.capabilities()
        return _COMPONENTS if Capability.COMPONENT_OBSERVATION in capabilities.supported else ("primary",)

    def observe_component(self, entity: EntityRef, component: str, *, run_id: RunId) -> NormalizedObservation:
        if component not in _COMPONENTS:
            raise DataJourneyError(ErrorCode.UNSUPPORTED_CAPABILITY, "Unknown reference projection.")
        self._require(Capability.COMPONENT_OBSERVATION)
        entity_id = _uuid(entity.entity_id)
        start = monotonic_now_ns()
        data = self._control("GET", f"state/{entity_id}/")
        components = data.get("components")
        if data.get("entity_id") != entity_id or not isinstance(components, dict):
            raise _invalid()
        return self._observation(run_id, entity, component, start, components.get(component))

    def reset_fixture(self, run_id: RunId) -> ResetResult:
        self._require(Capability.RESET)
        scope = _uuid(run_id)
        result = self._control("POST", "reset/", payload={"run_id": scope})
        removed = result.get("removed")
        if result.get("run_id") != scope or not isinstance(removed, dict) or any(
            type(value) is not int or value < 0 for value in removed.values()
        ):
            raise _invalid()
        return ResetResult(run_id, removed)

    def dispatch(
        self, run_id: RunId, delivery_ids: Sequence[DeliveryId], *, variant: str | None = None,
    ) -> dict[DeliveryId, DeliveryState]:
        self._require(Capability.EVENT_REORDER)
        payload = {"run_id": _uuid(run_id), "delivery_ids": [_uuid(value) for value in delivery_ids]}
        if variant is not None:
            if self._discovery is None or variant not in self._discovery[1]:
                raise DataJourneyError(ErrorCode.UNSUPPORTED_CAPABILITY, "Unsupported reference consumer variant.")
            payload["variant"] = variant
        data = self._control("POST", "dispatch/", payload=payload)
        try:
            if data["run_id"] != payload["run_id"]:
                raise ValueError
            results = {}
            for item in data["deliveries"]:
                delivery_id = DeliveryId(_uuid(item["delivery_id"]))
                if item["run_id"] != payload["run_id"] or delivery_id not in delivery_ids or delivery_id in results:
                    raise ValueError
                results[delivery_id] = DeliveryState(item["state"])
            return results
        except (KeyError, TypeError, ValueError):
            raise _invalid() from None

    def inject_fault(self, run_id: RunId, capability: Capability, delivery_id: DeliveryId) -> FaultReceipt:
        self._require(capability)
        scope, selected = _uuid(run_id), _uuid(delivery_id)
        if capability == Capability.EVENT_REORDER:
            self.dispatch(run_id, [delivery_id])
            return FaultReceipt(delivery_id, capability)
        payload = {"run_id": scope}
        if capability in _TRANSITIONS:
            path = f"deliveries/{selected}/{_TRANSITIONS[capability]}/"
        elif capability in (Capability.TEMPORARY_FAILURE, Capability.RESTORE):
            path = "faults/"
            payload.update(delivery_id=selected, action=capability.value)
        else:
            CapabilitySet(frozenset()).require(capability)
        data = self._control("POST", path, payload=payload)
        result = data.get("delivery_id")
        expected = data.get("source_delivery_id") if capability == Capability.EVENT_DUPLICATE else result
        if data.get("run_id") != scope or expected != selected or not isinstance(result, str):
            raise _invalid()
        try:
            return FaultReceipt(
                DeliveryId(_uuid(result)), capability, EventId(_uuid(data["event_id"])), data["consumer"],
                DeliveryState(data["state"]), CorrelationId(data["correlation_id"]),
            )
        except (KeyError, TypeError, ValueError):
            raise _invalid() from None

    def read_event_trace(
        self, run_id: RunId, *, correlation_id: CorrelationId | None = None,
    ) -> tuple[EventTraceRecord, ...]:
        self._require(Capability.EVENT_TRACE)
        query = {"run_id": _uuid(run_id)}
        if correlation_id is not None:
            query["correlation_id"] = correlation_id
        data = self._control("GET", "events/?" + urlencode(query))
        records = []
        try:
            if data["run_id"] != query["run_id"] or not isinstance(data["events"], list):
                raise ValueError
            for event in data["events"]:
                if event["run_id"] != query["run_id"]:
                    raise ValueError
                for delivery in event["deliveries"]:
                    records.append(EventTraceRecord(
                        run_id, EntityId(_uuid(event["entity_id"])), EventId(_uuid(event["event_id"])),
                        DeliveryId(_uuid(delivery["delivery_id"])), CorrelationId(event["correlation_id"]),
                        event["event_type"], delivery["consumer"], DeliveryState(delivery["state"]),
                        datetime.fromisoformat(event["created_at"]), event["entity_version"],
                        processed_at=datetime.fromisoformat(delivery["processed_at"]) if delivery["processed_at"] else None,
                    ))
        except (KeyError, TypeError, ValueError):
            raise _invalid() from None
        return tuple(records)
