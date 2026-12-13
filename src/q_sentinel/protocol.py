"""Compose Alice, optional Eve, Bob, basis sifting, and public verification."""

from __future__ import annotations

from _thread import LockType
from dataclasses import dataclass, field
from threading import Lock

import numpy as np
from qiskit.providers import BackendV2
from qiskit_aer import AerSimulator

from q_sentinel.alice import AliceTransmission, create_alice_transmission
from q_sentinel.auditor import (
    DEFAULT_ABORT_THRESHOLD, DEFAULT_VERIFICATION_FRACTION, AuditResult, audit_sifted_keys,
)
from q_sentinel.bob import BobReception, receive_message
from q_sentinel.eve import EveInterception, intercept_resend
from q_sentinel.noise import NoiseConfig, make_aer_backend
from q_sentinel.sifting import SiftingResult, sift_keys


@dataclass(frozen=True)
class BB84SessionResult:
    """Simulator records and a separate public sample audit."""

    seed: int | None
    alice_seed: int
    bob_seed: int
    simulator_seed: int
    alice: AliceTransmission
    bob: BobReception
    sifting: SiftingResult
    # For simulator analysis only. Bob receives only the forwarded circuits.
    eve: EveInterception | None = None
    eve_seed: int | None = None
    eve_simulator_seed: int | None = None
    audit: AuditResult | None = None
    audit_seed: int | None = None
    noise: NoiseConfig | None = None
    ideal_execution: bool = False
    # The message demo may claim this session's candidate bits once.
    _message_key_claim: LockType = field(default_factory=Lock, init=False, repr=False, compare=False)

    @property
    def simulator_full_sifted_mismatch_rate(self) -> float | None:
        """Private diagnostic across all sifted positions, including undisclosed ones."""
        alice_key = self.sifting.sifted_alice_key
        if not alice_key.size:
            return None
        return float(np.mean(alice_key != self.sifting.sifted_bob_key))

    @property
    def sifted_keys_match(self) -> bool:
        """Whether retained bits agree in the simulator."""
        return bool(np.array_equal(self.sifting.sifted_alice_key, self.sifting.sifted_bob_key))


def _validate_root_seed(seed: int | None) -> int | None:
    if seed is None:
        return None
    if isinstance(seed, (bool, np.bool_)) or not isinstance(seed, (int, np.integer)):
        raise TypeError("seed must be a non-negative integer or None")
    if seed < 0:
        raise ValueError("seed must be a non-negative integer or None")
    return int(seed)


def _independent_child_seeds(seed: int | None) -> list[int]:
    """Append an audit stream while preserving all five Day 5 streams."""
    sequence = np.random.SeedSequence(seed)
    children = sequence.spawn(6)
    child_seeds = [int(child.generate_state(1, dtype=np.uint32)[0]) for child in children]
    # SeedSequence children are distinct streams; ensure their integer seed
    # labels are unique too, for clarity in saved experiment records.
    for index in range(1, len(child_seeds)):
        while child_seeds[index] in child_seeds[:index]:
            child_seeds[index] = (child_seeds[index] + 1) % (2**32)
    return child_seeds


def run_ideal_bb84_session(
    n_signals: int = 256,
    *,
    seed: int | None = None,
    backend: BackendV2 | None = None,
    interception_probability: float = 0.0,
    verification_fraction: float = DEFAULT_VERIFICATION_FRACTION,
    sample_size: int | None = None,
    threshold: float = DEFAULT_ABORT_THRESHOLD,
    audit_seed: int | None = None,
    noise: NoiseConfig | None = None,
) -> BB84SessionResult:
    """Run BB84 with optional interception and noise on Eve's and Bob's executions."""
    if isinstance(n_signals, (bool, np.bool_)) or not isinstance(n_signals, (int, np.integer)):
        raise TypeError("n_signals must be a positive integer")
    if n_signals <= 0:
        raise ValueError("n_signals must be greater than zero")
    if noise is not None:
        if backend is not None:
            raise ValueError("provide either noise or a custom backend")
        backend = make_aer_backend(noise)
    ideal_execution = backend is None or (
        isinstance(backend, AerSimulator)
        and (backend.options.noise_model is None or backend.options.noise_model.is_ideal())
    )
    seed = _validate_root_seed(seed)
    audit_seed = _validate_root_seed(audit_seed)
    alice_seed, bob_seed, simulator_seed, eve_seed, eve_simulator_seed, derived_audit_seed = (
        _independent_child_seeds(seed)
    )
    sampling_seed = derived_audit_seed if audit_seed is None else audit_seed

    alice = create_alice_transmission(int(n_signals), seed=alice_seed)
    eve = intercept_resend(
        alice.circuits,
        interception_probability,
        seed=eve_seed,
        simulator_seed=eve_simulator_seed,
        backend=backend,
    )
    bob = receive_message(
        eve.forwarded_circuits,
        basis_seed=bob_seed,
        simulator_seed=simulator_seed,
        backend=backend,
    )
    sifting = sift_keys(
        alice.original_bits,
        alice.selected_bases,
        bob.measured_bits,
        bob.selected_bases,
    )
    audit = audit_sifted_keys(
        sifting.sifted_alice_key,
        sifting.sifted_bob_key,
        verification_fraction=verification_fraction,
        sample_size=sample_size,
        threshold=threshold,
        seed=sampling_seed,
    )
    return BB84SessionResult(
        seed=seed,
        alice_seed=alice_seed,
        bob_seed=bob_seed,
        simulator_seed=simulator_seed,
        alice=alice,
        bob=bob,
        sifting=sifting,
        eve=eve,
        eve_seed=eve_seed,
        eve_simulator_seed=eve_simulator_seed,
        audit=audit,
        audit_seed=sampling_seed,
        noise=noise,
        ideal_execution=ideal_execution,
    )
