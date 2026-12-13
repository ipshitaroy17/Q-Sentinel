"""Classical XOR with one-use candidate bits from the educational BB84 simulator."""

from __future__ import annotations

from base64 import b64encode
from dataclasses import dataclass
from math import ceil
from numbers import Integral
from threading import Lock

import numpy as np

from q_sentinel.auditor import AuditDecision
from q_sentinel.protocol import BB84SessionResult, run_ideal_bb84_session
from q_sentinel.sifting import _binary_array

MAX_TRANSMISSION_SIGNALS = 4096


class EncryptionRejected(ValueError):
    """A demonstration policy rejected the session or message."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def text_to_bits(text: str) -> np.ndarray:
    """Encode UTF-8 and return its bits most significant first within each byte."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    return np.unpackbits(np.frombuffer(text.encode("utf-8"), dtype=np.uint8), bitorder="big")


def bits_to_bytes(bits: object) -> bytes:
    array = _binary_array("bits", bits)
    if array.size % 8:
        raise ValueError("the bit count must be a multiple of eight")
    return np.packbits(array, bitorder="big").tobytes()


def bits_to_text(bits: object) -> str:
    """Decode whole UTF-8 bytes. Invalid UTF-8 raises UnicodeDecodeError."""
    return bits_to_bytes(bits).decode("utf-8")


def _xor(bits: object, key: object) -> np.ndarray:
    data = _binary_array("message or ciphertext bits", bits)
    pad = _binary_array("key bits", key)
    if pad.size < data.size:
        raise EncryptionRejected("INSUFFICIENT_BITS", "The key is shorter than the message.")
    if pad.size != data.size:
        raise ValueError("message and key must have the same bit length")
    # A second XOR with the same pad cancels the first: (m XOR k) XOR k = m.
    return np.bitwise_xor(data, pad)


def encrypt_bits(message: object, alice_key: object) -> np.ndarray:
    return _xor(message, alice_key)


def decrypt_bits(ciphertext: object, bob_key: object) -> np.ndarray:
    return _xor(ciphertext, bob_key)


def ciphertext_to_hex(bits: object) -> str:
    return bits_to_bytes(bits).hex()


def ciphertext_to_base64(bits: object) -> str:
    return b64encode(bits_to_bytes(bits)).decode("ascii")


def estimate_transmission_size(required_bits: int) -> int:
    """Use 50% sifting, 25% disclosure, and 25% headroom within the demo limit."""
    if isinstance(required_bits, (bool, np.bool_)) or not isinstance(required_bits, Integral):
        raise TypeError("required_bits must be a non-negative integer")
    if not 0 <= required_bits <= MAX_TRANSMISSION_SIGNALS:
        raise ValueError(f"required_bits must be between 0 and {MAX_TRANSMISSION_SIGNALS}")
    estimate = ceil(int(required_bits) / (0.5 * 0.75) * 1.25)
    return min(MAX_TRANSMISSION_SIGNALS, max(64, estimate))


@dataclass(frozen=True)
class MessageResult:
    plaintext: str
    utf8_bytes: int
    required_key_bits: int
    transmitted_signals: int
    sifted_bits: int
    disclosed_bits: int
    sample_qber: float
    audit_decision: str
    initial_candidate_bits: int
    ciphertext_hex: str
    decrypted: str
    successful: bool
    message_consumed_bits: int
    consumed_bits: int
    unused_bits: int
    candidate_offset: int


