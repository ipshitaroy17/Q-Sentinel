"""Sequential, reproducible Aer benchmarking and statistical summaries."""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from importlib.metadata import version
import json
from math import isfinite, sqrt
from numbers import Integral
import os
from pathlib import Path
import platform
from statistics import mean, median, stdev
from time import perf_counter

import numpy as np
from scipy.stats import t as student_t

from q_sentinel.auditor import AuditDecision, AuditResult, _unit_fraction, audit_sifted_keys
from q_sentinel.noise import NoiseConfig, make_aer_backend
from q_sentinel.protocol import BB84SessionResult, run_ideal_bb84_session


def _integer(name: str, value: int, minimum: int) -> None:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral) or value < minimum:
        raise ValueError(f"{name} must be an integer of at least {minimum}")


@dataclass(frozen=True)
class Condition:
    """One experimental condition and its number of quantum transmissions."""

    name: str
    group: str
    signals: int
    trials: int
    interception: float = 0.0
    noise: NoiseConfig = NoiseConfig()
    verification_fraction: float = 0.25
    threshold: float = 0.11
    resample_sizes: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("condition name must be a non-empty string")
        if not isinstance(self.group, str) or not self.group.strip():
            raise ValueError("condition group must be a non-empty string")
        for name in ("signals", "trials"):
            _integer(name, getattr(self, name), 1)
            object.__setattr__(self, name, int(getattr(self, name)))
        if not isinstance(self.noise, NoiseConfig):
            raise TypeError("noise must be a NoiseConfig")
        for name in ("interception", "verification_fraction", "threshold"):
            object.__setattr__(self, name, _unit_fraction(name, getattr(self, name)))
        for size in self.resample_sizes:
            _integer("resample size", size, 1)
        sizes = tuple(map(int, self.resample_sizes))
        if len(set(sizes)) != len(sizes):
            raise ValueError("resample sizes must be unique")
        object.__setattr__(self, "resample_sizes", sizes)


@dataclass(frozen=True)
class BenchmarkConfig:
    root_seed: int
    conditions: tuple[Condition, ...]

    def __post_init__(self) -> None:
        _integer("root_seed", self.root_seed, 0)
        object.__setattr__(self, "root_seed", int(self.root_seed))
        conditions = tuple(self.conditions)
        if not conditions or any(not isinstance(c, Condition) for c in conditions):
            raise ValueError("provide at least one Condition")
        if len({c.name for c in conditions}) != len(conditions):
            raise ValueError("condition names must be unique")
        object.__setattr__(self, "conditions", conditions)


def default_config(*, smoke: bool = False) -> BenchmarkConfig:
    """The five specified experiments, with a smaller independent smoke run."""
    n, repeats, performance_repeats = (32, 1, 1) if smoke else (512, 20, 5)
    sizes = (16, 32, 48, 64, 96) if smoke else (128, 256, 512, 1024, 2048)
    conditions = [
        Condition(f"A{p}", "interception", n, repeats, interception=p / 100,
                  resample_sizes=(8, 16, 32, 64, 128) if p == 100 else ())
        for p in (0, 25, 50, 75, 100)
    ]
    conditions += [
        Condition(f"B{level}", "noise", n, repeats, noise=NoiseConfig(level / 100, level / 100))
        for level in (0, 1, 2, 5, 10, 15)
    ]
    conditions += [
        Condition(f"C{p}", "combined", n, repeats, interception=p / 100, noise=NoiseConfig(.02, .02))
        for p in (25, 50, 100)
    ]
    conditions += [Condition(f"D{n}", "performance", n, performance_repeats) for n in sizes]
    return BenchmarkConfig(80008 if smoke else 80108, tuple(conditions))


def trial_plan(config: BenchmarkConfig):
    """Derive separate stable seeds for each transmission and each audit reuse."""
    seen: set[int] = set()
    children = np.random.SeedSequence(config.root_seed).spawn(
        sum(c.trials * (1 + len(c.resample_sizes)) for c in config.conditions)
    )
    seeds = iter(children)

    def next_seed() -> int:
        seed = int(next(seeds).generate_state(1, dtype=np.uint32)[0])
        while seed in seen:
            seed = (seed + 1) % (2**32)
        seen.add(seed)
        return seed

    for condition in config.conditions:
        for number in range(1, condition.trials + 1):
            yield condition, number, next_seed(), [next_seed() for _ in condition.resample_sizes]


def environment() -> dict:
    return {
        "os": platform.system(), "os_release": platform.release(),
        "architecture": platform.machine(), "logical_cpu_count": os.cpu_count(),
        "python": platform.python_version(),
        "packages": {name: version(name) for name in ("qiskit", "qiskit-aer", "numpy", "scipy", "matplotlib")},
    }


