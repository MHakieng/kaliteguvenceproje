"""Ground-truth comparison for completed DataJourney runs."""

import csv
import json
from collections import defaultdict
from pathlib import Path

from common.schemas import Availability, EntityState
from django.utils.timezone import localtime

METHODS = ("BASELINE_A", "BASELINE_B", "DATAJOURNEY")
CSV_FIELDS = (
    "run_id", "requested_seed", "attempt_no", "scenario_code", "variant", "method", "ground_truth_status", "method_status",
    "classification", "detection_ms", "run_duration_ms",
)


def load_ground_truth(path: Path) -> dict:
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)["scenarios"]


def build_rows(runs, ground_truth: dict) -> list[dict]:
    """Build three measurements per actual run without feeding labels to methods."""

    rows = []
    for run in runs:
        scenario = run.scenario_snapshot.get("code")
        variant = run.variant or "default"
        expected = _expected(ground_truth, scenario, variant)
        if expected is None:
            continue
        baseline_a, baseline_b = _baseline_statuses(run)
        evaluation = next(
            (item for item in run.rule_evaluations.all() if item.rule_code == expected["rule"]), None,
        )
        statuses = {
            "BASELINE_A": baseline_a,
            "BASELINE_B": baseline_b,
            "DATAJOURNEY": evaluation.status if evaluation else "INCONCLUSIVE",
        }
        detection = {
            "BASELINE_A": _observation_elapsed(run, first=True),
            "BASELINE_B": _observation_elapsed(run, first=False),
            "DATAJOURNEY": _evaluation_elapsed(run, evaluation),
        }
        for method in METHODS:
            rows.append({
                "run_id": str(run.pk), "requested_seed": run.requested_seed if run.requested_seed is not None else "",
                "attempt_no": run.attempt_no, "scenario_code": scenario, "variant": variant, "method": method,
                "ground_truth_status": expected["status"], "method_status": statuses[method],
                "classification": _classification(expected["status"], statuses[method]),
                "detection_ms": detection[method] if detection[method] is not None else "",
                "run_duration_ms": _run_duration(run) if _run_duration(run) is not None else "",
            })
    return rows


def summarize_repetitions(runs, replay_requests=()) -> dict:
    """Describe only supplied terminal runs and their recorded replay requests."""

    runs = tuple(runs)
    run_ids = {run.pk for run in runs}
    outcomes = defaultdict(int)
    case_counts = defaultdict(int)
    seeds = set()
    unseeded = 0
    for run in runs:
        outcomes[run.test_outcome or "NO_OUTCOME"] += 1
        case_counts[(run.scenario_snapshot.get("code", "UNKNOWN"), run.variant or "default")] += 1
        if run.requested_seed is None:
            unseeded += 1
        else:
            seeds.add(run.requested_seed)
    requests = tuple(replay_requests)
    selected_requests = [request for request in requests if request.source_run_id in run_ids]
    completed = [request for request in selected_requests if request.status == "COMPLETED"]
    terminal_replays = [
        request for request in completed if request.new_run_id in run_ids
    ]
    return {
        "run_count": len(runs),
        "distinct_run_ids": len(run_ids),
        "distinct_seed_count": len(seeds),
        "unseeded_runs": unseeded,
        "case_repetitions": {f"{code}:{variant}": count for (code, variant), count in sorted(case_counts.items())},
        "outcome_distribution": dict(sorted(outcomes.items())),
        "replay_requested": len(selected_requests),
        "replay_completed": len(completed),
        "replay_terminal_in_selection": len(terminal_replays),
        "replay_completion_rate": _rate(len(completed), len(selected_requests)),
    }


def write_results(rows: list[dict], output_dir: Path, *, repetitions: dict | None = None) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "results.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    metrics = summarize(rows)
    summary_path = output_dir / "summary.md"
    summary_path.write_text(_summary_markdown(rows, metrics, repetitions), encoding="utf-8")
    return metrics


def summarize(rows: list[dict]) -> dict:
    metrics = {}
    for method in METHODS:
        selected = [row for row in rows if row["method"] == method]
        counts = defaultdict(int)
        detection = []
        duration = []
        for row in selected:
            classification = row["classification"]
            if classification in {"TP", "TN", "FP", "FN"}:
                counts[classification] += 1
            else:
                counts["INCONCLUSIVE"] += 1
            if classification == "TP" and row["detection_ms"] != "":
                detection.append(int(row["detection_ms"]))
            if row["run_duration_ms"] != "":
                duration.append(int(row["run_duration_ms"]))
        metrics[method] = {
            "TP": counts["TP"], "FP": counts["FP"], "FN": counts["FN"], "TN": counts["TN"],
            "INCONCLUSIVE": counts["INCONCLUSIVE"], "mean_detection_ms": _mean(detection),
            "mean_run_duration_ms": _mean(duration),
        }
    return metrics


