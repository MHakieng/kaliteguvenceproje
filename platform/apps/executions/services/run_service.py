from uuid import UUID

from common.api_errors import ScenarioCapabilitiesUnavailable, ScenarioCapabilityError
from django.core.exceptions import ValidationError as DomainValidationError
from django.db import transaction
from django.db.models import F, Q
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404

from apps.policies.models import PolicyRevision
from apps.scenarios.models import TestScenario
from apps.scenarios.services.planning import plan_scenario
from apps.targets.connection import current_target_capabilities
from apps.targets.models import TestTarget
from apps.targets.validators import (
    canonical_base_url,
    validate_endpoint_paths,
    validate_response_mapping,
)

from ..models import CleanupState, RunStep, TestRun
from .recovery import TargetCleanupBlocked

_DEFAULT_TIMEOUT_BUDGET_MS = 60_000


@transaction.atomic
def queue_run(
    *, requested_by, target_id: UUID, scenario_code: str, policy_revision_id: int,
    variant: str | None = None, seed: int | None = None,
) -> TestRun:
    targets = TestTarget.objects.filter(pk=target_id, owner=requested_by)
    # Acquire the SQLite write lock before reading the configuration to be frozen.
    targets.update(name=F("name"))
    target = get_object_or_404(targets)
    if not target.enabled:
        raise ValidationError({"target_id": "Target is disabled."})
    scenario = get_object_or_404(
        TestScenario.objects.filter(active_revision__isnull=False).select_related("active_revision"), code=scenario_code,
    )
    revision = get_object_or_404(PolicyRevision, pk=policy_revision_id, policy__created_by=requested_by, frozen=True)
    scenario_revision = scenario.active_revision
    definition = scenario_revision.definition_json
    variants = definition.get("variants", {})
    if variant == "faulty_stale_update" and variants.get("faulty", {}).get("fixture") == "stale_update_after_delete":
        variant = "faulty"
    if variant is None and variants:
        variant = "healthy" if "healthy" in variants else "faulty"

    try:
        base_url = canonical_base_url(target.base_url)
        validate_endpoint_paths(target.endpoint_paths)
        validate_response_mapping(target.response_mapping)
        target._meta.get_field("auth_env_key").run_validators(target.auth_env_key)
    except DomainValidationError as exc:
        raise ValidationError({"target_id": exc.messages}) from None

    if TestRun.objects.filter(cleanup_state=CleanupState.FAILED).filter(
        Q(target=target) | Q(target_snapshot__base_url=base_url)
    ).exists():
        raise TargetCleanupBlocked()
    capabilities = current_target_capabilities(target)
    if capabilities is None:
        raise ScenarioCapabilitiesUnavailable()
    try:
        plan = plan_scenario(
            definition | {"policy": revision.definition_json}, required_mode=scenario.required_mode,
            target_mode=target.mode, capabilities=capabilities, variant=variant,
        )
    except DomainValidationError as exc:
        raise ValidationError({"plan": exc.messages}) from None
    if plan.reason_code:
        raise ScenarioCapabilityError(plan)

    run = TestRun.objects.create(
        target=target, scenario_revision=scenario_revision, policy_revision=revision,
        requested_by=requested_by, mode=target.mode, environment_label=target.environment_label,
        variant=variant or "", requested_seed=seed, timeout_budget_ms=_DEFAULT_TIMEOUT_BUDGET_MS,
        target_snapshot={
            "base_url": base_url,
            "adapter_key": target.adapter_key,
            "endpoint_paths": target.endpoint_paths,
            "response_mapping": target.response_mapping,
            "auth_env_key": target.auth_env_key,
        },
        target_capability_snapshot={"capabilities": sorted(capabilities.supported)},
        policy_snapshot=revision.definition_json, scenario_snapshot=definition,
    )
    RunStep.objects.bulk_create([
        RunStep(run=run, index=index, action=step["action"], input_snapshot={
            key: value for key, value in step.items() if key != "action"
        })
        for index, step in enumerate(plan.steps)
    ])
    return run
