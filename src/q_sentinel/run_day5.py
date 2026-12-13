"""Run the Day 5 private teaching example and five ideal-channel experiments."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
from qiskit_aer import AerSimulator

from q_sentinel.protocol import BB84SessionResult, run_ideal_bb84_session
from q_sentinel.visualization import save_day5_figures

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "outputs" / "day5"
PRIVACY_NOTE = "Private simulator-only teaching data. These full records are not public BB84 data."


def _state(bit: int, basis: int) -> str:
    return (("|0>", "|1>"), ("|+>", "|->"))[basis][bit]


def _write_csv(name: str, rows: list[dict]) -> None:
    with (OUTPUT_DIR / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _teaching_rows(session: BB84SessionResult) -> list[dict]:
    eve = session.eve
    assert eve is not None
    eve_offsets = {int(index): offset for offset, index in enumerate(eve.intercepted_indices)}
    rows = []
    for i in range(session.alice.n_qubits):
        alice_bit = int(session.alice.original_bits[i])
        alice_basis = int(session.alice.selected_bases[i])
        bob_bit = int(session.bob.measured_bits[i])
        bob_basis = int(session.bob.selected_bases[i])
        retained = bool(session.sifting.matching_basis_mask[i])
        row = {
            "position": i + 1,
            "alice_bit": alice_bit,
            "alice_basis": "ZX"[alice_basis],
            "original_state": _state(alice_bit, alice_basis),
            "intercepted": i in eve_offsets,
            "eve_basis": None,
            "eve_bit": None,
            "replacement_state": None,
            "bob_basis": "ZX"[bob_basis],
            "bob_bit": bob_bit,
            "retained": retained,
            "retained_error": alice_bit != bob_bit if retained else None,
        }
        if i in eve_offsets:
            offset = eve_offsets[i]
            basis, bit = int(eve.selected_bases[offset]), int(eve.measured_bits[offset])
            row.update(eve_basis="ZX"[basis], eve_bit=bit, replacement_state=_state(bit, basis))
        rows.append(row)
    return rows


def _summary(session: BB84SessionResult) -> dict[str, int | float | None]:
    eve = session.eve
    assert eve is not None
    probability = eve.interception_probability
    n = session.alice.n_qubits
    retained = session.sifting.retained_bit_count
    mismatches = int(np.count_nonzero(
        session.sifting.sifted_alice_key != session.sifting.sifted_bob_key
    ))
    return {
        "interception_probability": probability,
        "signals": n,
        "expected_intercepted_count": n * probability,
        "observed_intercepted_count": eve.intercepted_count,
        "retained_count": retained,
        "sifted_mismatches": mismatches,
        "expected_mismatch_percent": 25 * probability,
        "observed_mismatch_percent": 100 * mismatches / retained if retained else None,
    }


def _key_pair(session: BB84SessionResult) -> dict[str, str]:
    return {
        "alice": "".join(map(str, session.sifting.sifted_alice_key)),
        "bob": "".join(map(str, session.sifting.sifted_bob_key)),
    }


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    backend = AerSimulator()
    teaching_seed, sweep_seed = 50016, 51024
    clean = run_ideal_bb84_session(16, seed=teaching_seed, backend=backend)
    example = run_ideal_bb84_session(
        16, seed=teaching_seed, backend=backend, interception_probability=0.5,
    )
    rows = _teaching_rows(example)
    pair = {"without_eve": _key_pair(clean), "with_eve": _key_pair(example)}
    print(PRIVACY_NOTE)
    print("Pos  Alice bit  Basis  State  Eve?  Eve basis  Eve bit  Replacement  Bob basis  Bob bit  Kept  Error")
    for row in rows:
        print("  ".join(str(value) if value is not None else "-" for value in row.values()))
    print("Sifted key comparison:", pair)
    _write_csv("day5_transmission_16.csv", rows)

    # The same root seed keeps Alice's data and Bob's bases fixed across
    # probabilities. Each row is one run and the sweep rows are paired.
    comparison = []
    for probability in (0.0, 0.25, 0.5, 0.75, 1.0):
        session = run_ideal_bb84_session(
            1024, seed=sweep_seed, backend=backend, interception_probability=probability,
        )
        result = _summary(session)
        comparison.append(result)
        rate = result["observed_mismatch_percent"]
        observed = f"{rate:.2f}%" if rate is not None else "undefined (no retained bits)"
        print(
            f"p={probability:.0%}  intercepted={result['observed_intercepted_count']}  "
            f"retained={result['retained_count']}  mismatches={result['sifted_mismatches']}  "
            f"observed={observed}  "
            f"expected={result['expected_mismatch_percent']:.2f}%"
        )
    _write_csv("day5_interception_comparison.csv", comparison)

    eve = example.eve
    assert eve is not None
    # Prefer a retained error, or a retained signal whose state still changed.
    offset = max(range(eve.intercepted_count), key=lambda k: (
        rows[eve.intercepted_indices[k]]["retained_error"] is True,
        rows[eve.intercepted_indices[k]]["retained"] and
        rows[eve.intercepted_indices[k]]["eve_basis"] != rows[eve.intercepted_indices[k]]["alice_basis"],
    ))
    i = int(eve.intercepted_indices[offset])
    figures = save_day5_figures(comparison, {
        "original": example.alice.circuits[i],
        "eve_measurement": eve.measurement_circuits[offset],
        "replacement": eve.forwarded_circuits[i],
        "bob_measurement": example.bob.measurement_circuits[i],
    }, OUTPUT_DIR)
    record = {
        "privacy_note": PRIVACY_NOTE,
        "channel": "Ideal AerSimulator with optional intercept-resend",
        "teaching_seed": teaching_seed,
        "teaching_summary": _summary(example),
        "teaching_rows": rows,
        "private_sifted_key_comparison": pair,
        "representative_position": i + 1,
        "sweep_seed": sweep_seed,
        "interception_comparison": comparison,
        "figures": figures,
    }
    (OUTPUT_DIR / "day5_results.json").write_text(
        json.dumps(record, indent=2, allow_nan=False) + "\n", encoding="utf-8",
    )


if __name__ == "__main__":
    main()
