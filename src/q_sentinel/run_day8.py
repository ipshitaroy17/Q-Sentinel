"""Run or resume the Day 8 Aer benchmark from the repository root."""

import argparse
import json
from pathlib import Path

from q_sentinel.benchmark import (
    BenchmarkConfig, Condition, build_summaries, default_config, run_benchmark, write_csv, write_json,
)
from q_sentinel.noise import NoiseConfig

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "outputs" / "day8"


def _read_config(path: Path) -> BenchmarkConfig:
    data = json.loads(path.read_text(encoding="utf-8"))
    data = data.get("configuration", data)  # Also accept a saved manifest.
    conditions = []
    for condition in data["conditions"]:
        settings = dict(condition)
        settings["noise"] = NoiseConfig(**settings.get("noise", {}))
        conditions.append(Condition(**settings))
    return BenchmarkConfig(data["root_seed"], tuple(conditions))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--smoke", action="store_true", help="Run a small test of all experiment paths.")
    modes.add_argument("--full", action="store_true", help="Run the default full experiment (also the default).")
    modes.add_argument("--config", type=Path, help="Run a custom configuration JSON or saved manifest.")
    parser.add_argument("--output", type=Path, help="Destination and resume checkpoint directory.")
    args = parser.parse_args()
    config = _read_config(args.config) if args.config else default_config(smoke=args.smoke)
    output = args.output or (OUTPUT_DIR / "smoke" if args.smoke else OUTPUT_DIR)

    def progress(condition: Condition, number: int, status: str) -> None:
        if number == condition.trials or status == "failed":
            print(f"{condition.name}: trial {number}/{condition.trials} {status}", flush=True)

    raw, audits = run_benchmark(config, output, progress=progress)
    summary, sample_summary = build_summaries(config, raw, audits)
    write_csv(output / "summary_statistics.csv", summary)
    write_csv(output / "sample_size_summary.csv", sample_summary)
    for group in ("interception", "noise", "combined", "performance"):
        write_csv(output / f"{group}_summary.csv", [row for row in summary if row["group"] == group])

    from q_sentinel.visualization import save_day8_figures

    figures = save_day8_figures(summary, sample_summary, raw, output)
    completed = sum(row["completed"] for row in summary)
    failed = sum(row["failed"] for row in summary)
    audit_failures = sum(row["failed"] for row in sample_summary)
    pending = sum(row["pending"] for row in summary)
    write_json(output / "day8_results.json", {
        "root_seed": config.root_seed,
        "rate_units": "fraction; runtime in seconds",
        "trial_counts": {"completed": completed, "failed": failed, "pending": pending},
        "paired_audit_counts": {
            name: sum(row[name] for row in sample_summary) for name in ("completed", "failed", "pending")
        },
        "conditions": summary,
        "sample_sizes": sample_summary,
        "figures": figures,
    })
    print(f"{completed} completed transmissions, {failed} failed, {pending} pending; "
          f"{len(audits)} paired evaluations ({audit_failures} failed).", flush=True)
    return int(bool(failed or pending or audit_failures))


if __name__ == "__main__":
    raise SystemExit(main())