def _expected(ground_truth: dict, scenario: str | None, variant: str) -> dict | None:
    definition = ground_truth.get(scenario or "", {})
    expected = definition.get(variant) or definition.get("default")
    if not expected:
        return None
    return {"rule": expected["rule"], "status": expected["statuses"][-1]}


def _baseline_statuses(run) -> tuple[str, str]:
    observations = _post_delete_observations(run)
    if observations is None:
        return "SKIPPED", "SKIPPED"
    if not observations:
        return "INCONCLUSIVE", "INCONCLUSIVE"
    return _baseline_status(observations[0]), _baseline_status(observations[-1])


def _post_delete_observations(run):
    delete = next((step for step in run.steps.all() if step.action == "DELETE"), None)
    if delete is None:
        return None
    observations = list(run.observations.all())
    if delete.finished_at is not None:
        observations = [item for item in observations if item.observed_at >= delete.finished_at]
    return sorted(observations, key=lambda item: (item.elapsed_ms, item.observed_at, item.pk))


def _baseline_status(observation) -> str:
    if observation.availability != Availability.AVAILABLE:
        return "INCONCLUSIVE"
    if observation.state == EntityState.ACTIVE:
        return "FAIL"
    if observation.state in {EntityState.ABSENT, EntityState.DELETED}:
        return "PASS"
    return "INCONCLUSIVE"


def _observation_elapsed(run, *, first: bool) -> int | None:
    observations = _post_delete_observations(run)
    if not observations:
        return None
    observation = observations[0] if first else observations[-1]
    return observation.elapsed_ms


def _evaluation_elapsed(run, evaluation) -> int | None:
    if evaluation is None or run.started_at is None:
        return None
    return max(0, round((evaluation.decided_at - run.started_at).total_seconds() * 1000))


def _run_duration(run) -> int | None:
    if run.started_at is None or run.finished_at is None:
        return None
    return max(0, round((run.finished_at - run.started_at).total_seconds() * 1000))


def _classification(expected: str, actual: str) -> str:
    if expected == "FAIL":
        return "TP" if actual == "FAIL" else "FN" if actual == "PASS" else "INCONCLUSIVE"
    if expected == "PASS":
        return "FP" if actual == "FAIL" else "TN" if actual == "PASS" else "INCONCLUSIVE"
    return "INCONCLUSIVE"


def _mean(values: list[int]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def _rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def _summary_markdown(rows: list[dict], metrics: dict, repetitions: dict | None = None) -> str:
    lines = [
        "# DataJourney deney özeti", "",
        f"Üretim zamanı: {localtime().isoformat()}",
        f"Ölçülen satır sayısı: {len(rows)}", "",
        "INCONCLUSIVE ve SKIPPED sonuçları TP/FP/FN/TN sınıflarına zorlanmaz.", "",
        "| Yöntem | TP | FP | FN | TN | INCONCLUSIVE/SKIPPED | Ortalama tespit (ms) | Ortalama koşu (ms) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for method in METHODS:
        item = metrics[method]
        lines.append(
            f"| {method} | {item['TP']} | {item['FP']} | {item['FN']} | {item['TN']} | "
            f"{item['INCONCLUSIVE']} | {item['mean_detection_ms'] or '—'} | {item['mean_run_duration_ms'] or '—'} |"
        )
    if repetitions is not None:
        lines.extend([
            "", "## Tekrar ve replay", "",
            f"- Terminal run: {repetitions['run_count']} (ayrı UUID: {repetitions['distinct_run_ids']})",
            f"- Ayrı seed: {repetitions['distinct_seed_count']}; seed'siz run: {repetitions['unseeded_runs']}",
            f"- Sonuç dağılımı: {repetitions['outcome_distribution'] or 'yok'}",
            f"- Case tekrarları: {repetitions['case_repetitions'] or 'yok'}",
            (
                f"- Replay: istek={repetitions['replay_requested']}, tamamlanan={repetitions['replay_completed']}, "
                f"seçimde terminal={repetitions['replay_terminal_in_selection']}, oran={repetitions['replay_completion_rate'] if repetitions['replay_completion_rate'] is not None else '—'}"
            ),
            "- Bu oran yalnız seçilen gerçek run kayıtları ve kayıtlı replay istekleri içindir; eksik seed veya run dışı replay genellenmiş sonuç değildir.",
        ])
    return "\n".join(lines) + "\n"
