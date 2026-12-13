"""Run Alice's Day 2 BB84 encoder demonstration and save its actual outputs."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from qiskit.quantum_info import Statevector

from q_sentinel.alice import AliceTransmission, create_alice_transmission, encode_message
from q_sentinel.circuits import STATES, state_name_for_bit_and_basis
from q_sentinel.visualization import save_alice_figures


ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "outputs" / "day2"


def _gate_description(bit: int, basis: int) -> str:
    """Return the preparation gates, in the order they act on |0> (right to left)."""
    gates: list[str] = []
    if bit == 1:
        gates.append("X")
    if basis == 1:
        gates.append("H")
    return " then ".join(gates) if gates else "none"


def _state_label(bit: int, basis: int) -> str:
    return {
        "zero": "|0>",
        "one": "|1>",
        "plus": "|+>",
        "minus": "|->",
    }[state_name_for_bit_and_basis(bit, basis)]


def _encoding_table(transmission: AliceTransmission) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for index, (bit, basis) in enumerate(
        zip(transmission.original_bits, transmission.selected_bases, strict=True),
        start=1,
    ):
        rows.append(
            {
                "position": index,
                "alice_private_bit": int(bit),
                "alice_basis": "Z" if basis == 0 else "X",
                "gates": _gate_description(int(bit), int(basis)),
                "prepared_state": _state_label(int(bit), int(basis)),
            }
        )
    return rows


def _display_table(rows: list[dict[str, object]]) -> None:
    columns = ("position", "alice_private_bit", "alice_basis", "gates", "prepared_state")
    headings = ("Position", "Private bit", "Basis", "Gates", "Prepared state")
    widths = (8, 12, 7, 15, 14)
    print("Alice's private teaching table (these bits are not announced in BB84):")
    print(" | ".join(title.ljust(width) for title, width in zip(headings, widths, strict=True)))
    print("-+-".join("-" * width for width in widths))
    for row in rows:
        print(" | ".join(str(row[key]).ljust(width) for key, width in zip(columns, widths, strict=True)))


def _verify_four_states() -> dict[str, bool]:
    """Inspect statevectors from four real circuits and compare their states."""
    expected = {
        "zero": Statevector.from_label("0"),
        "one": Statevector.from_label("1"),
        "plus": Statevector.from_label("+"),
        "minus": Statevector.from_label("-"),
    }
    checks: dict[str, bool] = {}
    for bit, basis in ((0, 0), (1, 0), (0, 1), (1, 1)):
        state_name = state_name_for_bit_and_basis(bit, basis)
        circuit = encode_message([bit], [basis]).circuits[0]
        observed = Statevector.from_instruction(circuit)
        checks[state_name] = bool(observed.equiv(expected[state_name]))
    return checks


def _actual_counts(transmission: AliceTransmission) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
    bit_counts = Counter(str(int(bit)) for bit in transmission.original_bits)
    basis_counts = Counter("Z" if basis == 0 else "X" for basis in transmission.selected_bases)
    state_counts = Counter(
        state_name_for_bit_and_basis(int(bit), int(basis))
        for bit, basis in zip(transmission.original_bits, transmission.selected_bases, strict=True)
    )
    return (
        {bit: bit_counts.get(bit, 0) for bit in ("0", "1")},
        {basis: basis_counts.get(basis, 0) for basis in ("Z", "X")},
        {state.name: state_counts.get(state.name, 0) for state in STATES},
    )


def main() -> None:
    # Fixed seeds make this teaching run repeatable. create_alice_transmission
    # also supports seed=None for fresh pseudorandom data in other experiments.
    sample = create_alice_transmission(n_qubits=16, seed=42)
    full_batch = create_alice_transmission(n_qubits=256, seed=2026)
    rows = _encoding_table(sample)
    _display_table(rows)

    bit_counts, basis_counts, state_counts = _actual_counts(full_batch)
    statevector_checks = _verify_four_states()
    figure_paths = save_alice_figures(state_counts, OUTPUT_DIR)

    print("\nActual generated distribution in the 256-qubit teaching batch:")
    print(f"  Bits: 0={bit_counts['0']}, 1={bit_counts['1']}")
    print(f"  Bases: Z={basis_counts['Z']}, X={basis_counts['X']}")
    print(
        "  States: "
        + ", ".join(f"{_state_label(*combo)}={state_counts[state_name_for_bit_and_basis(*combo)]}"
                     for combo in ((0, 0), (1, 0), (0, 1), (1, 1)))
    )
    print("\nStatevector equivalence checks:")
    for state_name, matches in statevector_checks.items():
        print(f"  {state_name}: {'PASS' if matches else 'FAIL'}")

    paths = {
        "circuits": [path.relative_to(ROOT).as_posix() for path in figure_paths["circuits"]],
        "state_distribution": figure_paths["state_distribution"].relative_to(ROOT).as_posix(),
    }
    results = {
        "project": "Q-Sentinel Day 2 - Alice's encoder",
        "educational_only_privacy_note": (
            "The output intentionally shows Alice's private bits and bases for learning. "
            "In BB84, bases are announced only after measurement; bit values remain secret "
            "except for a sacrificed sample used later to estimate errors."
        ),
        "sixteen_qubit_encoding_table": rows,
        "sixteen_qubit_seed": 42,
        "two_hundred_fifty_six_qubit_batch": {
            "seed": 2026,
            "n_qubits": full_batch.n_qubits,
            "alice_private_bits": full_batch.original_bits.astype(int).tolist(),
            "alice_bases": ["Z" if basis == 0 else "X" for basis in full_batch.selected_bases],
            "prepared_states": [
                _state_label(int(bit), int(basis))
                for bit, basis in zip(full_batch.original_bits, full_batch.selected_bases, strict=True)
            ],
            "bit_counts": bit_counts,
            "basis_counts": basis_counts,
            "state_counts": state_counts,
        },
        "statevector_equivalence": statevector_checks,
        "figures": paths,
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    results_path = OUTPUT_DIR / "day2_results.json"
    results_path.write_text(json.dumps(results, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print(f"\nSaved actual Day 2 data: {results_path.relative_to(ROOT)}")
    print("Saved four preparation circuit diagrams and the state distribution chart under outputs/day2/.")


if __name__ == "__main__":
    main()
