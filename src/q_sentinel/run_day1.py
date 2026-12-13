"""Run the reproducible Day 1 BB84 state preparation demonstration."""

from __future__ import annotations

import json
from pathlib import Path

from q_sentinel.circuits import STATES, build_state_circuit
from q_sentinel.simulation import run_demo
from q_sentinel.visualization import save_day1_figures


ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "outputs"


def main() -> None:
    shots = 1024
    counts = run_demo(shots=shots)

    # Record what the simulator actually returned, alongside the expected bit
    # used for an explicit check. The output is not filled with assumed counts.
    results = {
        "simulator": "Qiskit AerSimulator (ideal, noiseless)",
        "shots_per_state": shots,
        "states": {},
    }
    for state in STATES:
        actual_counts = counts[state.name]
        observed_bits = sorted(actual_counts)
        results["states"][state.name] = {
            "ket": state.ket,
            "matching_basis": state.basis,
            "expected_bit": state.expected_bit,
            "counts": actual_counts,
            "matches_expectation": observed_bits == [state.expected_bit],
            "circuit_text_diagram": build_state_circuit(state.name).draw(output="text").single_string(),
        }

    circuit_paths, histogram_paths = save_day1_figures(counts, OUTPUT_DIR)
    results["figures"] = {
        "circuits": [path.relative_to(ROOT).as_posix() for path in circuit_paths],
        "histograms": [path.relative_to(ROOT).as_posix() for path in histogram_paths],
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    results_path = OUTPUT_DIR / "day1_results.json"
    results_path.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"AerSimulator results ({shots} shots per state):")
    for state in STATES:
        actual_counts = counts[state.name]
        print(
            f"  {state.name} ({state.basis}-basis): {actual_counts}; "
            f"expected only {state.expected_bit}"
        )
    print(f"Saved measurements: {results_path.relative_to(ROOT)}")
    print(f"Saved {len(circuit_paths)} circuit diagrams and {len(histogram_paths)} histograms under outputs/")


if __name__ == "__main__":
    main()
