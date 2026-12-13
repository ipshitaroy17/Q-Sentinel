"""Alice's private random bits, basis choices, and encoded qubit circuits."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.random import Generator
from qiskit import QuantumCircuit

from q_sentinel.circuits import prepare_bb84_state, state_name_for_bit_and_basis


@dataclass(frozen=True)
class AliceTransmission:
    """Alice's source data and one unmeasured circuit per transmitted qubit.

    ``original_bits`` and ``selected_bases`` are Alice's private records.
    They are included in this teaching object so the learner can inspect how
    she encoded each signal; a real protocol does not publish the bit values.
    """

    original_bits: np.ndarray
    selected_bases: np.ndarray
    circuits: tuple[QuantumCircuit, ...]

    @property
    def n_qubits(self) -> int:
        """Number of one-qubit signals in the transmission batch."""
        return len(self.original_bits)


def _validate_n_qubits(n_qubits: int) -> int:
    if isinstance(n_qubits, (bool, np.bool_)) or not isinstance(n_qubits, (int, np.integer)):
        raise TypeError("n_qubits must be a positive integer")
    if n_qubits <= 0:
        raise ValueError("n_qubits must be greater than zero")
    return int(n_qubits)


def _validate_seed(seed: int | None) -> int | None:
    if seed is None:
        return None
    if isinstance(seed, (bool, np.bool_)) or not isinstance(seed, (int, np.integer)):
        raise TypeError("seed must be a non-negative integer or None")
    if seed < 0:
        raise ValueError("seed must be a non-negative integer or None")
    return int(seed)


def generate_random_bits(n_qubits: int, rng: Generator) -> np.ndarray:
    """Draw ``n_qubits`` independent binary values from a shared NumPy RNG."""
    n_qubits = _validate_n_qubits(n_qubits)
    if not isinstance(rng, Generator):
        raise TypeError("rng must be a numpy.random.Generator")
    return rng.integers(0, 2, size=n_qubits, dtype=np.uint8)


def generate_random_bases(n_qubits: int, rng: Generator) -> np.ndarray:
    """Draw independent basis choices: 0 means Z, and 1 means X."""
    n_qubits = _validate_n_qubits(n_qubits)
    if not isinstance(rng, Generator):
        raise TypeError("rng must be a numpy.random.Generator")
    return rng.integers(0, 2, size=n_qubits, dtype=np.uint8)


def encode_message(bits: object, bases: object) -> AliceTransmission:
    """Encode matching 1-D bit and basis arrays into unmeasured circuits.

    A single qubit starts in |0⟩. The shared Day 1 preparation helper applies
    X and/or H as required; these transmitted circuits deliberately have no
    classical bits and no measurement operations.
    """
    bit_array = np.asarray(bits)
    basis_array = np.asarray(bases)

    if bit_array.ndim != 1 or basis_array.ndim != 1:
        raise ValueError("bits and bases must be one-dimensional sequences")
    if bit_array.size == 0 or basis_array.size == 0:
        raise ValueError("bits and bases must not be empty")
    if bit_array.size != basis_array.size:
        raise ValueError("bits and bases must have the same length")
    if not np.issubdtype(bit_array.dtype, np.integer) or np.issubdtype(bit_array.dtype, np.bool_):
        raise TypeError("bits must contain integers 0 or 1")
    if not np.issubdtype(basis_array.dtype, np.integer) or np.issubdtype(basis_array.dtype, np.bool_):
        raise TypeError("bases must contain integers 0 (Z) or 1 (X)")
    if not np.isin(bit_array, (0, 1)).all():
        raise ValueError("bits may contain only 0 or 1")
    if not np.isin(basis_array, (0, 1)).all():
        raise ValueError("bases may contain only 0 (Z) or 1 (X)")

    # Copy arrays so later edits to the caller's lists cannot silently change
    # which private bit/basis pair each circuit represents.
    bit_array = bit_array.astype(np.uint8, copy=True)
    basis_array = basis_array.astype(np.uint8, copy=True)
    circuits = tuple(
        prepare_bb84_state(state_name_for_bit_and_basis(int(bit), int(basis)))
        for bit, basis in zip(bit_array, basis_array, strict=True)
    )
    return AliceTransmission(bit_array, basis_array, circuits)


def create_alice_transmission(
    n_qubits: int = 256,
    seed: int | None = None,
) -> AliceTransmission:
    """Generate Alice's bits/bases and encode them using one seeded RNG.

    Reusing one generator for both arrays makes the random draws separate
    successive draws from the same pseudorandom stream. Supplying the same
    seed and length reproduces both arrays and every encoded circuit.
    """
    n_qubits = _validate_n_qubits(n_qubits)
    seed = _validate_seed(seed)
    rng = np.random.default_rng(seed)
    bits = generate_random_bits(n_qubits, rng)
    bases = generate_random_bases(n_qubits, rng)
    return encode_message(bits, bases)