def write_json(path: Path, data: object) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def write_csv(path: Path, rows: list[dict]) -> None:
    fields = list(dict.fromkeys(field for row in rows for field in row))
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as stream:
        if fields:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    temporary.replace(path)


def read_journal(path: Path) -> dict[str, dict]:
    """Recover completed entries. A torn final line was never committed."""
    entries = {}
    if not path.exists():
        return entries
    with path.open("r+b") as stream:
        while True:
            offset = stream.tell()
            line = stream.readline()
            if not line:
                break
            if not line.endswith(b"\n"):
                stream.truncate(offset)
                break
            entry = json.loads(line)
            key = entry["trial"]["trial_id"]
            if key in entries:
                raise ValueError(f"Duplicate checkpoint {key}")
            entries[key] = entry
    return entries


def _audit_record(audit: AuditResult) -> dict:
    return {
        "sample_size": audit.verification_sample_size,
        "sample_mismatches": audit.sample_mismatch_count,
        "sample_qber": audit.sample_qber,
        "remaining_bits": audit.candidate_key_length,
        "decision": audit.decision.value,
        "reason": audit.reason,
    }


def resample(session: BB84SessionResult, size: int, seed: int, threshold: float) -> dict:
    """Audit the same measured keys again without exporting private key bits."""
    sift = session.sifting
    full = session.simulator_full_sifted_mismatch_rate
    record = {"requested_size": size, "audit_seed": seed, "full_error_simulator_only": full,
              "sifted_bits": sift.retained_bit_count, "status": "completed"}
    if size >= sift.retained_bit_count:
        return {**record, "sample_size": 0, "sample_mismatches": 0, "sample_qber": None,
                "remaining_bits": sift.retained_bit_count, "absolute_error": None,
                "decision": AuditDecision.INCONCLUSIVE.value,
                "reason": "Insufficient sifted bits for the requested sample and an undisclosed bit."}
    audit = audit_sifted_keys(
        sift.sifted_alice_key, sift.sifted_bob_key, sample_size=size, seed=seed, threshold=threshold,
    )
    return {**record, **_audit_record(audit),
            "absolute_error": abs(audit.sample_qber - full)}


def _failure(exc: Exception) -> dict:
    return {"status": "failed", "error_type": type(exc).__name__, "error_message": str(exc)}


