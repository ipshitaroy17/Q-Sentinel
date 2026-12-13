"""Demonstrate basis sifting and collect reproducible ideal BB84 sessions."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
from qiskit_aer import AerSimulator

from q_sentinel.alice import AliceTransmission
from q_sentinel.protocol import BB84SessionResult, run_ideal_bb84_session
from q_sentinel.visualization import save_day4_figures


ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "outputs" / "day4"


def _state_label(bit: int, basis: int) -> str:
    if basis == 0:
        return "|1>" if bit else "|0>"
    return "|->" if bit else "|+>"


def _bit_string(bits: np.ndarray) -> str:
    return "".join(str(int(bit)) for bit in bits)


def _session_summary(session: BB84SessionResult) -> dict[str, object]:
    sift = session.sifting
    return {
        "transmitted_bits": sift.original_transmission_length,
        "retained_bits": sift.retained_bit_count,
        "discarded_bits": sift.discarded_bit_count,
        "sifting_efficiency_percent": round(sift.sifting_efficiency_percent, 4),
        "theoretical_expected_retained_bits": sift.original_transmission_length * 0.5,
        "theoretical_sifting_efficiency_percent": 50.0,
        "sifted_keys_match_in_ideal_simulation": session.sifted_keys_match,
        "alice_seed": session.alice_seed,
        "bob_seed": session.bob_seed,
        "simulator_seed": session.simulator_seed,
    }


def _table_rows(session: BB84SessionResult) -> list[dict[str, object]]:
    alice = session.alice
    bob = session.bob
    sift = session.sifting
    retained = np.zeros(session.alice.n_qubits, dtype=bool)
    retained[sift.matching_basis_indices] = True
    rows: list[dict[str, object]] = []
    print("Educational simulator-only table: Alice's private bits are not public BB84 data.")
    columns = (
        "Position", "Alice bit", "Alice basis", "Prepared", "Bob basis",
        "Bob bit", "Basis match", "Sifted",
    )
    widths = (8, 10, 11, 9, 9, 8, 12, 8)
    print(" | ".join(name.ljust(width) for name, width in zip(columns, widths, strict=True)))
    print("-+-".join("-" * width for width in widths))
    for index, (alice_bit, alice_basis, bob_basis, bob_bit, keep) in enumerate(
        zip(
            alice.original_bits,
            alice.selected_bases,
            bob.selected_bases,
            bob.measured_bits,
            retained,
            strict=True,
        ),
        start=1,
    ):
        matches = bool(alice_basis == bob_basis)
        row = {
            "position": index,
            "alice_private_bit": int(alice_bit),
            "alice_basis": "Z" if alice_basis == 0 else "X",
            "prepared_state": _state_label(int(alice_bit), int(alice_basis)),
            "bob_basis": "Z" if bob_basis == 0 else "X",
            "bob_measured_bit": int(bob_bit),
            "bases_match": matches,
            "retained_after_sifting": bool(keep),
        }
        rows.append(row)
        values = (
            row["position"], row["alice_private_bit"], row["alice_basis"],
            row["prepared_state"], row["bob_basis"], row["bob_measured_bit"],
            "yes" if matches else "no", "yes" if keep else "no",
        )
        print(" | ".join(str(value).ljust(width) for value, width in zip(values, widths, strict=True)))
    return rows


def _write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        raise ValueError(f"Cannot write an empty demonstration table to {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    privacy_note = (
        "Alice's original bits in the educational table and JSON are private simulator-only data. "
        "In BB84, Alice and Bob publicly compare basis choices, not the full bit values. "
        "The sifted bits are unverified and are not claimed as a secure or final key."
    )
    # Reuse one simulator backend and submit each session's circuits as a batch.
    backend = AerSimulator()

    demonstration = run_ideal_bb84_session(16, seed=40016, backend=backend)
    table_rows = _table_rows(demonstration)
    _write_csv(OUTPUT_DIR / "day4_transmission_16.csv", table_rows)
    print("\nSifted Alice bits (private teaching display):", _bit_string(demonstration.sifting.sifted_alice_key))
    print("Sifted Bob bits (private teaching display):  ", _bit_string(demonstration.sifting.sifted_bob_key))
    print("Sifted keys agree under the ideal simulator:", demonstration.sifted_keys_match)

    size_summaries: list[dict[str, int | float | bool]] = []
    size_sessions: dict[str, BB84SessionResult] = {"16": demonstration}
    size_summaries.append(_session_summary(demonstration))
    for n_signals in (128, 256, 512, 1024, 2048):
        session = run_ideal_bb84_session(
            n_signals,
            seed=40000 + n_signals,
            backend=backend,
        )
        size_sessions[str(n_signals)] = session
        summary = _session_summary(session)
        size_summaries.append(summary)
        print(
            f"{n_signals} signals: retained={summary['retained_bits']}, "
            f"discarded={summary['discarded_bits']}, "
            f"efficiency={summary['sifting_efficiency_percent']}% "
            f"(theoretical expectation: 50%)."
        )

    repeated_sessions: list[BB84SessionResult] = []
    trial_rows: list[dict[str, object]] = []
    for trial_number in range(1, 21):
        session = run_ideal_bb84_session(
            512,
            seed=74000 + trial_number,
            backend=backend,
        )
        repeated_sessions.append(session)
        trial_rows.append(
            {
                "trial": trial_number,
                "seed": 74000 + trial_number,
                "transmitted_bits": 512,
                "sifted_key_length": session.sifting.retained_bit_count,
                "sifting_efficiency_percent": round(session.sifting.sifting_efficiency_percent, 4),
                "sifted_keys_match": session.sifted_keys_match,
            }
        )

    key_lengths = np.asarray([row["sifted_key_length"] for row in trial_rows], dtype=np.int64)
    efficiencies = np.asarray([row["sifting_efficiency_percent"] for row in trial_rows], dtype=np.float64)
    theoretical_mean = 512 * 0.5
    theoretical_std = float(np.sqrt(512 * 0.5 * 0.5))
    trial_summary = {
        "trial_count": len(trial_rows),
        "transmitted_bits_per_trial": 512,
        "theoretical_mean_sifted_key_length_bits": theoretical_mean,
        "theoretical_population_standard_deviation_bits": round(theoretical_std, 4),
        "observed_mean_sifted_key_length_bits": round(float(key_lengths.mean()), 4),
        "observed_population_standard_deviation_bits": round(float(key_lengths.std(ddof=0)), 4),
        "observed_mean_sifting_efficiency_percent": round(float(efficiencies.mean()), 4),
        "minimum_observed_sifted_key_length_bits": int(key_lengths.min()),
        "maximum_observed_sifted_key_length_bits": int(key_lengths.max()),
        "all_sifted_keys_match": all(bool(row["sifted_keys_match"]) for row in trial_rows),
    }
    print("\n20 actual 512-signal session results:")
    for row in trial_rows:
        print(
            f"  Trial {row['trial']:02}: {row['sifted_key_length']} retained "
            f"({row['sifting_efficiency_percent']}%), keys_match={row['sifted_keys_match']}"
        )
    print("Statistical summary:", trial_summary)

    comparison_rows = [
        {
            "transmission_size": row["transmitted_bits"],
            "transmitted_bits": row["transmitted_bits"],
            "actual_retained_bits": row["retained_bits"],
            "actual_discarded_bits": row["discarded_bits"],
            "actual_sifting_efficiency_percent": row["sifting_efficiency_percent"],
            "theoretical_expected_retained_bits": row["theoretical_expected_retained_bits"],
            "theoretical_sifting_efficiency_percent": 50.0,
        }
        for row in size_summaries
    ]
    _write_csv(OUTPUT_DIR / "day4_key_length_comparison.csv", comparison_rows)
    _write_csv(OUTPUT_DIR / "day4_sifting_trials.csv", trial_rows)

    figure_paths = save_day4_figures(
        size_summaries,
        key_lengths.astype(int).tolist(),
        demonstration.bob.measurement_circuits[0],
        OUTPUT_DIR,
    )
    result = {
        "project": "Q-Sentinel Day 4 - Basis sifting and shared key generation",
        "channel": "ideal noiseless AerSimulator",
        "privacy_note": privacy_note,
        "basis_sifting_explanation": (
            "Alice and Bob publicly compare bases and keep only matching-basis positions. "
            "Private bit values are not shared. Sifted bits are not yet error-checked or verified."
        ),
        "sixteen_signal_demonstration": {
            **_session_summary(demonstration),
            "alice_private_bits": demonstration.alice.original_bits.astype(int).tolist(),
            "alice_private_bases": ["Z" if value == 0 else "X" for value in demonstration.alice.selected_bases],
            "bob_bases": ["Z" if value == 0 else "X" for value in demonstration.bob.selected_bases],
            "bob_measured_bits": demonstration.bob.measured_bits.astype(int).tolist(),
            "matching_basis_indices_zero_based": demonstration.sifting.matching_basis_indices.astype(int).tolist(),
            "discarded_indices_zero_based": demonstration.sifting.discarded_indices.astype(int).tolist(),
            "sifted_alice_key": demonstration.sifting.sifted_alice_key.astype(int).tolist(),
            "sifted_bob_key": demonstration.sifting.sifted_bob_key.astype(int).tolist(),
            "table_rows": table_rows,
        },
        "transmission_size_sessions": {
            str(size): _session_summary(session)
            for size, session in size_sessions.items()
        },
        "twenty_trial_experiment": {
            "actual_trials": trial_rows,
            "statistics": trial_summary,
        },
        "theory": {
            "basis_match_probability": 0.5,
            "sifted_length_distribution": "Binomial(n_signals, 0.5)",
            "expected_sifted_key_length_for_512": theoretical_mean,
            "expected_population_standard_deviation_for_512": round(theoretical_std, 4),
        },
        "evidence_paths": {
            "sixteen_signal_csv": "outputs/day4/day4_transmission_16.csv",
            "size_comparison_csv": "outputs/day4/day4_key_length_comparison.csv",
            "trial_csv": "outputs/day4/day4_sifting_trials.csv",
            **{name: path.relative_to(ROOT).as_posix() for name, path in figure_paths.items()},
        },
    }
    results_path = OUTPUT_DIR / "day4_results.json"
    results_path.write_text(json.dumps(result, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print(f"\nSaved actual results to {results_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
