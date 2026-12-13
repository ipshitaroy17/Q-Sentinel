"""Run the Day 1 circuits on Qiskit's Aer quantum simulator."""

from __future__ import annotations

from qiskit_aer import AerSimulator

from q_sentinel.circuits import STATES, build_state_circuit


def run_demo(shots: int = 1024) -> dict[str, dict[str, int]]:
    """Execute each state circuit and return the simulator's measurement counts."""
    if shots <= 0:
        raise ValueError("shots must be a positive integer")

    simulator = AerSimulator()
    circuits = [build_state_circuit(state.name) for state in STATES]
    result = simulator.run(circuits, shots=shots).result()
    return {
        state.name: result.get_counts(index)
        for index, state in enumerate(STATES)
    }
