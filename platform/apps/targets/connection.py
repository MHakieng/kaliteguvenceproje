from common.adapters.base import CapabilitySet
from common.adapters.mapped import MappedHTTPAdapter, normalize_capabilities
from common.adapters.reference import ReferenceAdapter
from common.adapters.registry import AdapterConfig, AdapterRegistry
from common.adapters.secondary import build_secondary_adapter
from common.clocks import utc_now
from common.errors import DataJourneyError
from common.http import LocalHTTPClient
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import TargetCapabilitySnapshot, TestTarget
from .validators import (
    canonical_base_url,
    validate_endpoint_paths,
    validate_response_mapping,
)

registry = AdapterRegistry({
    "mapped-http": MappedHTTPAdapter,
    "reference": ReferenceAdapter,
    "secondary": build_secondary_adapter,
})


def check_target(target: TestTarget) -> dict | None:
    capabilities = []
    error = None
    try:
        validate_endpoint_paths(target.endpoint_paths)
        validate_response_mapping(target.response_mapping)
        config = AdapterConfig(
            canonical_base_url(target.base_url), target.endpoint_paths, target.response_mapping, target.auth_env_key
        )
        with LocalHTTPClient() as client:
            adapter = registry.build(target.adapter_key, config, client)
            adapter.healthcheck()
            capabilities = sorted(adapter.capabilities().supported)
    except ValidationError:
        error = "INVALID_TARGET_CONFIGURATION"
    except DataJourneyError as exc:
        error = exc.code.value

    health = TestTarget.Health.UNHEALTHY if error else TestTarget.Health.HEALTHY
    with transaction.atomic():
        if not TestTarget.objects.filter(pk=target.pk, updated_at=target.updated_at, enabled=True).update(
            last_health_status=health, last_health_at=utc_now()
        ):
            return None
        TargetCapabilitySnapshot.objects.create(
            target=target,
            capabilities_json={"capabilities": capabilities},
            source=(
                TargetCapabilitySnapshot.Source.DISCOVERED if target.adapter_key == "reference"
                else TargetCapabilitySnapshot.Source.MIXED if "capabilities" in target.endpoint_paths
                else TargetCapabilitySnapshot.Source.MANUAL
            ),
            is_valid=error is None,
            validation_message=error or "",
        )
    return {"status": health, "capabilities": capabilities, "error_code": error}

def current_target_capabilities(target: TestTarget) -> CapabilitySet | None:
    if not target.enabled or target.last_health_status != TestTarget.Health.HEALTHY or not target.last_health_at:
        return None
    snapshot = target.capability_snapshots.filter(
        captured_at__gte=target.last_health_at, is_valid=True,
    ).order_by("-captured_at", "-id").first()
    if snapshot is None or not isinstance(snapshot.capabilities_json, dict):
        return None
    try:
        return normalize_capabilities(snapshot.capabilities_json)
    except DataJourneyError:
        return None
