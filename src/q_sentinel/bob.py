"""Bob's independent basis choices and one-shot quantum receiver."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.random import Generator
from qiskit import ClassicalRegister, QuantumCircuit, transpile
from qiskit.providers import BackendV2
from qiskit_aer import AerSimulator

from q_sentinel.circuits import STATES, prepare_bb84_state


@dataclass(frozen=True)
class BobReception:
    """Bob's selected bases, one measured bit per signal, and evidence."""

    selected_bases: np.ndarray
    measured_bits: np.ndarray
    measurement_circuits: tuple[QuantumCircuit, ...]
    measurement_counts: tuple[dict[str, int], ...]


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


def validate_signal_circuits(circuits: Sequence[QuantumCircuit]) -> tuple[QuantumCircuit, ...]:
    if isinstance(circuits, (str, bytes)) or not isinstance(circuits, Sequence):
        raise TypeError("circuits must be a non-empty sequence of QuantumCircuit objects")
    if len(circuits) == 0:
        raise ValueError("circuits must not be empty")

    checked = tuple(circuits)
    for index, circuit in enumerate(checked):
        if not isinstance(circuit, QuantumCircuit):
            raise TypeError(f"circuits[{index}] must be a Qiskit QuantumCircuit")
        if circuit.num_qubits != 1:
            raise ValueError(f"circuits[{index}] must contain exactly one qubit")
        if circuit.num_clbits != 0:
            raise ValueError(f"circuits[{index}] must not already contain classical bits")
        if "measure" in circuit.count_ops():
            raise ValueError(f"circuits[{index}] must not already contain measurements")
    return checked


def _validate_bases(bases: object, expected_length: int) -> np.ndarray:
    basis_array = np.asarray(bases)
    if basis_array.ndim != 1:
        raise ValueError("bases must be a one-dimensional sequence")
    if basis_array.size != expected_length:
        raise ValueError("number of bases must match number of received circuits")
    if not np.issubdtype(basis_array.dtype, np.integer) or np.issubdtype(basis_array.dtype, np.bool_):
        raise TypeError("bases must contain integers 0 (Z) or 1 (X)")
    if not np.isin(basis_array, (0, 1)).all():
        raise ValueError("bases may contain only 0 (Z) or 1 (X)")
    return basis_array.astype(np.uint8, copy=True)


def generate_bob_bases(
    n_qubits: int,
    *,
    seed: int | None = None,
    rng: Generator | None = None,
) -> np.ndarray:
    """Independently draw Bob's bases (0=Z, 1=X) from NumPy.

    Pass either a seed or an existing Generator. A shared Generator can be
    injected when Alice and Bob are simulated in one process; do not create
    Bob's generator from Alice's seed, since that can repeat her sequence.
    """
    n_qubits = _validate_n_qubits(n_qubits)
    seed = _validate_seed(seed)
    if rng is not None and seed is not None:
        raise ValueError("provide either seed or rng, not both")
    if rng is not None and not isinstance(rng, Generator):
        raise TypeError("rng must be a numpy.random.Generator")

    generator = rng if rng is not None else np.random.default_rng(seed)
    return generator.integers(0, 2, size=n_qubits, dtype=np.uint8)


def build_measurement_circuit(
    received_circuit: QuantumCircuit, basis: int, *, receiver: str = "bob",
) -> QuantumCircuit:
    """Copy one Alice circuit, add Bob's basis change and one measurement.

    The barrier marks the boundary between the received state preparation and
    Bob's measurement stage. In the X basis, H rotates the state to Z before
    the ordinary computational-basis measurement.
    """
    circuit = validate_signal_circuits((received_circuit,))[0].copy()
    basis_array = _validate_bases([basis], 1)
    basis_value = int(basis_array[0])

    register = ClassicalRegister(1, receiver)
    circuit.add_register(register)
    circuit.barrier(label=f"{receiver.capitalize()} measurement")
    if basis_value == 1:
        circuit.h(0)
    circuit.measure(0, register[0])
    return circuit


def build_measurement_circuits(
    received_circuits: Sequence[QuantumCircuit],
    bases: object,
    *,
    receiver: str = "bob",
) -> tuple[QuantumCircuit, ...]:
    """Build a copied measurement circuit for every received signal."""
    circuits = validate_signal_circuits(received_circuits)
    basis_array = _validate_bases(bases, len(circuits))
    return tuple(
        build_measurement_circuit(circuit, int(basis), receiver=receiver)
        for circuit, basis in zip(circuits, basis_array, strict=True)
    )


