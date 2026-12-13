"""Measure BB84 error rates under custom Aer hardware noise."""

from collections import Counter
import csv
import json
from pathlib import Path

from q_sentinel.noise import NOISY_GATES, NoiseConfig, build_noise_model
from q_sentinel.protocol import BB84SessionResult, run_ideal_bb84_session
from q_sentinel.visualization import save_day7_figures

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "outputs" / "day7"


def _write_csv(name: str, rows: list[dict]) -> None:
    with (OUTPUT_DIR / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _gate_count(circuit) -> int:
    counts = circuit.count_ops()
    return sum(counts.get(gate, 0) for gate in NOISY_GATES)


def _operation_totals(circuits) -> dict[str, int]:
    totals = Counter()
    for circuit in circuits:
        totals.update(circuit.count_ops())
    return dict(totals)


def _experiment(label: str, level: float, seed: int, eve_probability: float,
                config: NoiseConfig) -> tuple[dict, BB84SessionResult]:
    session = run_ideal_bb84_session(
        1024, seed=seed, interception_probability=eve_probability, noise=config,
    )
    audit, eve = session.audit, session.eve
    assert audit is not None and eve is not None
    prediction = None
    if eve_probability == 0 and audit.original_sifted_key_length:
        # Each depolarizing gate shrinks the bit bias by (1-d). Readout
        # shrinks the remaining bias by (1-2r). Condition on the actual gates.
        d, r = config.gate_depolarizing, config.readout_flip
        errors = [
            (1 - (1 - 2 * r) * (1 - d) ** _gate_count(session.bob.measurement_circuits[i])) / 2
            for i in session.sifting.matching_basis_indices
        ]
        prediction = sum(errors) / len(errors)
    elif eve_probability == 1 and not config.enabled:
        prediction = 0.25  # Half of Eve's bases differ, and half of those bits disagree.
    row = {
        "scenario": label,
        "setting": level,
        "root_seed": seed,
        "eve_simulator_seed": session.eve_simulator_seed,
        "bob_simulator_seed": session.simulator_seed,
        "audit_seed": session.audit_seed,
        "transmitted": session.alice.n_qubits,
        "gate_depolarizing": config.gate_depolarizing,
        "readout_flip": config.readout_flip,
        "eve_probability": eve_probability,
        "intercepted": eve.intercepted_count,
        "sifted": audit.original_sifted_key_length,
        "sample_size": audit.verification_sample_size,
        "sample_mismatches": audit.sample_mismatch_count,
        "sample_qber": audit.sample_qber,
        "full_sifted_error_simulator_only": session.simulator_full_sifted_mismatch_rate,
        "theoretical_expected_error": prediction,
        "remaining_candidate_bits": audit.candidate_key_length,
        "threshold": audit.threshold,
        "decision": audit.decision.value,
    }
    print(f"{label} ({level:.0%}): {audit.sample_mismatch_count}/{audit.verification_sample_size} "
          f"QBER={audit.sample_qber:.2%}, full={session.simulator_full_sifted_mismatch_rate:.2%}, "
          f"{audit.decision.value}", flush=True)
    return row, session


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    scenarios = []
    for seed, (label, level, probability) in enumerate((
        ("Ideal", 0.0, 0.0), ("Noise only", 0.02, 0.0),
        ("Eve only", 0.0, 1.0), ("Combined", 0.02, 1.0),
    ), 71001):
        row, session = _experiment(label, level, seed, probability, NoiseConfig(level, level))
        scenarios.append(row)
    # The final scenario has executions on both legs.
    assert session.eve is not None and session.noise is not None
    eve_circuits = session.eve.measurement_circuits
    bob_circuits = session.bob.measurement_circuits
    position = max(range(len(bob_circuits)), key=lambda i: (
        _gate_count(eve_circuits[i]) + _gate_count(bob_circuits[i]),
    ))
    representatives = {"noisy_eve_circuit": eve_circuits[position], "noisy_bob_circuit": bob_circuits[position]}
    config_summary = {
        "parameters_are_fractions": True,
        "gate_noise_instructions": list(NOISY_GATES),
        "readout_matrix": "[[1-r, r], [r, 1-r]]",
        "execution_legs": ["Eve (intercepted signals only)", "Bob (all signals)"],
        "shots_per_circuit": 1,
        "noisy_transpiler_optimization_level": 0,
        "verification_fraction": 0.25,
        "illustrative_abort_threshold": 0.11,
        "representative_position_one_based": position + 1,
        "representative_instructions": {
            name: [item.operation.name for item in circuit.data]
            for name, circuit in representatives.items()
        },
        "combined_executed_batch_operations": {
            "eve": _operation_totals(eve_circuits), "bob": _operation_totals(bob_circuits),
        },
        "combined_aer_noise_model": build_noise_model(session.noise).to_dict(),
    }

    intensity = [
        _experiment("Noise intensity", level, seed, 0.0, NoiseConfig(level, level))[0]
        for seed, level in enumerate((0.0, 0.01, 0.02, 0.05, 0.10, 0.15), 72001)
    ]
    types = []
    for index, level in enumerate((0.02, 0.05)):
        for offset, (label, config) in enumerate((
            ("Gate only", NoiseConfig(level, 0)), ("Readout only", NoiseConfig(0, level)),
            ("Combined", NoiseConfig(level, level)),
        )):
            types.append(_experiment(label, level, 73001 + 3 * index + offset, 0.0, config)[0])

    _write_csv("day7_scenario_comparison.csv", scenarios)
    _write_csv("day7_noise_intensity.csv", intensity)
    _write_csv("day7_noise_type_comparison.csv", types)
    figures = save_day7_figures(scenarios, intensity, types, representatives, OUTPUT_DIR)
    record = {
        "rate_unit": "fraction (0.11 = 11%)",
        "noise_config": config_summary,
        "scenarios": scenarios,
        "noise_intensity": intensity,
        "noise_types": types,
        "figures": figures,
    }
    for name, data in (("day7_results.json", record), ("day7_noise_config.json", config_summary)):
        (OUTPUT_DIR / name).write_text(
            json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8",
        )


if __name__ == "__main__":
    main()
