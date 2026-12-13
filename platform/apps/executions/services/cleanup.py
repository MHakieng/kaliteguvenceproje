from dataclasses import asdict
from time import sleep

from common.adapters.registry import AdapterConfig
from common.clocks import deadline_ns, monotonic_now_ns
from common.errors import DataJourneyError, ErrorCode
from common.http import LocalHTTPClient
from common.schemas import (
    Availability,
    CorrelationId,
    EntityId,
    EntityRef,
    EntityState,
    RunId,
)
from django.db import transaction

from apps.targets.connection import registry
from apps.targets.models import TestTarget

from ..models import CleanupState, TestRun
from .scheduler import renew_lease

_RETRYABLE = {ErrorCode.TIMEOUT, ErrorCode.CONNECTION_ERROR}


def _idempotent_call(operation, heartbeat):
    if not heartbeat():
        raise DataJourneyError(ErrorCode.TIMEOUT, "Cleanup lease lost.")
    try:
        return operation()
    except DataJourneyError as exc:
        if exc.code not in _RETRYABLE:
            raise
    sleep(0.05)
    if not heartbeat():
        raise DataJourneyError(ErrorCode.TIMEOUT, "Cleanup lease lost.")
    return operation()


def _is_absent(observation):
    return observation.availability == Availability.AVAILABLE and observation.state == EntityState.ABSENT


def _cleanup_member(adapter, entity, run_id, heartbeat):
    def read():
        return adapter.read_entity(entity, run_id=run_id)
    observed = _idempotent_call(read, heartbeat)
    if _is_absent(observed):
        return True
    if observed.availability != Availability.AVAILABLE or observed.state != EntityState.ACTIVE or not heartbeat():
        return False
    try:
        adapter.delete_entity(entity, CorrelationId(f"{run_id}:cleanup:{entity.entity_id}"), run_id=run_id)
    except DataJourneyError as exc:
        if exc.code not in _RETRYABLE:
            raise
        # An uncertain DELETE is verified by GET, never repeated.
    return _is_absent(_idempotent_call(read, heartbeat))


def cleanup_run(run, worker_id):
    created = list(run.steps.filter(action="CREATE", started_at__isnull=False).values_list("output_snapshot", flat=True))
    if not created:
        return CleanupState.SKIPPED, {"reason": "NO_CREATE_ATTEMPT"}
    ids = {(output.get("entity_ref") or {}).get("entity_id") for output in created}
    unconfirmed = None in ids
    pending = {entity_id for entity_id in ids if entity_id is not None}
    run_id = RunId(str(run.pk))

    def heartbeat():
        return renew_lease(run.pk, worker_id)

    evidence = {}
    try:
        snapshot = run.target_snapshot
        config = AdapterConfig(
            snapshot["base_url"], snapshot["endpoint_paths"], snapshot["response_mapping"], snapshot["auth_env_key"],
        )
        with LocalHTTPClient(deadline=deadline_ns(monotonic_now_ns(), 20_000)) as client:
            adapter = registry.build(snapshot["adapter_key"], config, client)
            if run.mode == TestTarget.Mode.INSTRUMENTED:
                try:
                    trace = _idempotent_call(lambda: adapter.read_event_trace(run_id), heartbeat)
                    evidence["event_trace"] = [
                        asdict(row) | {
                            "created_at": row.created_at.isoformat(),
                            "dispatched_at": row.dispatched_at.isoformat() if row.dispatched_at else None,
                            "processed_at": row.processed_at.isoformat() if row.processed_at else None,
                        }
                        for row in trace
                    ]
                except DataJourneyError as exc:
                    evidence["event_trace_error"] = exc.code.value
                with transaction.atomic():
                    if not heartbeat():
                        return CleanupState.FAILED, {**evidence, "reason": "WORKER_LEASE_LOST"}
                    TestRun.objects.filter(pk=run.pk).update(cleanup_result=evidence)
                receipt = _idempotent_call(lambda: adapter.reset_fixture(run_id), heartbeat)
                return CleanupState.COMPLETED, {**evidence, "removed": dict(receipt.removed)}
            for entity_id in sorted(pending):
                try:
                    if _cleanup_member(adapter, EntityRef(EntityId(entity_id)), run_id, heartbeat):
                        pending.remove(entity_id)
                except DataJourneyError:
                    continue
    except DataJourneyError as exc:
        return CleanupState.FAILED, {
            **evidence, "reason": exc.code.value, "unresolved_entity_ids": sorted(pending), "unconfirmed_create": unconfirmed,
        }
    except (KeyError, ValueError, TypeError):
        return CleanupState.FAILED, {**evidence, "reason": "INVALID_TARGET_SNAPSHOT"}
    if pending or unconfirmed:
        return CleanupState.FAILED, {
            "reason": "CLEANUP_UNVERIFIED", "unresolved_entity_ids": sorted(pending), "unconfirmed_create": unconfirmed,
        }
    return CleanupState.COMPLETED, {"verified_absent": sorted(ids)}
