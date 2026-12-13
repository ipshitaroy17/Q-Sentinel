"""Tests for Alice's random choices and measurement-free encoder circuits."""

import numpy as np
import pytest
from qiskit.quantum_info import Statevector

from q_sentinel.alice import create_alice_transmission, encode_message


@pytest.mark.parametrize("n_qubits", [8, 16, 128, 256, 512, 1024])
def test_requested_transmission_lengths(n_qubits):
    transmission = create_alice_transmission(n_qubits, seed=17)
    assert transmission.n_qubits == n_qubits
    assert len(transmission.original_bits) == n_qubits
    assert len(transmission.selected_bases) == n_qubits
    assert len(transmission.circuits) == n_qubits


def test_generated_bits_and_bases_are_binary_values():
    transmission = create_alice_transmission(256, seed=82)
    assert set(np.unique(transmission.original_bits)) <= {0, 1}
    assert set(np.unique(transmission.selected_bases)) <= {0, 1}


def test_same_seed_reproduces_both_arrays_and_circuits():
    first = create_alice_transmission(32, seed=314)
    second = create_alice_transmission(32, seed=314)
    np.testing.assert_array_equal(first.original_bits, second.original_bits)
    np.testing.assert_array_equal(first.selected_bases, second.selected_bases)
    assert [circuit.data for circuit in first.circuits] == [circuit.data for circuit in second.circuits]


@pytest.mark.parametrize(
    ("bit", "basis", "label"),
    [(0, 0, "0"), (1, 0, "1"), (0, 1, "+"), (1, 1, "-")],
)
def test_each_encoding_matches_its_expected_statevector(bit, basis, label):
    circuit = encode_message([bit], [basis]).circuits[0]
    actual_state = Statevector.from_instruction(circuit)
    expected_state = Statevector.from_label(label)
    assert actual_state.equiv(expected_state)


def test_alice_transmission_circuits_have_no_measurements_or_classical_bits():
    transmission = create_alice_transmission(16, seed=9)
    for circuit in transmission.circuits:
        assert circuit.num_qubits == 1
        assert circuit.num_clbits == 0
        assert "measure" not in circuit.count_ops()


@pytest.mark.parametrize("n_qubits", [0, -1])
def test_non_positive_transmission_length_is_rejected(n_qubits):
    with pytest.raises(ValueError, match="greater than zero"):
        create_alice_transmission(n_qubits)


@pytest.mark.parametrize("n_qubits", [True, 2.5, "8"])
def test_non_integer_transmission_length_is_rejected(n_qubits):
    with pytest.raises(TypeError, match="positive integer"):
        create_alice_transmission(n_qubits)


@pytest.mark.parametrize("seed", [-1, True, 3.5, "seed"])
def test_invalid_seed_is_rejected(seed):
    with pytest.raises((TypeError, ValueError), match="seed"):
        create_alice_transmission(8, seed=seed)


def test_encoder_rejects_different_array_lengths():
    with pytest.raises(ValueError, match="same length"):
        encode_message([0, 1], [0])


def test_encoder_rejects_empty_arrays():
    with pytest.raises(ValueError, match="must not be empty"):
        encode_message([], [])


@pytest.mark.parametrize(
    ("bits", "bases", "error"),
    [([0, 2], [0, 1], "bits may contain only"), ([0, 1], [0, 3], "bases may contain only")],
)
def test_encoder_rejects_non_binary_values(bits, bases, error):
    with pytest.raises(ValueError, match=error):
        encode_message(bits, bases)


def test_encoder_rejects_non_one_dimensional_inputs():
    with pytest.raises(ValueError, match="one-dimensional"):
        encode_message([[0, 1]], [[0, 1]])