def run_benchmark(config: BenchmarkConfig, output_dir: Path, *, progress=None) -> tuple[list[dict], list[dict]]:
    """Commit each trial and its paired audits together, then export the raw CSVs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = output_dir / "benchmark_config.json"
    journal = output_dir / "trial_checkpoint.jsonl"
    descriptor = json.loads(json.dumps(asdict(config)))
    if manifest.exists():
        saved = json.loads(manifest.read_text(encoding="utf-8"))
        if saved["schema_version"] != 1 or saved["configuration"] != descriptor:
            raise ValueError("Resume configuration differs. Choose a new output directory.")
        if saved["environment"] != environment():
            raise ValueError("Resume environment differs. Use the original environment or a new output directory.")
    elif journal.exists():
        raise ValueError("Checkpoint exists without its benchmark manifest.")
    else:
        write_json(manifest, {"schema_version": 1, "configuration": descriptor, "environment": environment()})

    entries = read_journal(journal)
    backends = {}
    try:
        with journal.open("ab") as stream:
            for condition, number, seed, audit_seeds in trial_plan(config):
                key = f"{condition.name}:{number:03}"
                if key in entries:
                    continue
                trial = {
                    "trial_id": key, "trial_number": number, "condition": condition.name,
                    "group": condition.group, "seed": seed, "signals": condition.signals,
                    "interception": condition.interception, **asdict(condition.noise),
                    "verification_fraction": condition.verification_fraction, "threshold": condition.threshold,
                }
                start = perf_counter()
                try:
                    if condition.noise not in backends:
                        backends[condition.noise] = make_aer_backend(condition.noise)
                    # Measure construction, execution, sifting and the public audit.
                    start = perf_counter()
                    session = run_ideal_bb84_session(
                        condition.signals, seed=seed, backend=backends[condition.noise],
                        interception_probability=condition.interception,
                        verification_fraction=condition.verification_fraction, threshold=condition.threshold,
                    )
                    seconds = perf_counter() - start
                    trial.update(
                        **_audit_record(session.audit), status="completed", seconds=seconds,
                        sifted_bits=session.sifting.retained_bit_count, discarded_bits=session.sifting.discarded_bit_count,
                        sifting_efficiency=session.sifting.retained_bit_count / condition.signals,
                        intercepted=session.eve.intercepted_count,
                        full_error_simulator_only=session.simulator_full_sifted_mismatch_rate,
                        alice_seed=session.alice_seed, bob_seed=session.bob_seed, eve_seed=session.eve_seed,
                        bob_simulator_seed=session.simulator_seed, eve_simulator_seed=session.eve_simulator_seed,
                        audit_seed=session.audit_seed,
                    )
                except Exception as exc:
                    trial.update(_failure(exc), seconds=perf_counter() - start)
                audits = []
                for size, audit_seed in zip(condition.resample_sizes, audit_seeds, strict=True):
                    try:
                        if trial["status"] == "failed":
                            result = {"status": "failed", "error_type": "SourceTrialFailed",
                                      "error_message": trial["error_message"]}
                        else:
                            result = resample(session, size, audit_seed, condition.threshold)
                    except Exception as exc:
                        result = _failure(exc)
                    audits.append({"source_trial_id": key, "source_seed": seed, "requested_size": size,
                                   "audit_seed": audit_seed, "threshold": condition.threshold, **result})
                entry = {"trial": trial, "sample_size_audits": audits}
                stream.write((json.dumps(entry, allow_nan=False) + "\n").encode("utf-8"))
                stream.flush()
                os.fsync(stream.fileno())
                entries[key] = entry
                if progress is not None:
                    progress(condition, number, trial["status"])
    finally:
        raw = [entry["trial"] for entry in entries.values()]
        audits = [audit for entry in entries.values() for audit in entry["sample_size_audits"]]
        write_csv(output_dir / "raw_trials.csv", raw)
        write_csv(output_dir / "sample_size_trials.csv", audits)
    return raw, audits


def wilson_interval(successes: int, total: int) -> tuple[float | None, float | None]:
    if total == 0:
        return None, None
    z = 1.959963984540054
    p = successes / total
    d = 1 + z * z / total
    center = (p + z * z / (2 * total)) / d
    half = z * sqrt(p * (1 - p) / total + z * z / (4 * total**2)) / d
    return (0.0 if successes == 0 else center - half, 1.0 if successes == total else center + half)


def summarize(rows: list[dict], planned: int) -> dict:
    completed = [row for row in rows if row["status"] == "completed"]
    n = len(completed)

    def values(field: str) -> list[float]:
        return [row[field] for row in completed if row.get(field) is not None and isfinite(row[field])]

    qber = values("sample_qber")
    m = len(qber)
    average = mean(qber) if m else None
    spread = stdev(qber) if m > 1 else None
    half = float(student_t.ppf(.975, m - 1)) * spread / sqrt(m) if spread is not None else None
    lo, hi = wilson_interval(sum(row["decision"] == AuditDecision.ABORT for row in completed), n)
    result = {
        "planned": planned, "completed": n, "failed": len(rows) - n, "pending": planned - len(rows),
        "qber_observations": m, "mean_qber": average, "median_qber": median(qber) if m else None,
        "sample_sd_qber": spread, "min_qber": min(qber, default=None), "max_qber": max(qber, default=None),
        "mean_qber_ci95_low": max(0., average - half) if half is not None else None,
        "mean_qber_ci95_high": min(1., average + half) if half is not None else None,
        "abort_wilson95_low": lo, "abort_wilson95_high": hi,
    }
    for decision in AuditDecision:
        count = sum(row["decision"] == decision for row in completed)
        result[f"{decision.value.lower()}_count"] = count
        result[f"{decision.value.lower()}_frequency"] = count / n if n else None
    for field in ("full_error_simulator_only", "sifting_efficiency", "sifted_bits", "discarded_bits",
                  "sample_size", "remaining_bits", "seconds", "absolute_error", "intercepted"):
        observations = values(field)
        result[f"mean_{field}"] = mean(observations) if observations else None
    return result


def build_summaries(config: BenchmarkConfig, raw: list[dict], audits: list[dict]) -> tuple[list[dict], list[dict]]:
    conditions = [
        {"condition": c.name, "group": c.group, "signals": c.signals, "interception": c.interception,
         **asdict(c.noise), "verification_fraction": c.verification_fraction, "threshold": c.threshold,
         "theoretical_error": c.interception / 4 if not c.noise.enabled else None,
         **summarize([row for row in raw if row["condition"] == c.name], c.trials)}
        for c in config.conditions
    ]
    sizes = sorted({size for c in config.conditions for size in c.resample_sizes})
    samples = [
        {"requested_size": size,
         **summarize([row for row in audits if row["requested_size"] == size],
                     sum(c.trials for c in config.conditions if size in c.resample_sizes))}
        for size in sizes
    ]
    return conditions, samples
