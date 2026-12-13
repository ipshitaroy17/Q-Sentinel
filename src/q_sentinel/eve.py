"""Simulate measure-and-reprepare interception on BB84 signal circuits."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from numbers import Real

import numpy as np
from qiskit import QuantumCircuit
from qiskit.providers import BackendV2

from q_sentinel.alice import generate_random_bases
from q_sentinel.bob import BobReception, _validate_seed, measure_message, validate_signal_circuits
from q_sentinel.circuits import prepare_bb84_state, state_name_for_bit_and_basis


@dataclass(frozen=True)
class EveInterception:
    """Forwarded signals and private teaching records for intercepted positions."""

    forwarded_circuits: tuple[QuantumCircuit, ...]
    interception_probability: float
    interception_mask: np.ndarray
    intercepted_indices: np.ndarray
    selected_bases: np.ndarray
    measured_bits: np.ndarray
    measurement_circuits: tuple[QuantumCircuit, ...]
    measurement_counts: tuple[dict[str, int], ...]

    @property
    def intercepted_count(self) -> int:
        return int(self.intercepted_indices.size)

    @property
    def passed_count(self) -> int:
        return len(self.forwarded_circuits) - self.intercepted_count

    @property
    def observed_interception_fraction(self) -> float:
        return self.intercepted_count / len(self.forwarded_circuits)


def intercept_resend(
    circuits: Sequence[QuantumCircuit],
    interception_probability: float = 0.0,
    *,
    seed: int | None = None,
    simulator_seed: int | None = None,
    backend: BackendV2 | None = None,
    forced_bases: Sequence[int] | None = None,
) -> EveInterception:
    """Forward one circuit per input using only Eve's choices and outcomes.

    For controlled experiments, forced_bases supplies one basis per intercepted
    position in ascending order. The protocol uses independent random choices.
    """
    if isinstance(interception_probability, (bool, np.bool_)) or not isinstance(
        interception_probability, Real
    ):
        raise TypeError("interception_probability must be a real number")
    if not 0 <= interception_probability <= 1:
        raise ValueError("interception_probability must be finite and between 0 and 1")
    probability = float(interception_probability)
    originals = validate_signal_circuits(circuits)
    seed = _validate_seed(seed)
    simulator_seed = _validate_seed(simulator_seed)
    rng = np.random.default_rng(seed)
    # An independent draw per signal makes the intercepted count vary naturally.
    mask = rng.random(len(originals)) < probability
    indices = np.flatnonzero(mask)
    if forced_bases is not None:
        forced = np.asarray(forced_bases)
        if forced.ndim != 1 or forced.size != indices.size:
            raise ValueError("forced_bases must supply one basis per intercepted signal")

    forwarded = list(originals)
    measurement: BobReception | None = None
    if indices.size:
        bases = forced if forced_bases is not None else generate_random_bases(len(indices), rng)
        measurement = measure_message(
            tuple(originals[i] for i in indices),
            bases,
            simulator_seed=simulator_seed,
            backend=backend,
            receiver="eve",
        )
        for index, bit, basis in zip(
            indices, measurement.measured_bits, measurement.selected_bases, strict=True
        ):
            # Prepare a fresh qubit in Eve's measured state. Bob receives this
            # circuit with no classical register or measurement instruction.
            forwarded[index] = prepare_bb84_state(state_name_for_bit_and_basis(int(bit), int(basis)))

    empty = np.empty(0, dtype=np.uint8)
    return EveInterception(
        forwarded_circuits=tuple(forwarded),
        interception_probability=probability,
        interception_mask=mask,
        intercepted_indices=indices,
        selected_bases=measurement.selected_bases if measurement else empty,
        measured_bits=measurement.measured_bits if measurement else empty.copy(),
        measurement_circuits=measurement.measurement_circuits if measurement else (),
        measurement_counts=measurement.measurement_counts if measurement else (),
    )
