"""Persist run-scoped, redacted evidence from existing execution records."""

import json
from datetime import datetime
from hashlib import sha256
from typing import Any

from common.schemas import DeliveryState
from django.db import transaction
from django.utils import timezone

from apps.evaluations.models import RuleEvaluation
from apps.executions.models import TestRun

from ..models import EventTrace, EvidenceArtifact
from .redaction import redact_payload


def collect_run_evidence(run_id, *, event_trace: list[dict[str, Any]] | None = None) -> dict[str, int]:
    """Create idempotent evidence records using one run's persisted data only."""

    with transaction.atomic():
        run = TestRun.objects.select_for_update().get(pk=run_id)
        traces = event_trace if event_trace is not None else (run.cleanup_result or {}).get("event_trace", [])
        event_count = _collect_event_traces(run, traces)
        artifacts = 0
        for step in run.steps.order_by("index", "pk"):
            artifacts += _store_artifact(run, EvidenceArtifact.Kind.REQUEST_META, {
                "source": "run_step_input", "step_id": step.pk, "index": step.index,
                "action": step.action, "input": step.input_snapshot,
            })
            artifacts += _store_artifact(run, EvidenceArtifact.Kind.RESPONSE_META, {
                "source": "run_step_output", "step_id": step.pk, "index": step.index,
                "action": step.action, "status": step.status, "error_code": step.error_code,
                "output": step.output_snapshot,
            })
        for observation in run.observations.order_by("pk"):
            artifacts += _store_artifact(run, EvidenceArtifact.Kind.OBSERVATION, {
                "source": "observation", "observation_id": observation.pk, "entity_ref": observation.entity_ref,
                "component": observation.component, "observed_at": observation.observed_at.isoformat(),
                "elapsed_ms": observation.elapsed_ms, "availability": observation.availability,
                "state": observation.state, "entity_version": observation.entity_version,
                "digest": observation.digest, "raw_evidence_ref": observation.raw_evidence_ref,
            })
        for fault in run.fault_actions.order_by("pk"):
            artifacts += _store_artifact(run, EvidenceArtifact.Kind.FAULT_ACK, {
                "source": "fault_action", "fault_action_id": fault.pk, "fault_kind": fault.fault_kind,
                "target_component": fault.target_component, "status": fault.status,
                "request": fault.request_json, "ack": fault.ack_json,
            })
        for evaluation in run.rule_evaluations.prefetch_related("violations").order_by("pk"):
            artifacts += _store_evaluation_artifact(run, evaluation)
        for trace in run.event_traces.order_by("pk"):
            artifacts += _store_artifact(run, EvidenceArtifact.Kind.EVENT_TRACE, _trace_payload(trace))
        return {"event_traces": event_count, "artifacts_created": artifacts}


def _collect_event_traces(run, values) -> int:
    if not isinstance(values, list):
        return 0
    collected = 0
    for value in values:
        if not isinstance(value, dict) or value.get("run_id") != str(run.pk):
            continue
        try:
            status = DeliveryState(value["delivery_status"])
            delivery_id = _text(value["delivery_id"])
            defaults = {
                "event_id": _text(value["event_id"]),
                "correlation_id": _text(value["correlation_id"]),
                "entity_ref": _text(value["entity_id"]),
                "event_type": _text(value["event_type"]),
                "entity_version": _positive_int_or_none(value.get("entity_version")),
                "consumer": _text(value["consumer"]),
                "created_at": _timestamp(value["created_at"]),
                "dispatched_at": _timestamp(value.get("dispatched_at"), nullable=True),
                "processed_at": _timestamp(value.get("processed_at"), nullable=True),
                "delivery_status": status.value,
            }
        except (KeyError, TypeError, ValueError):
            continue
        EventTrace.objects.update_or_create(run=run, delivery_id=delivery_id, defaults=defaults)
        collected += 1
    return collected


def _store_evaluation_artifact(run, evaluation: RuleEvaluation) -> int:
    violations = [
        {"code": row.violation_code, "component": row.component, "entity_ref": row.entity_ref,
         "evidence_refs": row.evidence_refs}
        for row in evaluation.violations.all()
    ]
    return _store_artifact(run, EvidenceArtifact.Kind.RESPONSE_META, {
        "source": "rule_evaluation", "evaluation_id": evaluation.pk, "rule_code": evaluation.rule_code,
        "status": evaluation.status, "reason_code": evaluation.reason_code, "confidence": evaluation.confidence,
        "expected": evaluation.expected_json, "observed": evaluation.observed_json,
        "evidence_refs": evaluation.evidence_refs, "violations": violations,
    })


def _store_artifact(run, kind: str, payload: dict[str, Any]) -> int:
    sanitized = redact_payload(payload)
    canonical = json.dumps(sanitized, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    digest = sha256(canonical.encode("utf-8")).hexdigest()
    _, created = EvidenceArtifact.objects.get_or_create(
        run=run,
        kind=kind,
        sha256=digest,
        defaults={
            "relative_path": f"runs/{run.pk}/evidence/{kind.lower()}/{digest}.json",
            "payload_json": json.loads(canonical),
            "redacted": sanitized != payload,
        },
    )
    return int(created)


def _trace_payload(trace: EventTrace) -> dict[str, Any]:
    return {
        "source": "event_trace", "event_id": trace.event_id, "delivery_id": trace.delivery_id,
        "correlation_id": trace.correlation_id, "entity_ref": trace.entity_ref, "event_type": trace.event_type,
        "entity_version": trace.entity_version, "consumer": trace.consumer,
        "created_at": trace.created_at.isoformat(),
        "dispatched_at": trace.dispatched_at.isoformat() if trace.dispatched_at else None,
        "processed_at": trace.processed_at.isoformat() if trace.processed_at else None,
        "delivery_status": trace.delivery_status,
    }


def _text(value: Any) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("Expected non-empty string.")
    return value


def _positive_int_or_none(value: Any) -> int | None:
    if value is None:
        return None
    if type(value) is not int or value < 1:
        raise ValueError("Expected positive integer or null.")
    return value


def _timestamp(value: Any, *, nullable=False) -> datetime | None:
    if value is None and nullable:
        return None
    if not isinstance(value, str):
        raise TypeError("Expected timestamp string.")
    parsed = datetime.fromisoformat(value)
    if timezone.is_naive(parsed):
        raise ValueError("Expected aware timestamp.")
    return parsed
