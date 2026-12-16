"""Generate G053/G059 metrics from actual terminal DataJourney TestRun records."""

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "platform"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

import django

django.setup()

from apps.evaluations.services.experiments import (
    build_rows,
    load_ground_truth,
    summarize_repetitions,
    write_results,
)
from apps.evidence.models import ReplayRequest
from apps.executions.models import ExecutionState, TestRun


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", action="append", default=[], help="Terminal TestRun UUID; repeat for each case.")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "docs" / "experiments")
    args = parser.parse_args()
    if not args.run_id:
        parser.error("At least one --run-id is required; never synthesize experiment rows.")
    runs = TestRun.objects.filter(pk__in=args.run_id, execution_state__in=(
        ExecutionState.COMPLETED, ExecutionState.ERROR, ExecutionState.CANCELLED,
    )).prefetch_related("steps", "observations", "rule_evaluations")
    found = {str(run.pk) for run in runs}
    missing = set(args.run_id) - found
    if missing:
        parser.error(f"Unknown or non-terminal run IDs: {', '.join(sorted(missing))}")
    runs = list(runs)
    rows = build_rows(runs, load_ground_truth(ROOT / "docs" / "experiments" / "ground_truth.json"))
    replays = ReplayRequest.objects.filter(source_run_id__in=found).select_related("new_run")
    repetitions = summarize_repetitions(runs, replays)
    write_results(rows, args.output_dir, repetitions=repetitions)
    print(
        f"Wrote {len(rows)} method rows for {len(found)} actual run IDs to {args.output_dir}; "
        f"replay completion rate: {repetitions['replay_completion_rate'] if repetitions['replay_completion_rate'] is not None else 'n/a'}"
    )


if __name__ == "__main__":
    main()
