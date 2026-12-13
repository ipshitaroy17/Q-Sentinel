"""Adapters to Aer and the audited Day 9 message workflow."""

from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import lru_cache
from hashlib import sha256
from secrets import token_urlsafe
from threading import Lock
from time import monotonic, perf_counter

from q_sentinel.bob import build_measurement_circuit, measure_message
from q_sentinel.circuits import STATES, prepare_bb84_state, state_name_for_bit_and_basis
from q_sentinel.encryption import CandidateKeySession, EncryptionRejected
from q_sentinel.eve import intercept_resend
from q_sentinel.noise import NoiseConfig, make_aer_backend
from q_sentinel.protocol import run_ideal_bb84_session

from .schemas import CircuitInput, SimulationInput, TeachingInput


class APIError(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message


_aer_lock = Lock()


@contextmanager
def aer_work():
    if not _aer_lock.acquire(blocking=False):
        raise APIError(503, "AER_BUSY", "Another experiment is running. Try again in a moment.")
    try:
        yield
    except APIError:
        raise
    except Exception:
        raise APIError(503, "AER_ERROR", "Aer could not complete the experiment. Try fewer signals or restart the local server.") from None
    finally:
        _aer_lock.release()


@lru_cache(maxsize=6)
def aer_backend(config: NoiseConfig):
    return make_aer_backend(config)


def simulate(config: SimulationInput):
    start = perf_counter()
    with aer_work():
        session = run_ideal_bb84_session(
            config.signals, seed=config.seed, interception_probability=config.interception,
            backend=aer_backend(NoiseConfig(config.gate_noise, config.readout_noise)),
            verification_fraction=config.verification, sample_size=config.sample_size, threshold=config.threshold,
        )
    audit = session.audit
    return {
        "configuration": config, "intercepted": session.eve.intercepted_count,
        "sifted": audit.original_sifted_key_length, "discarded": session.sifting.discarded_bit_count,
        "disclosed": audit.verification_sample_size, "undisclosed": audit.candidate_key_length,
        "mismatches": audit.sample_mismatch_count, "qber": audit.sample_qber,
        "full_error_simulator_only": session.simulator_full_sifted_mismatch_rate,
        "sifting_efficiency": audit.original_sifted_key_length / config.signals,
        "seconds": perf_counter() - start, "decision": audit.decision.value, "reason": audit.reason,
    }


def _state(bit, basis):
    name = state_name_for_bit_and_basis(bit, int(basis == "X"))
    return next(state.ket for state in STATES if state.name == name), prepare_bb84_state(name)


def _ops(circuit):
    return [item.operation.name for item in circuit.data]


def circuit(config: CircuitInput):
    ket, alice = _state(config.bit, config.alice)
    basis = int(config.bob == "X")
    gates = {"a": _ops(alice)}
    same_path = config.alice == config.bob and config.eve in (None, config.alice)
    result = {
        "ket": ket, "bloch": [(-1)**config.bit, 0, 0] if config.alice == "X" else [0, 0, (-1)**config.bit],
        "theory": [float(config.bit == bit) if same_path else .5 for bit in (0, 1)],
        "gates": gates,
    }
    if config.eve is None:
        gates["b"] = _ops(build_measurement_circuit(alice, basis))
    else:
        eve_basis = int(config.eve == "X")
        gates["e"] = _ops(build_measurement_circuit(alice, eve_basis, receiver="eve"))
        # The selected circuit can have two possible replacement states. Only a
        # measured outcome is used to draw a specific branch in the results.
        if config.eve == config.alice:
            _, replacement = _state(config.bit, config.eve)
            gates["b"] = _ops(build_measurement_circuit(replacement, basis))
    if isinstance(config, TeachingInput):
        originals = (alice,) * config.shots
        with aer_work():
            backend = aer_backend(NoiseConfig())
            if config.eve is not None:
                res = intercept_resend(
                    originals, 1, forced_bases=[eve_basis] * config.shots,
                    simulator_seed=config.seed, backend=backend,
                )
                originals = res.forwarded_circuits
                outcome = int(res.measured_bits[0])
                result.update(eve_outcome=outcome, replacement=_state(outcome, config.eve)[0])
                gates["replacement"] = _ops(originals[0])
                gates["e"] = _ops(res.measurement_circuits[0])
            bob_seed = None if config.seed is None else (config.seed + 1) % 2**32
            observed = measure_message(originals, [basis] * config.shots, simulator_seed=bob_seed, backend=backend)
        gates["b"] = _ops(observed.measurement_circuits[0])
        result.update(counts=[int((observed.measured_bits == bit).sum()) for bit in (0, 1)], shots=config.shots)
    return result


@dataclass
class Entry:
    expires: float
    metadata: dict
    consumer: CandidateKeySession | None
    requests: dict = field(default_factory=dict)
    messages: dict = field(default_factory=dict)
    last: dict | None = None

    def snapshot(self):
        return {**self.metadata, "last": self.last,
                "consumed": self.consumer.consumed_bits if self.consumer else 0,
                "unused": self.consumer.unused_bits if self.consumer else 0}


class Sessions:
    """Bind private data to an opaque cookie and a fixed expiry."""

    def __init__(self, ttl=1800, limit=32, clock=monotonic):
        self.ttl, self.limit, self.clock = ttl, limit, clock
        self.entries = {}
        self.lock = Lock()

    def _purge(self):
        for token, entry in list(self.entries.items()):
            if entry.expires <= self.clock():
                del self.entries[token]

    def _get(self, token):
        self._purge()
        entry = self.entries.get(token)
        if entry is None:
            raise APIError(404, "NO_SESSION", "Generate candidate material. This session is missing or expired.")
        # A fixed lifetime also bounds the browser cookie lifetime.
        return entry

    def create(self, previous, config):
        with aer_work():
            session = run_ideal_bb84_session(
                config.signals, interception_probability=1.0 if config.eve else 0.0,
                backend=aer_backend(NoiseConfig(.02, .02) if config.noise else NoiseConfig()),
            )
        try:
            consumer = CandidateKeySession(session)
            rejection = None
        except EncryptionRejected as exc:
            consumer, rejection = None, exc.code
        audit = session.audit
        metadata = {
            "signals": config.signals, "sifted": audit.original_sifted_key_length,
            "disclosed": audit.verification_sample_size, "initial": audit.candidate_key_length,
            "decision": audit.decision.value, "qber": audit.sample_qber,
            "eve": config.eve, "noise": config.noise, "eligible": consumer is not None,
            "rejection": rejection,
        }
        token = token_urlsafe(32)
        with self.lock:
            self._purge()
            if len(self.entries) >= self.limit and previous not in self.entries:
                raise APIError(503, "SESSION_LIMIT", "The local session limit is reached. Clear a session or try again later.")
            self.entries.pop(previous, None)
            self.entries[token] = Entry(self.clock() + self.ttl, metadata, consumer)
            return token, self.entries[token].snapshot()

    def current(self, token):
        with self.lock:
            return self._get(token).snapshot()

    def delete(self, token):
        with self.lock:
            self._purge()
            self.entries.pop(token, None)

    def encrypt(self, token, request):
        # Include no plaintext in logs or errors, including validation failures.
        digest = sha256(request.message.encode("utf-8")).digest()
        with self.lock:
            entry = self._get(token)
            if request.request_id in entry.requests:
                previous_digest, cipher = entry.requests[request.request_id]
                if previous_digest != digest:
                    raise APIError(409, "DUPLICATE_REQUEST", "This request ID belongs to another message.")
                return {**cipher, "state": entry.snapshot()}
            if entry.consumer is None:
                raise APIError(409, entry.metadata["rejection"], "The current audited session is ineligible. Disable the demonstration disturbances and generate fresh material.")
            try:
                result = entry.consumer.encrypt_message(request.message)
            except EncryptionRejected as exc:
                raise APIError(409, exc.code, str(exc)) from None
            message_id = token_urlsafe(18)
            cipher = {"message_id": message_id, "ciphertext_hex": result.ciphertext_hex, "utf8_bytes": result.utf8_bytes}
            # Day 9 already performed Bob's XOR. Save that actual result to
            # reveal on demand without spending a second slice of candidate bits.
            entry.messages[message_id] = {"recovered": result.decrypted, "verified": result.successful}
            entry.requests[request.request_id] = (digest, cipher)
            entry.last = cipher
            return {**cipher, "state": entry.snapshot()}

    def decrypt(self, token, message_id):
        with self.lock:
            result = self._get(token).messages.get(message_id)
            if result is None:
                raise APIError(404, "NO_MESSAGE", "This encrypted message is unavailable in the current session.")
            return result
