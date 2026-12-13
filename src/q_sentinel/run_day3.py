"""Run Alice-to-Bob receiver demonstrations and measurement experiments."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from q_sentinel.alice import AliceTransmission, create_alice_transmission
from q_sentinel.bob import BobReception, receive_message, run_basis_experiments
from q_sentinel.circuits import state_name_for_bit_and_basis
from q_sentinel.visualization import save_day3_figures


ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "outputs" / "day3"


def _state_label(bit: int, basis: int) -> str:
    return {
        "zero": "|0>",
        "one": "|1>",
        "plus": "|+>",
        "minus": "|->",
    }[state_name_for_bit_and_basis(bit, basis)]


def _accuracy(correct: int, total: int) -> float | None:
    return round(100.0 * correct / total, 4) if total else None


def _transmission_summary(
    alice: AliceTransmission,
    bob: BobReception,
) -> dict[str, object]:
    matching = alice.selected_bases == bob.selected_bases
    correct = alice.original_bits == bob.measured_bits
    matching_total = int(np.count_nonzero(matching))
    mismatched_total = int(len(matching) - matching_total)
    matching_correct = int(np.count_nonzero(correct & matching))
    mismatched_correct = int(np.count_nonzero(correct & ~matching))
    return {
        "n_qubits": alice.n_qubits,
        "matching_basis_count": matching_total,
        "mismatched_basis_count": mismatched_total,
        "matching_correct_count": matching_correct,
        "mismatched_correct_count": mismatched_correct,
        "matching_accuracy_percent": _accuracy(matching_correct, matching_total),
        "mismatched_accuracy_percent": _accuracy(mismatched_correct, mismatched_total),
        "one_shot_per_signal": all(sum(counts.values()) == 1 for counts in bob.measurement_counts),
        "alice_private_bits": alice.original_bits.astype(int).tolist(),
        "alice_private_bases": ["Z" if basis == 0 else "X" for basis in alice.selected_bases],
        "prepared_states": [
            _state_label(int(bit), int(basis))
            for bit, basis in zip(alice.original_bits, alice.selected_bases, strict=True)
        ],
        "bob_bases": ["Z" if basis == 0 else "X" for basis in bob.selected_bases],
        "bob_measured_bits": bob.measured_bits.astype(int).tolist(),
        "basis_matches": matching.astype(bool).tolist(),
    }


def _display_transmission_table(alice: AliceTransmission, bob: BobReception) -> list[dict[str, object]]:
    print("Alice-to-Bob teaching table (Alice's bits/bases are shown privately for learning):")
    headings = ("Position", "Alice bit", "Alice basis", "Prepared", "Bob basis", "Bob bit", "Bases match")
    widths = (8, 9, 11, 9, 9, 7, 11)
    print(" | ".join(heading.ljust(width) for heading, width in zip(headings, widths, strict=True)))
    print("-+-".join("-" * width for width in widths))

    rows: list[dict[str, object]] = []
    for index, (alice_bit, alice_basis, bob_basis, bob_bit) in enumerate(
        zip(
            alice.original_bits,
            alice.selected_bases,
            bob.selected_bases,
            bob.measured_bits,
            strict=True,
        ),
        start=1,
    ):
        matches = bool(alice_basis == bob_basis)
        row = {
            "position": index,
            "alice_private_bit": int(alice_bit),
            "alice_private_basis": "Z" if alice_basis == 0 else "X",
            "prepared_state": _state_label(int(alice_bit), int(alice_basis)),
            "bob_basis": "Z" if bob_basis == 0 else "X",
            "bob_measured_bit": int(bob_bit),
            "bases_match": matches,
        }
        rows.append(row)
        fields = (
            row["position"],
            row["alice_private_bit"],
            row["alice_private_basis"],
            row["prepared_state"],
            row["bob_basis"],
            row["bob_measured_bit"],
            "yes" if matches else "no",
        )
        print(" | ".join(str(field).ljust(width) for field, width in zip(fields, widths, strict=True)))
    return rows


def _save_transmission_csv(rows: list[dict[str, object]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _experiment_expectation(state_name: str, measurement_basis: str) -> dict[str, object]:
    states = {
        "zero": ("Z", "0"),
        "one": ("Z", "1"),
        "plus": ("X", "0"),
        "minus": ("X", "1"),
    }
    prepared_basis, expected_bit = states[state_name]
    if prepared_basis == measurement_basis:
        return {
            "kind": "matching_basis_deterministic",
            "theoretical_probabilities": {expected_bit: 1.0, "1" if expected_bit == "0" else "0": 0.0},
        }
    return {
        "kind": "mismatched_basis_random",
        "theoretical_probabilities": {"0": 0.5, "1": 0.5},
    }


def _write_csv_transmission(alice: AliceTransmission, bob: BobReception) -> list[dict[str, object]]:
    rows = _display_transmission_table(alice, bob)
    _save_transmission_csv(rows, OUTPUT_DIR / "day3_transmission_16.csv")
    return rows


def main() -> None:
    privacy_note = (
        "The educational table and JSON display Alice's private bits and bases. In the real protocol, "
        "bases are announced only after Bob measures; bit values remain private except for a later "
        "sacrificed test sample. No key sifting is performed here."
    )

    runs: dict[str, dict[str, object]] = {}
    table_rows: list[dict[str, object]] = []
    for n_qubits in (16, 256, 1024):
        # Alice and Bob use distinct seeds: Bob never restarts Alice's stream.
        alice_seed = 3000 + n_qubits
        bob_seed = 4000 + n_qubits
        simulator_seed = 5000 + n_qubits
        alice = create_alice_transmission(n_qubits, seed=alice_seed)
        bob = receive_message(
            alice.circuits,
            basis_seed=bob_seed,
            simulator_seed=simulator_seed,
        )
        summary = _transmission_summary(alice, bob)
        summary["alice_seed"] = alice_seed
        summary["bob_basis_seed"] = bob_seed
        summary["simulator_seed"] = simulator_seed
        runs[str(n_qubits)] = summary

        if n_qubits == 16:
            table_rows = _write_csv_transmission(alice, bob)

        print(
            f"\n{n_qubits} signals: {summary['matching_basis_count']} matching bases, "
            f"{summary['matching_accuracy_percent']}% matching-basis accuracy, "
            f"{summary['mismatched_accuracy_percent']}% mismatched-basis accuracy "
            f"(one shot per signal)."
        )

    # For each prepared state, run the two possible Bob bases. These eight
    # isolated experiments use 1,024 repeated shots for visible histograms;
    # they are not used as protocol transmissions.
    experiment_circuits, experiment_counts = run_basis_experiments(
        shots=1024,
        simulator_seed=9003,
    )
    experiment_results: dict[str, dict[str, object]] = {}
    for key, counts in experiment_counts.items():
        state_name, measurement_basis = key.rsplit("_", maxsplit=1)
        experiment_results[key] = {
            "theoretical_expectation": _experiment_expectation(state_name, measurement_basis),
            "observed_counts": counts,
            "shots": sum(counts.values()),
        }
        print(f"Isolated {key}: observed counts={counts}; 1,024 shots.")

    accuracy_by_size = {
        str(size): {
            "matching_accuracy_percent": runs[str(size)]["matching_accuracy_percent"],
            "mismatched_accuracy_percent": runs[str(size)]["mismatched_accuracy_percent"],
        }
        for size in (16, 256, 1024)
    }
    figure_paths = save_day3_figures(
        experiment_circuits,
        experiment_counts,
        accuracy_by_size,
        OUTPUT_DIR,
    )
    csv_path = OUTPUT_DIR / "day3_transmission_16.csv"
    output_paths = {
        "transmission_table_csv": csv_path.relative_to(ROOT).as_posix(),
        "matching_accuracy_chart": figure_paths["matching_accuracy_chart"].relative_to(ROOT).as_posix(),
        "mismatched_accuracy_chart": figure_paths["mismatched_accuracy_chart"].relative_to(ROOT).as_posix(),
        "circuit_diagrams": [path.relative_to(ROOT).as_posix() for path in figure_paths["circuits"]],
        "histograms": [path.relative_to(ROOT).as_posix() for path in figure_paths["histograms"]],
    }
    results = {
        "project": "Q-Sentinel Day 3 - Bob's receiver",
        "privacy_note": privacy_note,
        "protocol_transmissions": {
            "shots_per_signal": 1,
            "runs": runs,
            "table_16_rows": table_rows,
            "theoretical_expectation": {
                "matching_basis_accuracy_percent": 100.0,
                "mismatched_basis_accuracy_percent": 50.0,
            },
        },
        "isolated_measurement_experiments": {
            "purpose": "Teaching only; repeated shots are not protocol transmissions.",
            "shots_per_circuit": 1024,
            "simulator_seed": 9003,
            "results": experiment_results,
        },
        "figures_and_csv": output_paths,
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    results_path = OUTPUT_DIR / "day3_results.json"
    results_path.write_text(json.dumps(results, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print(f"\nSaved actual Day 3 results: {results_path.relative_to(ROOT)}")
    print(f"Saved the 16-signal table: {csv_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
