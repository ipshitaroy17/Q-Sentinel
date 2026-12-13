"""Tests for Day 1's four state preparations and matching-basis measurements."""

import pytest

from q_sentinel.circuits import STATES, build_state_circuit
from q_sentinel.simulation import run_demo


@pytest.mark.parametrize("state", STATES, ids=lambda state: state.name)
def test_matching_basis_measurement_is_deterministic(state):
    """An ideal simulator always returns the prepared bit in the same basis."""
    counts = run_demo(shots=64)[state.name]
    assert counts == {state.expected_bit: 64}


def test_invalid_state_name_has_a_clear_error():
    with pytest.raises(ValueError, match="Unknown state"):
        build_state_circuit("bell")


def test_all_circuits_include_one_measurement():
    for state in STATES:
        circuit = build_state_circuit(state.name)
        assert circuit.num_qubits == 1
        assert circuit.num_clbits == 1
        assert circuit.count_ops()["measure"] == 1
