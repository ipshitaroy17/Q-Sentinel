"""Small benchmark fixtures, including a real Aer smoke path."""

import csv
import json
from types import SimpleNamespace

import pytest

from q_sentinel.benchmark import (
    BenchmarkConfig, Condition, build_summaries, default_config, resample, run_benchmark,
    summarize, trial_plan, wilson_interval, write_csv, write_json,
)
from q_sentinel.noise import NoiseConfig


def test_default_plan_contains_requested_sizes_and_trial_counts():
    config = default_config()
    assert len(list(trial_plan(config))) == 305
    assert sum(c.trials * len(c.resample_sizes) for c in config.conditions) == 100
    assert {c.signals for c in config.conditions if c.group == "performance"} == {
        128, 256, 512, 1024, 2048,
    }


@pytest.mark.parametrize("changes", [
    {"trials": 0}, {"signals": True}, {"interception": -0.1}, {"threshold": float("nan")},
    {"verification_fraction": float("inf")}, {"resample_sizes": (8, 8)}, {"resample_sizes": (0,)},
    {"name": ""}, {"group": ""},
])
def test_invalid_conditions(changes):
    settings = {"name": "test", "group": "test", "signals": 16, "trials": 2}
    with pytest.raises((ValueError, TypeError)):
        Condition(**(settings | changes))


def test_duplicate_condition_names_rejected():
    c = Condition("A", "interception", 32, 1)
    with pytest.raises(ValueError, match="unique"):
        BenchmarkConfig(1, (c, c))


def test_plan_seeds_are_reproducible_and_distinct():
    config = default_config()
    plan = list(trial_plan(config))
    assert plan == list(trial_plan(config))
    seeds = [item for _, _, seed, audits in plan for item in (seed, *audits)]
    assert len(seeds) == len(set(seeds)) == 405


def test_summary_separates_missing_qber_from_decision_denominator():
    rows = [
        {"status": "completed", "sample_qber": 0.10, "decision": "BELOW_THRESHOLD"},
        {"status": "completed", "sample_qber": 0.20, "decision": "ABORT"},
        {"status": "completed", "sample_qber": 0.30, "decision": "ABORT"},
        {"status": "completed", "sample_qber": None, "decision": "INCONCLUSIVE"},
        {"status": "failed", "error_message": "synthetic error"},
    ]
    row = summarize(rows, planned=6)
    assert (row["completed"], row["failed"], row["pending"], row["qber_observations"]) == (4, 1, 1, 3)
    assert row["mean_qber"] == pytest.approx(.2)
    assert row["median_qber"] == .2
    assert row["sample_sd_qber"] == pytest.approx(.1)
    assert row["min_qber"] == .1 and row["max_qber"] == .3
    assert row["mean_qber_ci95_low"] == 0
    assert row["mean_qber_ci95_high"] == pytest.approx(.4484138)
    assert row["abort_frequency"] == .5
    assert row["below_threshold_frequency"] == row["inconclusive_frequency"] == .25


def test_confidence_intervals_for_zero_variance_and_small_samples():
    observation = {"status": "completed", "sample_qber": 0, "decision": "BELOW_THRESHOLD"}
    empty = summarize([], 1)
    single = summarize([observation], 1)
    repeated = summarize([observation, observation], 2)
    assert single["sample_sd_qber"] is single["mean_qber_ci95_low"] is None
    assert empty["abort_frequency"] is empty["abort_wilson95_high"] is None
    assert repeated["sample_sd_qber"] == repeated["mean_qber_ci95_high"] == 0
    assert wilson_interval(0, 20) == pytest.approx((0.0, .16112516))
    assert wilson_interval(20, 20) == pytest.approx((.83887484, 1.0))


def test_reaudit_preserves_requested_size_when_sifted_bits_are_insufficient():
    session = SimpleNamespace(sifting=SimpleNamespace(retained_bit_count=8),
                              simulator_full_sifted_mismatch_rate=.25)
    result = resample(session, 8, 101, .11)
    assert result["requested_size"] == result["remaining_bits"] == 8
    assert result["sample_size"] == 0
    assert result["decision"] == "INCONCLUSIVE"
    assert result["sample_qber"] is result["absolute_error"] is None


def test_csv_and_json_export_missing_values(tmp_path):
    rows = [{"a": 1}, {"a": 2, "b": None}, {"a": 3, "b": "observed"}]
    write_json(tmp_path / "data.json", rows)
    write_csv(tmp_path / "data.csv", rows)
    assert json.loads((tmp_path / "data.json").read_text(encoding="utf-8")) == rows
    with (tmp_path / "data.csv").open(newline="", encoding="utf-8") as stream:
        assert list(csv.DictReader(stream)) == [
            {"a": "1", "b": ""}, {"a": "2", "b": ""}, {"a": "3", "b": "observed"},
        ]


def test_interrupt_resume_aer_and_reproduce_measurement_metrics(tmp_path):
    config = BenchmarkConfig(78, (Condition(
        "small", "combined", 32, 2, interception=1, noise=NoiseConfig(.02, .02),
        resample_sizes=(4, 35),
    ),))
    checkpoint = tmp_path / "checkpoint"

    def interrupt(*args):
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        run_benchmark(config, checkpoint, progress=interrupt)
    journal = checkpoint / "trial_checkpoint.jsonl"
    first_line = journal.read_bytes()
    assert first_line.count(b"\n") == 1
    with journal.open("ab") as stream:
        stream.write(b'{"trial":')
    resumed, audits = run_benchmark(config, checkpoint)
    replay, replay_audits = run_benchmark(config, tmp_path / "fresh")
    assert journal.read_bytes().startswith(first_line)
    assert journal.read_bytes().count(b"\n") == 2
    assert len(resumed) == 2 and all(row["intercepted"] == 32 for row in resumed)
    without_times = lambda rows: [{k: v for k, v in row.items() if k != "seconds"} for row in rows]
    assert without_times(resumed) == without_times(replay)
    assert len(audits) == 4 and audits == replay_audits
    assert sum(row["decision"] == "INCONCLUSIVE" for row in audits) >= 2
    stats, sample_stats = build_summaries(config, resumed, audits)
    assert stats[0]["completed"] == 2
    assert sample_stats[1]["inconclusive_frequency"] == 1
    with pytest.raises(ValueError, match="configuration differs"):
        run_benchmark(BenchmarkConfig(79, config.conditions), checkpoint)


def test_failed_trial_is_recorded_and_skipped_on_resume(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("intentional simulator failure")

    monkeypatch.setattr("q_sentinel.benchmark.run_ideal_bb84_session", fail)
    config = BenchmarkConfig(12, (Condition("failure", "combined", 16, 1, resample_sizes=(4,)),))
    trials, audits = run_benchmark(config, tmp_path)
    assert trials[0]["status"] == "failed"
    assert trials[0]["error_message"] == "intentional simulator failure"
    assert audits[0]["error_type"] == "SourceTrialFailed"
    assert run_benchmark(config, tmp_path) == (trials, audits)
