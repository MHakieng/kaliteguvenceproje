"""Run-scoped, observational timeline view model."""

from collections.abc import Iterable

from apps.evaluations.models import RuleEvaluation

from ..models import EvidenceArtifact

_PRIORITY = {
    "EVENT_CREATED": 10,
    "DELIVERY_HELD": 20,
    "EVENT_DISPATCHED": 30,
    "DELIVERY_RELEASED": 40,
    "EVENT_PROCESSED": 50,
    "OBSERVED": 60,
    "ORACLE_VERDICT": 70,
}


def build_timeline(run) -> dict:
    """Return evidence-backed chronology without making a causal assertion."""

    artifact_refs = _artifact_refs(run.evidence_artifacts.all())
    entries = []
    for trace in run.event_traces.all():
        fields = _trace_fields(trace)
        _append(entries, "EVENT_CREATED", trace.created_at, fields, artifact_refs.get(("event_trace", trace.delivery_id)))
        _append(entries, "EVENT_DISPATCHED", trace.dispatched_at, fields, artifact_refs.get(("event_trace", trace.delivery_id)))
        _append(entries, "EVENT_PROCESSED", trace.processed_at, fields, artifact_refs.get(("event_trace", trace.delivery_id)))
    for fault in run.fault_actions.all():
        action = fault.request_json.get("action")
        kind = {
            "HOLD_DELIVERY": "DELIVERY_HELD",
            "RELEASE_DELIVERY": "DELIVERY_RELEASED",
            "RESTORE_PROCESSING": "DELIVERY_RELEASED",
        }.get(action, "FAULT_APPLIED")
        _append(
            entries, kind, fault.applied_at,
            {"fault_action_id": fault.pk, "action": action, "fault_kind": fault.fault_kind,
             "delivery_id": fault.request_json.get("delivery_id"), "status": fault.status},
            artifact_refs.get(("fault_action", fault.pk)),
        )
    for observation in run.observations.all():
        _append(
            entries, "OBSERVED", observation.observed_at,
            {"observation_id": observation.pk, "entity_ref": observation.entity_ref, "component": observation.component,
             "elapsed_ms": observation.elapsed_ms, "availability": observation.availability, "state": observation.state,
             "entity_version": observation.entity_version},
            artifact_refs.get(("observation", observation.pk)),
        )
    conclusions = []
    for evaluation in run.rule_evaluations.prefetch_related("violations").all():
        classification = _classification(evaluation)
        _append(
            entries, "ORACLE_VERDICT", evaluation.decided_at,
            {"evaluation_id": evaluation.pk, "rule_code": evaluation.rule_code, "status": evaluation.status,
             "reason_code": evaluation.reason_code, "classification": classification},
            artifact_refs.get(("rule_evaluation", evaluation.pk)),
        )
        conclusions.append({
            "evaluation_id": evaluation.pk, "rule_code": evaluation.rule_code, "status": evaluation.status,
            "reason_code": evaluation.reason_code, "classification": classification,
            "evidence_uri": artifact_refs.get(("rule_evaluation", evaluation.pk)),
            "claim": _claim(evaluation, classification),
        })
    entries.sort(key=lambda item: (item["at_utc"], _PRIORITY.get(item["kind"], 99), item["source_id"]))
    for entry in entries:
        entry.pop("source_id")
    return {
        "run_id": str(run.pk),
        "execution_state": run.execution_state,
        "test_outcome": run.test_outcome,
        "causality": "OBSERVATIONAL_ONLY",
        "entries": entries,
        "conclusions": conclusions,
    }


def _artifact_refs(artifacts: Iterable[EvidenceArtifact]) -> dict[tuple[str, int | str], str]:
    refs = {}
    for artifact in artifacts:
        payload = artifact.payload_json or {}
        if not isinstance(payload, dict):
            continue
        source = payload.get("source")
        key = payload.get({
            "event_trace": "delivery_id", "observation": "observation_id", "fault_action": "fault_action_id",
            "rule_evaluation": "evaluation_id",
        }.get(source, ""))
        if isinstance(source, str) and isinstance(key, (int, str)):
            refs[(source, key)] = artifact.relative_path
    return refs


def _append(entries, kind: str, timestamp, fields: dict, evidence_uri: str | None):
    if timestamp is None:
        return
    entries.append({
        "kind": kind,
        "at_utc": timestamp.isoformat(),
        "source_id": str(next(iter(fields.values()), "")),
        "evidence_uri": evidence_uri,
        "details": fields,
    })


def _trace_fields(trace) -> dict:
    return {
        "event_id": trace.event_id, "delivery_id": trace.delivery_id, "correlation_id": trace.correlation_id,
        "entity_ref": trace.entity_ref, "event_type": trace.event_type, "entity_version": trace.entity_version,
        "consumer": trace.consumer, "delivery_status": trace.delivery_status,
    }


def _classification(evaluation: RuleEvaluation) -> str:
    if evaluation.confidence == RuleEvaluation.Confidence.CONFIRMED_VIOLATION:
        return "CONFIRMED_VIOLATION"
    if evaluation.confidence == RuleEvaluation.Confidence.SUPPORTED:
        return "SUPPORTED_HYPOTHESIS"
    return "UNKNOWN_CAUSE"


def _claim(evaluation: RuleEvaluation, classification: str) -> str:
    if classification == "CONFIRMED_VIOLATION":
        return "Policy violation is confirmed by recorded rule evidence; root cause is not inferred."
    if classification == "SUPPORTED_HYPOTHESIS":
        return "Observed rule result is supported by recorded evidence; it is not a root-cause assertion."
    return "Recorded evidence is insufficient for a cause claim."
