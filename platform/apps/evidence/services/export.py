"""Frozen, sanitized JSON and HTML representations of a completed run."""

from django.db import transaction
from django.template.loader import render_to_string

from apps.executions.models import ExecutionState, TestRun

from ..models import ReportSnapshot
from .redaction import redact_payload
from .timeline import build_timeline

_SCHEMA_VERSION = "1.0"
_TERMINAL_STATES = frozenset({ExecutionState.COMPLETED, ExecutionState.ERROR, ExecutionState.CANCELLED})


class ReportNotReady(ValueError):
    """Raised when a run has not reached a terminal execution state."""


def create_report_snapshot(run_id) -> ReportSnapshot:
    """Return the immutable report snapshot, creating it from existing records once."""

    with transaction.atomic():
        run = TestRun.objects.select_for_update().get(pk=run_id)
        existing = ReportSnapshot.objects.select_for_update().filter(run=run).first()
        if existing is not None:
            return existing
        if run.execution_state not in _TERMINAL_STATES:
            raise ReportNotReady("A report requires a terminal run.")
        summary = redact_payload(_summary(run))
        return ReportSnapshot.objects.create(run=run, schema_version=_SCHEMA_VERSION, summary_json=summary)


def render_report_html(snapshot: ReportSnapshot) -> str:
    """Render only the stored snapshot; no run outcome or oracle is recalculated."""

    return render_to_string("evidence/report.html", {"report": snapshot.summary_json})


def _summary(run: TestRun) -> dict:
    evaluations = []
    for evaluation in run.rule_evaluations.prefetch_related("violations").order_by("rule_code"):
        evaluations.append({
            "rule_code": evaluation.rule_code,
            "status": evaluation.status,
            "reason_code": evaluation.reason_code,
            "confidence": evaluation.confidence,
            "decided_at": evaluation.decided_at.isoformat(),
            "expected": evaluation.expected_json,
            "observed": evaluation.observed_json,
            "evidence_refs": evaluation.evidence_refs,
            "violations": [
                {
                    "violation_code": violation.violation_code,
                    "component": violation.component,
                    "entity_ref": violation.entity_ref,
                    "first_observed_at": violation.first_observed_at.isoformat() if violation.first_observed_at else None,
                    "last_observed_at": violation.last_observed_at.isoformat() if violation.last_observed_at else None,
                    "description": violation.description,
                    "evidence_refs": violation.evidence_refs,
                }
                for violation in evaluation.violations.all()
            ],
        })
    return {
        "schema_version": _SCHEMA_VERSION,
        "report_type": "DataJourneyRunReport",
        "run": {
            "id": str(run.pk),
            "created_at": run.created_at.isoformat(),
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            "execution_state": run.execution_state,
            "test_outcome": run.test_outcome,
            "terminal_reason": run.terminal_reason,
            "cleanup_state": run.cleanup_state,
            "cleanup_result": run.cleanup_result,
        },
        "frozen_configuration": {
            "policy_snapshot": run.policy_snapshot,
            "scenario_snapshot": run.scenario_snapshot,
            "target_snapshot": run.target_snapshot,
            "target_capability_snapshot": run.target_capability_snapshot,
            "requested_seed": run.requested_seed,
            "variant": run.variant,
        },
        "rule_evaluations": evaluations,
        "timeline": build_timeline(run),
        "evidence": [
            {
                "kind": artifact.kind,
                "uri": artifact.relative_path,
                "sha256": artifact.sha256,
                "created_at": artifact.created_at.isoformat(),
                "redacted": artifact.redacted,
            }
            for artifact in run.evidence_artifacts.order_by("kind", "sha256")
        ],
    }