def _run_measurements(
    measurement_circuits: Sequence[QuantumCircuit],
    *,
    shots: int,
    simulator_seed: int | None,
    backend: BackendV2 | None,
) -> tuple[tuple[QuantumCircuit, ...], tuple[dict[str, int], ...]]:
    if isinstance(shots, bool) or not isinstance(shots, (int, np.integer)):
        raise TypeError("shots must be a positive integer")
    if shots <= 0:
        raise ValueError("shots must be greater than zero")
    simulator_seed = _validate_seed(simulator_seed)
    simulator = backend if backend is not None else AerSimulator()
    if not isinstance(simulator, BackendV2):
        raise TypeError("backend must be a Qiskit BackendV2 simulator")
    run_options: dict[str, int] = {"shots": int(shots)}
    if simulator_seed is not None:
        run_options["seed_simulator"] = simulator_seed
    executed = list(measurement_circuits)
    noise_model = simulator.options.noise_model if isinstance(simulator, AerSimulator) else None
    if noise_model is not None and not noise_model.is_ideal():
        # Keep native X and H instructions so Aer can attach the gate errors.
        # Level zero preserves the preparation/measurement barrier and gates.
        executed = transpile(
            executed, simulator, optimization_level=0, num_processes=1, seed_transpiler=0,
        )
    result = simulator.run(executed, **run_options).result()
    counts = tuple(result.get_counts(index) for index in range(len(executed)))
    return tuple(executed), counts


def measure_message(
    received_circuits: Sequence[QuantumCircuit],
    bases: object,
    *,
    simulator_seed: int | None = None,
    backend: BackendV2 | None = None,
    receiver: str = "bob",
) -> BobReception:
    """Measure with explicitly supplied bases, using exactly one shot each.

    This helper is useful for tests and controlled demonstrations. The actual
    protocol receiver should normally be called as ``receive_message``, which
    has Bob choose his bases independently.
    """
    circuits = validate_signal_circuits(received_circuits)
    basis_array = _validate_bases(bases, len(circuits))
    measurement_circuits = build_measurement_circuits(circuits, basis_array, receiver=receiver)
    measurement_circuits, counts = _run_measurements(
        measurement_circuits,
        shots=1,
        simulator_seed=simulator_seed,
        backend=backend,
    )
    bits = np.asarray(
        [int(next(iter(item))) for item in counts],
        dtype=np.uint8,
    )
    return BobReception(
        selected_bases=basis_array,
        measured_bits=bits,
        measurement_circuits=measurement_circuits,
        measurement_counts=counts,
    )


def receive_message(
    received_circuits: Sequence[QuantumCircuit],
    *,
    basis_seed: int | None = None,
    basis_rng: Generator | None = None,
    simulator_seed: int | None = None,
    backend: BackendV2 | None = None,
) -> BobReception:
    """Let Bob choose fresh independent bases and receive Alice's circuits."""
    circuits = validate_signal_circuits(received_circuits)
    bases = generate_bob_bases(len(circuits), seed=basis_seed, rng=basis_rng)
    return measure_message(circuits, bases, simulator_seed=simulator_seed, backend=backend)


def run_basis_experiments(
    *,
    shots: int = 1024,
    simulator_seed: int | None = None,
) -> tuple[dict[str, QuantumCircuit], dict[str, dict[str, int]]]:
    """Run all four states in both bases for repeated-shot teaching only.

    The returned dictionaries contain the actual Qiskit circuits and actual
    AerSimulator counts. This experiment is distinct from receive_message,
    which always uses one shot per transmitted qubit.
    """
    experiments: dict[str, QuantumCircuit] = {}
    for state in STATES:
        preparation = prepare_bb84_state(state.name)
        for basis_name, basis in (("Z", 0), ("X", 1)):
            key = f"{state.name}_{basis_name}"
            experiments[key] = build_measurement_circuit(preparation, basis)

    _, counts = _run_measurements(
        tuple(experiments.values()),
        shots=shots,
        simulator_seed=simulator_seed,
        backend=None,
    )
    return experiments, {
        key: result for key, result in zip(experiments, counts, strict=True)
    }