class CandidateKeySession:
    """An in-memory cursor for one eligible simulator session."""

    def __init__(self, session: BB84SessionResult) -> None:
        audit = session.audit
        if audit is None:
            raise EncryptionRejected("NO_AUDIT", "A completed audit is required.")
        if audit.decision != AuditDecision.BELOW_THRESHOLD:
            raise EncryptionRejected(audit.decision.value, f"Audit decision: {audit.decision.value}.")
        if session.eve is not None and session.eve.interception_probability > 0:
            raise EncryptionRejected("EVE_ENABLED", "Disable Eve for the teaching encryption demo.")
        if (session.noise is not None and session.noise.enabled) or not session.ideal_execution:
            raise EncryptionRejected("NON_IDEAL_BACKEND", "The demo requires ideal Aer execution with noise disabled.")
        if audit.candidate_keys is None or audit.sample_qber is None:
            raise EncryptionRejected("NO_CANDIDATE_KEY", "The audit did not provide candidate bits.")
        alice, bob = (_binary_array("candidate bits", key) for key in audit.candidate_keys)
        if not np.array_equal(alice, bob):
            raise EncryptionRejected("KEY_MISMATCH", "Alice's and Bob's candidate bits differ.")
        if alice.size == 0 or alice.size != audit.candidate_key_length:
            raise EncryptionRejected("NO_CANDIDATE_KEY", "The candidate bit count is inconsistent with the audit.")
        if not session._message_key_claim.acquire(blocking=False):
            raise EncryptionRejected("ALREADY_CLAIMED", "This BB84 session already has a message consumer.")

        self._alice, self._bob = alice, bob
        self._cursor = 0
        self._lock = Lock()
        self._transmitted_signals = session.sifting.original_transmission_length
        self._audit = audit

    @property
    def original_bits(self) -> int:
        return int(self._alice.size)

    @property
    def consumed_bits(self) -> int:
        return self._cursor

    @property
    def unused_bits(self) -> int:
        return self.original_bits - self.consumed_bits

    def encrypt_message(self, plaintext: str) -> MessageResult:
        bits = text_to_bits(plaintext)
        return self._encrypt_text_bits(plaintext, bits)

    def _encrypt_text_bits(self, plaintext: str, bits: np.ndarray) -> MessageResult:
        needed = int(bits.size)
        with self._lock:
            if needed > self.unused_bits:
                raise EncryptionRejected(
                    "INSUFFICIENT_BITS", f"Message needs {needed} candidate bits, but only {self.unused_bits} remain.",
                )
            start = self._cursor
            end = start + needed
            # Reserve first so a bit passed to XOR is never handed out again.
            self._cursor = end
            ciphertext = encrypt_bits(bits, self._alice[start:end])
            recovered = bits_to_text(decrypt_bits(ciphertext, self._bob[start:end]))
            return MessageResult(
                plaintext=plaintext, utf8_bytes=needed // 8, required_key_bits=needed,
                transmitted_signals=self._transmitted_signals,
                sifted_bits=self._audit.original_sifted_key_length,
                disclosed_bits=self._audit.verification_sample_size,
                sample_qber=self._audit.sample_qber, audit_decision=self._audit.decision.value,
                initial_candidate_bits=self.original_bits, ciphertext_hex=ciphertext_to_hex(ciphertext),
                decrypted=recovered, successful=recovered == plaintext, message_consumed_bits=needed,
                consumed_bits=end, unused_bits=self.unused_bits, candidate_offset=start,
            )


def run_message_demo(
    plaintext: str, *, transmission_size: int | None = None, seed: int | None = None,
) -> MessageResult:
    """Run an ideal Aer session for one message, with a clear shortage error on low yield."""
    bits = text_to_bits(plaintext)
    size = estimate_transmission_size(bits.size) if transmission_size is None else transmission_size
    if isinstance(size, (bool, np.bool_)) or not isinstance(size, Integral):
        raise TypeError("transmission_size must be an integer")
    if not 1 <= size <= MAX_TRANSMISSION_SIGNALS:
        raise ValueError(f"transmission_size must be between 1 and {MAX_TRANSMISSION_SIGNALS}")
    if bits.size > size:
        raise EncryptionRejected("INSUFFICIENT_BITS", "The message needs more bits than the number of signals.")
    session = run_ideal_bb84_session(int(size), seed=seed)
    return CandidateKeySession(session)._encrypt_text_bits(plaintext, bits)
