"""Check Eve's forwarding and actual quantum measurements."""

import numpy as np
import pytest
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector

from q_sentinel.alice import create_alice_transmission, encode_message
from q_sentinel.eve import intercept_resend


def test_no_interceptions_skip_measurement(monkeypatch):
    circuits = create_alice_transmission(8, seed=11).circuits

    def unexpected_measurement(*args, **kwargs):
        pytest.fail("Eve submitted a measurement without any interceptions")

    monkeypatch.setattr("q_sentinel.eve.measure_message", unexpected_measurement)
    for probability in (0, 1e-12):
        result = intercept_resend(circuits, probability, seed=7)
        assert all(a is b for a, b in zip(result.forwarded_circuits, circuits, strict=True))
        assert not result.interception_mask.any()
        assert result.intercepted_count == 0
        assert result.passed_count == 8
        assert result.observed_interception_fraction == 0
        assert result.selected_bases.size == result.measured_bits.size == 0
        assert result.measurement_circuits == result.measurement_counts == ()


def test_forced_matching_bases_reproduce_all_four_states_with_one_shot():
    bits, bases = [0, 1, 0, 1], [0, 0, 1, 1]
    circuits = encode_message(bits, bases).circuits
    result = intercept_resend(circuits, 1, forced_bases=bases, simulator_seed=71)
    assert result.intercepted_count == 4 and result.passed_count == 0
    np.testing.assert_array_equal(result.intercepted_indices, [0, 1, 2, 3])
    np.testing.assert_array_equal(result.measured_bits, bits)
    assert result.measurement_counts == ({"0": 1}, {"1": 1}, {"0": 1}, {"1": 1})
    assert all(c.count_ops()["measure"] == 1 for c in result.measurement_circuits)
    for original, forwarded in zip(circuits, result.forwarded_circuits, strict=True):
        assert forwarded is not original
        assert forwarded.num_clbits == 0
        assert Statevector.from_instruction(forwarded).equiv(Statevector.from_instruction(original))


def test_partial_interception_is_reproducible_and_preserves_signal_order():
    circuits = create_alice_transmission(64, seed=21).circuits
    snapshots = [c.copy() for c in circuits]
    first = intercept_resend(circuits, 0.5, seed=34, simulator_seed=81)
    second = intercept_resend(circuits, 0.5, seed=34, simulator_seed=81)
    assert 0 < first.intercepted_count < len(circuits)
    np.testing.assert_array_equal(first.interception_mask, second.interception_mask)
    np.testing.assert_array_equal(first.intercepted_indices, np.flatnonzero(first.interception_mask))
    np.testing.assert_array_equal(first.selected_bases, second.selected_bases)
    np.testing.assert_array_equal(first.measured_bits, second.measured_bits)
    assert first.forwarded_circuits == second.forwarded_circuits
    assert list(circuits) == snapshots
    labels = (("0", "1"), ("+", "-"))
    for offset, index in enumerate(first.intercepted_indices):
        bit, basis = first.measured_bits[offset], first.selected_bases[offset]
        expected = Statevector.from_label(labels[basis][bit])
        actual = Statevector.from_instruction(first.forwarded_circuits[index])
        assert actual.equiv(expected)
    for index in np.flatnonzero(~first.interception_mask):
        assert first.forwarded_circuits[index] is circuits[index]


@pytest.mark.parametrize("probability", [-0.01, 1.01, np.nan, np.inf, -np.inf, True, "0.5", None])
def test_invalid_probability(probability):
    with pytest.raises((TypeError, ValueError), match="interception_probability"):
        intercept_resend([QuantumCircuit(1)], probability)


@pytest.mark.parametrize("circuits", [[], [object()], [QuantumCircuit(2)], [QuantumCircuit(1, 1)]])
def test_invalid_circuits_rejected_even_when_eve_disabled(circuits):
    with pytest.raises((TypeError, ValueError), match="circuit"):
        intercept_resend(circuits)


@pytest.mark.parametrize("bases", [[], [0, 1], [2], [[0]]])
def test_invalid_forced_bases(bases):
    with pytest.raises((TypeError, ValueError), match="bases"):
        intercept_resend([QuantumCircuit(1)], 1, forced_bases=bases)


@pytest.mark.parametrize("seed_options", [{"seed": -1}, {"simulator_seed": True}])
def test_invalid_seeds_rejected_even_when_eve_disabled(seed_options):
    with pytest.raises((TypeError, ValueError), match="seed"):
        intercept_resend([QuantumCircuit(1)], **seed_options)
