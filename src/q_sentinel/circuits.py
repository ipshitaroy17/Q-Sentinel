"""Build measured circuits for the four BB84 signal states."""

from __future__ import annotations

from dataclasses import dataclass

from qiskit import QuantumCircuit


@dataclass(frozen=True)
class BB84State:
    """A one-qubit BB84 state and the basis that reads it deterministically."""

    name: str
    ket: str
    basis: str
    expected_bit: str


STATES: tuple[BB84State, ...] = (
    BB84State("zero", "|0⟩", "Z", "0"),
    BB84State("one", "|1⟩", "Z", "1"),
    BB84State("plus", "|+⟩", "X", "0"),
    BB84State("minus", "|−⟩", "X", "1"),
)


def prepare_bb84_state(state_name: str) -> QuantumCircuit:
    """Prepare one of the four BB84 states without measuring it.

    Qiskit starts a qubit in |0⟩. X flips |0⟩ and |1⟩. H changes the
    computational basis to the diagonal basis, making |+⟩ and |−⟩.
    """
    if state_name not in {state.name for state in STATES}:
        raise ValueError(f"Unknown state {state_name!r}; choose one of: zero, one, plus, minus")

    state = next(item for item in STATES if item.name == state_name)
    circuit = QuantumCircuit(1, name=f"{state.name} in {state.basis}")

    if state_name in {"one", "minus"}:
        # X flips the starting |0⟩ to |1⟩ (for |1⟩ and |−⟩).
        circuit.x(0)

    if state_name in {"plus", "minus"}:
        # H creates |+⟩ from |0⟩ and |−⟩ from |1⟩.
        circuit.h(0)

    return circuit


def state_name_for_bit_and_basis(bit: int, basis: int) -> str:
    """Map bit/basis integers (0=Z, 1=X) to one of the four BB84 labels."""
    if bit not in (0, 1) or basis not in (0, 1):
        raise ValueError("bit and basis must each be 0 or 1")
    return {
        (0, 0): "zero",
        (1, 0): "one",
        (0, 1): "plus",
        (1, 1): "minus",
    }[(int(bit), int(basis))]


def build_state_circuit(state_name: str) -> QuantumCircuit:
    """Prepare one BB84 state and measure it in its matching basis.

    Applying H immediately before a Z measurement performs an X-basis
    measurement, because H maps |+⟩ to |0⟩ and |−⟩ to |1⟩.
    """
    state = next((item for item in STATES if item.name == state_name), None)
    if state is None:
        raise ValueError(f"Unknown state {state_name!r}; choose one of: zero, one, plus, minus")

    preparation = prepare_bb84_state(state_name)
    circuit = QuantumCircuit(1, 1, name=f"{state.name} in {state.basis}")
    circuit.compose(preparation, inplace=True)

    if state.basis == "X":
        # Rotate the diagonal (X) basis to the computational (Z) basis.
        circuit.h(0)

    circuit.measure(0, 0)
    return circuit
