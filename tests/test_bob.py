"""Bob receiver validation, measurement, randomness, and ideal-channel tests."""

import numpy as np
import pytest
from qiskit import QuantumCircuit

from q_sentinel.alice import create_alice_transmission
from q_sentinel.bob import (
    build_measurement_circuit,
    build_measurement_circuits,
    generate_bob_bases,
    measure_message,
    receive_message,
    run_basis_experiments,
)
from q_sentinel.circuits import STATES, prepare_bb84_state


@pytest.mark.parametrize("n_qubits", [8, 16, 128, 256, 512, 1024])
def test_bob_generates_requested_number_of_bases(n_qubits):
    bases = generate_bob_bases(n_qubits, seed=41)
    assert len(bases) == n_qubits
    assert bases.dtype == np.uint8


def test_generated_bases_are_binary_values():
    bases = generate_bob_bases(256, seed=902)
    assert set(np.unique(bases)) <= {0, 1}


def test_same_seed_reproduces_bobs_basis_sequence():
    first = generate_bob_bases(64, seed=71)
    second = generate_bob_bases(64, seed=71)
    np.testing.assert_array_equal(first, second)


def test_rng_injection_uses_the_supplied_generator():
    first = generate_bob_bases(64, rng=np.random.default_rng(72))
    second = generate_bob_bases(64, rng=np.random.default_rng(72))
    np.testing.assert_array_equal(first, second)


def test_bob_and_alice_use_distinct_random_streams():
    alice = create_alice_transmission(256, seed=3001)
    bob_bases = generate_bob_bases(256, seed=4001)
    assert not np.array_equal(alice.selected_bases, bob_bases)


def test_basis_values_map_to_z_and_x():
    bases = generate_bob_bases(256, seed=82)
    assert set(np.unique(bases)) <= {0, 1}
    assert all(("Z" if basis == 0 else "X") in {"Z", "X"} for basis in bases)


def test_z_measurement_circuit_has_classical_register_barrier_and_no_extra_h():
    received = prepare_bb84_state("zero")
    circuit = build_measurement_circuit(received, 0)
    operation_names = [instruction.operation.name for instruction in circuit.data]
    assert circuit.num_qubits == 1
    assert circuit.num_clbits == 1
    assert circuit.cregs[0].name == "bob"
    assert operation_names.count("h") == 0
    assert operation_names.index("barrier") < operation_names.index("measure")
    assert received.num_clbits == 0
    assert "measure" not in received.count_ops()


def test_x_measurement_circuit_rotates_after_barrier_and_before_measurement():
    circuit = build_measurement_circuit(prepare_bb84_state("zero"), 1)
    operation_names = [instruction.operation.name for instruction in circuit.data]
    assert operation_names.index("barrier") < operation_names.index("h") < operation_names.index("measure")
    assert circuit.count_ops()["h"] == 1


def test_measurement_circuit_building_preserves_alice_originals():
    originals = [prepare_bb84_state("minus"), prepare_bb84_state("one")]
    operation_names_before = [[item.operation.name for item in circuit.data] for circuit in originals]
    measured = build_measurement_circuits(originals, [0, 1])
    assert [[item.operation.name for item in circuit.data] for circuit in originals] == operation_names_before
    assert all(circuit.num_clbits == 0 and "measure" not in circuit.count_ops() for circuit in originals)
    assert all(circuit.num_clbits == 1 and "measure" in circuit.count_ops() for circuit in measured)


@pytest.mark.parametrize("state", STATES, ids=lambda state: state.name)
def test_matching_basis_is_deterministic_with_one_shot(state):
    basis = 0 if state.basis == "Z" else 1
    reception = measure_message(
        [prepare_bb84_state(state.name)],
        [basis],
        simulator_seed=550,
    )
    assert reception.measured_bits.tolist() == [int(state.expected_bit)]
    assert sum(reception.measurement_counts[0].values()) == 1


def test_all_mismatched_basis_experiments_are_approximately_random():
    _, results = run_basis_experiments(shots=1024, simulator_seed=617)
    mismatched_experiments = ("zero_X", "one_X", "plus_Z", "minus_Z")
    for name in mismatched_experiments:
        counts = results[name]
        assert sum(counts.values()) == 1024
        proportion_of_ones = counts.get("1", 0) / 1024
        assert 0.40 <= proportion_of_ones <= 0.60


def test_receiver_returns_one_measurement_per_received_signal():
    alice = create_alice_transmission(16, seed=3001)
    bob = receive_message(alice.circuits, basis_seed=4001, simulator_seed=5001)
    assert len(bob.selected_bases) == 16
    assert len(bob.measured_bits) == 16
    assert len(bob.measurement_circuits) == 16
    assert all(sum(counts.values()) == 1 for counts in bob.measurement_counts)


def test_ideal_end_to_end_matching_basis_is_perfect_and_mismatch_is_randomish():
    alice = create_alice_transmission(1024, seed=3024)
    bob = receive_message(alice.circuits, basis_seed=4024, simulator_seed=5024)
    matches = alice.selected_bases == bob.selected_bases
    correct = alice.original_bits == bob.measured_bits
    assert matches.any()
    assert correct[matches].all()
    mismatched_accuracy = float(correct[~matches].mean())
    assert 0.40 <= mismatched_accuracy <= 0.60


@pytest.mark.parametrize("bad_circuits", [[], [object()], [QuantumCircuit(2)], [QuantumCircuit(1, 1)]])
def test_invalid_received_circuits_are_rejected(bad_circuits):
    with pytest.raises((TypeError, ValueError)):
        receive_message(bad_circuits)


@pytest.mark.parametrize("bad_bases", [[2], [-1], [0.0], [True], [[0]]])
def test_invalid_bases_are_rejected(bad_bases):
    with pytest.raises((TypeError, ValueError)):
        measure_message([prepare_bb84_state("zero")], bad_bases)


def test_basis_count_must_match_circuit_count():
    circuits = [prepare_bb84_state("zero"), prepare_bb84_state("one")]
    with pytest.raises(ValueError, match="match number"):
        measure_message(circuits, [0])


@pytest.mark.parametrize("seed", [-1, True, 1.5, "seed"])
def test_invalid_basis_seed_is_rejected(seed):
    with pytest.raises((TypeError, ValueError), match="seed"):
        generate_bob_bases(8, seed=seed)


def test_seed_and_rng_cannot_both_be_supplied():
    with pytest.raises(ValueError, match="either seed or rng"):
        generate_bob_bases(8, seed=1, rng=np.random.default_rng(2))
