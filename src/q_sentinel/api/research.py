"""Read the approved Day 8 files without running any experiments."""

import csv
import json
from math import isfinite
from pathlib import Path

from .services import APIError

DATASETS = {
    "interception": "interception_summary.csv", "noise": "noise_summary.csv",
    "combined": "combined_summary.csv", "sample-size": "sample_size_summary.csv",
    "performance": "performance_summary.csv", "statistics": "summary_statistics.csv",
}
FIGURES = (
    "combined_mean_qber", "interception_abort_frequency", "interception_mean_qber",
    "noise_abort_frequency", "noise_mean_qber", "qber_distributions", "sample_size_abort_frequency",
    "sample_size_estimation_error", "transmission_bit_counts", "transmission_runtime",
)
ALLOWED = {*DATASETS.values(), "benchmark_config.json", "day8_results.json", "raw_trials.csv",
           "sample_size_trials.csv", *(f"{stem}.{ext}" for stem in FIGURES for ext in ("png", "svg"))}
AXES = {"interception": "interception", "noise": "gate_depolarizing", "combined": "interception",
        "sample-size": "requested_size", "performance": "signals", "statistics": "signals"}
COMMON_NUMBERS = ("completed", "abort_count", "abort_frequency", "mean_qber",
                  "mean_full_error_simulator_only", "threshold")
EXTRA_NUMBERS = {"interception": ("theoretical_error",), "sample-size": ("mean_absolute_error", "mean_remaining_bits"),
                 "performance": ("mean_seconds",)}


def malformed():
    return APIError(503, "EVIDENCE_INVALID", "Saved research data could not be read. Restore the original Day 8 files.")


def artifact(directory: Path, name: str) -> Path:
    if name not in ALLOWED:
        raise APIError(404, "ARTIFACT_UNKNOWN", "This research artifact is not available.")
    path = directory / name
    if path.resolve().parent != directory.resolve() or not path.is_file():
        raise APIError(404, "ARTIFACT_MISSING", "The saved research file is missing. Restore it from outputs/day8.")
    return path


def dataset(directory, name):
    if name not in DATASETS:
        raise APIError(404, "DATASET_UNKNOWN", "This benchmark dataset is not available.")
    filename = DATASETS[name]
    path = artifact(directory, filename)
    try:
        with path.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream, strict=True))
        fields = (AXES[name], *COMMON_NUMBERS, *EXTRA_NUMBERS.get(name, ()))
        if name == "sample-size":
            fields = tuple(field for field in fields if field != "threshold")
        optional = ("mean_qber_ci95_low", "mean_qber_ci95_high")
        if not rows:
            raise ValueError
        for row in rows:
            if None in row or any(not isfinite(float(row[field])) for field in fields):
                raise ValueError
            for field in optional:
                if row.get(field) not in ("", None) and not isfinite(float(row[field])):
                    raise ValueError
    except (OSError, ValueError, TypeError, KeyError, csv.Error):
        raise malformed() from None
    return {"source": f"outputs/day8/{filename}", "rows": rows}


def summary(directory, day9):
    path = artifact(directory, "day8_results.json")
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
        conditions = result["conditions"]
        if not isinstance(conditions, list) or not all(isinstance(row, dict) for row in conditions):
            raise ValueError
        for key in ("trial_counts", "paired_audit_counts"):
            if type(result[key]["completed"]) is not int or result[key]["completed"] < 0:
                raise ValueError
        # Reject nonstandard NaN / Infinity before the response serializer.
        json.dumps(result, allow_nan=False)
    except (OSError, ValueError, TypeError, KeyError):
        raise malformed() from None
    try:
        messages = json.loads(day9.read_text(encoding="utf-8"))["message_demos"]
        confirmed = sum(item["successful"] for item in messages)
    except (OSError, ValueError, KeyError, TypeError):
        confirmed = None
    return {
        "transmissions": result["trial_counts"], "paired_audits": result["paired_audit_counts"],
        "source": "outputs/day8/day8_results.json", "day9_round_trips": confirmed,
        "day9_tests": 235, "conditions": result["conditions"],
        "artifacts": [name for name in sorted(ALLOWED) if (directory / name).is_file()],
    }
