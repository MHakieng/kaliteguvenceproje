import httpx
import pytest
from common.adapters.base import Capability, CapabilitySet, FaultReceipt
from common.adapters.mapped import MappedHTTPAdapter
from common.adapters.registry import AdapterConfig, AdapterRegistry
from common.errors import DataJourneyError, ErrorCode
from common.http import LocalHTTPClient
from common.schemas import (
    Availability,
    CorrelationId,
    DeliveryId,
    EntityId,
    EntityRef,
    EntityState,
    RunId,
)

CONFIG = AdapterConfig(
    "http://127.0.0.1:8001",
    {"create": "/records/", "read": "/records/{id}/", "capabilities": "/features/"},
    {"entity_id": "record_key", "state": "condition", "entity_version": "revision"},
)


def test_mapped_adapter_normalizes_data_and_intersects_advertised_capabilities():
    def respond(request):
        if request.url.path == "/features/":
            return httpx.Response(200, json={"capabilities": ["create", " READ ", "EVENT_DROP", "unknown"]})
        if request.method == "POST":
            assert request.headers["X-Correlation-ID"] == "correlation"
            return httpx.Response(201, json={"record_key": "abc", "revision": 1})
        if request.url.path == "/records/abc/":
            return httpx.Response(200, json={"condition": "ACTIVE", "revision": 2, "internal": "unused"})
        return httpx.Response(404)

    with LocalHTTPClient(transport=httpx.MockTransport(respond)) as client:
        adapter = MappedHTTPAdapter(CONFIG, client)
        assert adapter.capabilities() == CapabilitySet(frozenset({Capability.CREATE, Capability.READ}))
        ref = adapter.create_entity({"name": "Synthetic"}, CorrelationId("correlation"))
        assert ref == EntityRef(EntityId("abc"), 1)
        observed = adapter.read_entity(ref, run_id=RunId("run"))
        assert (observed.state, observed.entity_version) == (EntityState.ACTIVE, 2)
        assert "internal" not in observed.as_payload()
        absent = adapter.read_entity(EntityRef(EntityId("missing")), run_id=RunId("run"))
        assert (absent.state, absent.availability) == (EntityState.ABSENT, Availability.AVAILABLE)


def test_registry_accepts_fake_fault_adapter_and_preserves_skip_reason():
    class FakeAdapter(MappedHTTPAdapter):
        def capabilities(self):
            return CapabilitySet(frozenset({Capability.READ, Capability.EVENT_DROP}))

        def inject_fault(self, run_id, capability, delivery_id):
            self.capabilities().require(capability)
            return FaultReceipt(delivery_id, capability)

    def respond(request):
        return httpx.Response(200, json={"condition": "DELETED", "revision": 3})

    with LocalHTTPClient(transport=httpx.MockTransport(respond)) as client:
        adapter = AdapterRegistry({"fake": FakeAdapter}).build("fake", CONFIG, client)
        entity = EntityRef(EntityId("abc"))
        assert adapter.read_entity(entity, run_id=RunId("run")).state == EntityState.DELETED
        delivery = DeliveryId("delivery")
        assert adapter.inject_fault(RunId("run"), Capability.EVENT_DROP, delivery).delivery_id == delivery
        with pytest.raises(DataJourneyError, match="SKIPPED_UNSUPPORTED_CAPABILITY") as error:
            adapter.inject_fault(RunId("run"), Capability.EVENT_HOLD, delivery)
        assert error.value.code == ErrorCode.UNSUPPORTED_CAPABILITY


@pytest.mark.parametrize(("failure", "code"), [
    (httpx.ReadTimeout("timeout"), ErrorCode.TIMEOUT),
    (httpx.ConnectError("connection"), ErrorCode.CONNECTION_ERROR),
    (None, ErrorCode.INVALID_RESPONSE),
])
def test_read_errors_remain_distinct_from_absence(failure, code):
    def respond(request):
        if failure:
            raise failure
        return httpx.Response(200, json=["unexpected"])

    with LocalHTTPClient(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(DataJourneyError) as error:
            MappedHTTPAdapter(CONFIG, client).read_entity(EntityRef(EntityId("abc")), run_id=RunId("run"))
        assert error.value.code == code
