import re
from collections.abc import Mapping

import httpx

from ..clocks import elapsed_ms, monotonic_now_ns, utc_now
from ..errors import DataJourneyError, ErrorCode
from ..http import LocalHTTPClient
from ..schemas import (
    Availability,
    CorrelationId,
    DeliveryId,
    EntityId,
    EntityRef,
    EntityState,
    NormalizedObservation,
    RunId,
)
from .base import Capability, CapabilitySet, OperationReceipt
from .registry import AdapterConfig

_OPERATIONS = {
    "create": ("POST", Capability.CREATE),
    "read": ("GET", Capability.READ),
    "update": ("PATCH", Capability.UPDATE),
    "delete": ("DELETE", Capability.DELETE),
}


def json_object(response: httpx.Response) -> dict:
    try:
        value = response.json()
    except ValueError:
        raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Expected a JSON object.") from None
    if not isinstance(value, dict):
        raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Expected a JSON object.")
    return value


def normalize_capabilities(payload: dict) -> CapabilitySet:
    values = payload.get("capabilities")
    if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
        raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Expected a list of capability names.")
    names = {value.strip().upper() for value in values}
    return CapabilitySet(frozenset(capability for capability in Capability if capability.value in names))


class MappedHTTPAdapter:
    """Basic black-box adapter driven by paths and top-level JSON field names."""

    def __init__(
        self, config: AdapterConfig, client: LocalHTTPClient, *, request_mapping: Mapping[str, str] | None = None
    ):
        if config.auth_env_key:
            raise DataJourneyError(ErrorCode.UNSUPPORTED_CAPABILITY, "This adapter does not implement target credentials.")
        self._config = config
        self._client = client
        self._request_mapping = dict(request_mapping or {})

    def _request(self, method, path, *, payload=None, correlation_id=None, allow_absent=False):
        if not path.startswith("/") or path.startswith("//") or "{" in path or "}" in path:
            raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Invalid endpoint path.")
        response = self._client.request(
            method,
            self._config.base_url.rstrip("/") + path,
            headers={"X-Correlation-ID": correlation_id} if correlation_id else None,
            json=payload,
        )
        if not response.is_success and not (allow_absent and response.status_code == 404):
            raise DataJourneyError(ErrorCode.INVALID_RESPONSE, f"Target returned HTTP {response.status_code}.")
        return response

    def _available_operations(self) -> CapabilitySet:
        mapping = self._config.response_mapping
        operations = {
            capability for name, (_, capability) in _OPERATIONS.items()
            if name in self._config.endpoint_paths
        }
        if not mapping.get("entity_id"):
            operations.discard(Capability.CREATE)
        if not mapping.get("state"):
            operations.discard(Capability.READ)
        return CapabilitySet(frozenset(operations))

    def _operation(self, name, *, entity=None, payload=None, correlation_id=None):
        method, capability = _OPERATIONS[name]
        self._available_operations().require(capability)
        path = self._config.endpoint_paths[name]
        if entity is not None:
            if path.count("{") != 1:
                raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Entity endpoint requires one ID placeholder.")
            entity_id = entity.entity_id
            if not re.fullmatch(r"[A-Za-z0-9_-]+", entity_id):
                raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Entity ID is not a valid URL segment.")
            try:
                path = path.format(id=entity_id, entity_id=entity_id, member_id=entity_id)
            except (KeyError, ValueError):
                raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Invalid entity endpoint template.") from None
        return self._request(method, path, payload=payload, correlation_id=correlation_id, allow_absent=name == "read")

    def _request_payload(self, payload: Mapping[str, object]) -> dict[str, object]:
        mapped = {self._request_mapping.get(key, key): value for key, value in payload.items()}
        if len(mapped) != len(payload):
            raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Duplicate mapped request fields.")
        return mapped

    def _version(self, payload):
        field = self._config.response_mapping.get("entity_version")
        version = payload.get(field) if field else None
        if version is not None and (type(version) is not int or version < 0):
            raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Invalid entity version.")
        return version

    def create_entity(self, payload: Mapping[str, object], correlation_id: CorrelationId, *, run_id: RunId | None = None) -> EntityRef:
        data = json_object(self._operation("create", payload=self._request_payload(payload), correlation_id=correlation_id))
        entity_id = data.get(self._config.response_mapping["entity_id"])
        if not isinstance(entity_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", entity_id):
            raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Missing or invalid entity ID.")
        return EntityRef(EntityId(entity_id), self._version(data))

    def update_entity(self, entity: EntityRef, payload: Mapping[str, object], correlation_id: CorrelationId, *, run_id: RunId | None = None):
        response = self._operation("update", entity=entity, payload=self._request_payload(payload), correlation_id=correlation_id)
        version = None
        if "entity_version" in self._config.response_mapping and response.content:
            version = self._version(json_object(response))
        return OperationReceipt(EntityRef(entity.entity_id, version), response.status_code)

    def delete_entity(self, entity: EntityRef, correlation_id: CorrelationId, *, run_id: RunId | None = None):
        response = self._operation("delete", entity=entity, correlation_id=correlation_id)
        return OperationReceipt(EntityRef(entity.entity_id), response.status_code)

    def read_entity(self, entity: EntityRef, *, run_id: RunId) -> NormalizedObservation:
        start = monotonic_now_ns()
        response = self._operation("read", entity=entity)
        if response.status_code == 404:
            state, version = EntityState.ABSENT, None
        else:
            data = json_object(response)
            try:
                state = EntityState(data.get(self._config.response_mapping["state"]))
            except ValueError:
                raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Missing or invalid entity state.") from None
            version = self._version(data)
        return NormalizedObservation(
            run_id, entity.entity_id, "primary", utc_now(), elapsed_ms(start, monotonic_now_ns()),
            Availability.AVAILABLE, state, version,
        )

    def list_observable_components(self) -> tuple[str, ...]:
        return ("primary",) if Capability.READ in self._available_operations().supported else ()

    def observe_component(self, entity: EntityRef, component: str, *, run_id: RunId) -> NormalizedObservation:
        if component != "primary":
            CapabilitySet(frozenset()).require(Capability.COMPONENT_OBSERVATION)
        return self.read_entity(entity, run_id=run_id)

    def healthcheck(self) -> None:
        self._request("GET", self._config.endpoint_paths.get("health", "/health/"))

    def capabilities(self) -> CapabilitySet:
        available = self._available_operations()
        path = self._config.endpoint_paths.get("capabilities")
        if path is None:
            return available
        advertised = normalize_capabilities(json_object(self._request("GET", path)))
        return CapabilitySet(available.supported & advertised.supported)

    def reset_fixture(self, run_id: RunId):
        CapabilitySet(frozenset()).require(Capability.RESET)

    def inject_fault(self, run_id: RunId, capability: Capability, delivery_id: DeliveryId):
        CapabilitySet(frozenset()).require(capability)

    def read_event_trace(self, run_id: RunId):
        CapabilitySet(frozenset()).require(Capability.EVENT_TRACE)
