"""Run the Day 6 public sample audit and save simulator evidence."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

from qiskit_aer import AerSimulator

from q_sentinel.auditor import AuditResult, audit_sifted_keys
from q_sentinel.protocol import BB84SessionResult, run_ideal_bb84_session
from q_sentinel.visualization import save_day6_figures

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "outputs" / "day6"
TEACHING_SEED = 60016
SWEEP_SEED = 51024


def _write_csv(name: str, rows: list[dict]) -> None:
    with (OUTPUT_DIR / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _audit_fields(audit: AuditResult) -> dict:
    return {
        "sifted_bits": audit.original_sifted_key_length,
        "sample_size": audit.verification_sample_size,
        "sample_mismatches": audit.sample_mismatch_count,
        "sample_qber": audit.sample_qber,
        "threshold": audit.threshold,
        "remaining_candidate_bits": audit.candidate_key_length,
        "decision": audit.decision.value,
        "reason": audit.reason,
    }


def _teaching_example(backend: AerSimulator) -> dict:
    session = run_ideal_bb84_session(16, seed=TEACHING_SEED, backend=backend)
    audit = session.audit
    assert audit is not None
    indices = set(audit.verification_indices)
    rows = [
        {
            "sifted_position": index + 1,
            "private_teaching_alice_bit": int(alice),
            "private_teaching_bob_bit": int(bob),
            "publicly_revealed_and_removed": index in indices,
            "public_sample_mismatch": bool(alice != bob) if index in indices else None,
        }
        for index, (alice, bob) in enumerate(zip(
            session.sifting.sifted_alice_key, session.sifting.sifted_bob_key, strict=True,
        ))
    ]
    print("Private simulator-only teaching table. Only the disclosed positions enter the public audit.")
    print("Sifted position | Alice bit | Bob bit | Disclosed and removed | Public sample mismatch")
    for row in rows:
        print(" | ".join("-" if value is None else str(value) for value in row.values()))
    fields = _audit_fields(audit)
    print("Teaching audit", fields)
    _write_csv("day6_educational_verification.csv", rows)
    return {
        **fields,
        "simulator_only": True,
        "seed": TEACHING_SEED,
        "audit_seed": session.audit_seed,
        "selected_positions_one_based": [index + 1 for index in audit.verification_indices],
        "rows": rows,
    }


def _compare_sample_sizes(session: BB84SessionResult) -> list[dict]:
    # Keep the attacked sifted keys fixed. Only the number of sampled bits changes.
    rows = []
    for size in (8, 32, 128, 256):
        audit = audit_sifted_keys(
            session.sifting.sifted_alice_key,
            session.sifting.sifted_bob_key,
            sample_size=size,
            seed=session.audit_seed,
        )
        rows.append({
            **_audit_fields(audit),
            "simulator_only_full_sifted_mismatch_rate": session.simulator_full_sifted_mismatch_rate,
        })
    return rows


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    backend = AerSimulator()
    teaching = _teaching_example(backend)
    comparison = []
    for probability in (0.0, 0.25, 0.5, 0.75, 1.0):
        session = run_ideal_bb84_session(
            1024, seed=SWEEP_SEED, interception_probability=probability, backend=backend,
        )
        assert session.audit is not None and session.eve is not None
        row = {
            "transmitted_signals": session.alice.n_qubits,
            "interception_probability": probability,
            "intercepted_count": session.eve.intercepted_count,
            **_audit_fields(session.audit),
            "simulator_only_full_sifted_mismatch_rate": session.simulator_full_sifted_mismatch_rate,
            "theoretical_error_rate": probability / 4,
        }
        comparison.append(row)
        print("Sweep", row)

    # The last session is the full-interception run. Re-audit its actual outcomes.
    sample_sizes = _compare_sample_sizes(session)
    for row in sample_sizes:
        print("Sample size comparison", row)
    decisions = dict(Counter(row["decision"] for row in comparison))
    print("Sweep decision counts", decisions)
    _write_csv("day6_audit_comparison.csv", comparison)
    _write_csv("day6_sample_size_comparison.csv", sample_sizes)
    _write_csv("day6_decision_summary.csv", [
        {"decision": decision, "runs": decisions.get(decision, 0)}
        for decision in ("BELOW_THRESHOLD", "ABORT", "INCONCLUSIVE")
    ])
    figures = save_day6_figures(comparison, OUTPUT_DIR)
    record = {
        "rate_unit": "fraction (0.11 = 11%)",
        "channel": "Ideal AerSimulator with optional intercept-resend",
        "teaching_verification": teaching,
        "sweep_seed": SWEEP_SEED,
        "sweep_audit_seed": session.audit_seed,
        "audit_comparison": comparison,
        "full_interception_sample_size_comparison": sample_sizes,
        "sweep_decision_counts": decisions,
        "figures": figures,
    }
    (OUTPUT_DIR / "day6_results.json").write_text(
        json.dumps(record, indent=2, allow_nan=False) + "\n", encoding="utf-8",
    )


if __name__ == "__main__":
    main()
