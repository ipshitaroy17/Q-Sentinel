"""Public sample verification for sifted BB84 bits."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from numbers import Integral, Real

import numpy as np

from q_sentinel.sifting import _binary_array

DEFAULT_VERIFICATION_FRACTION = 0.25
DEFAULT_ABORT_THRESHOLD = 0.11


class AuditDecision(str, Enum):
    BELOW_THRESHOLD = "BELOW_THRESHOLD"
    ABORT = "ABORT"
    INCONCLUSIVE = "INCONCLUSIVE"


@dataclass(frozen=True)
class AuditResult:
    """Sample disclosures and decision. Candidate bits are private and provisional."""

    original_sifted_key_length: int
    verification_indices: tuple[int, ...]
    revealed_alice_bits: tuple[int, ...]
    revealed_bob_bits: tuple[int, ...]
    sample_mismatch_count: int
    sample_qber: float | None
    candidate_key_length: int
    threshold: float
    decision: AuditDecision
    reason: str
    candidate_keys: tuple[tuple[int, ...], tuple[int, ...]] | None = field(
        default=None, repr=False,
    )

    @property
    def verification_sample_size(self) -> int:
        return len(self.verification_indices)


def _unit_fraction(name: str, value: float) -> float:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a real number")
    if not 0 <= value <= 1:
        raise ValueError(f"{name} must be finite and between 0 and 1")
    return float(value)


def audit_sifted_keys(
    alice_key: object,
    bob_key: object,
    *,
    verification_fraction: float = DEFAULT_VERIFICATION_FRACTION,
    sample_size: int | None = None,
    threshold: float = DEFAULT_ABORT_THRESHOLD,
    seed: int | None = None,
    rng: np.random.Generator | None = None,
) -> AuditResult:
    """Sample without replacement, compare published bits, and remove them.

    An explicit sample size overrides the fraction. Fractional counts round
    down. At least one disclosed bit and one undisclosed bit are required.
    Use a seed or supply a generator reserved for audit sampling.
    """
    fraction = _unit_fraction("verification_fraction", verification_fraction)
    threshold = _unit_fraction("threshold", threshold)
    for name, value in (("sample_size", sample_size), ("seed", seed)):
        if value is not None:
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral):
                raise TypeError(f"{name} must be a non-negative integer")
            if value < 0:
                raise ValueError(f"{name} must be a non-negative integer")
    if rng is not None and not isinstance(rng, np.random.Generator):
        raise TypeError("rng must be a numpy.random.Generator")
    if rng is not None and seed is not None:
        raise ValueError("provide either seed or rng")

    alice = _binary_array("alice_key", alice_key)
    bob = _binary_array("bob_key", bob_key)
    n = len(alice)
    if n != len(bob):
        raise ValueError("sifted keys must have equal lengths")
    requested = int(n * fraction) if sample_size is None else int(sample_size)
    generator = rng if rng is not None else np.random.default_rng(seed)

    # An impossible request reveals nothing. A sample of the whole key can be
    # compared, but leaves no undisclosed positions and is inconclusive.
    indices = np.empty(0, dtype=np.intp)
    if 0 < requested <= n:
        indices = np.sort(generator.choice(n, size=requested, replace=False))
    revealed_alice, revealed_bob = alice[indices], bob[indices]
    mismatches = int(np.count_nonzero(revealed_alice != revealed_bob))
    qber = mismatches / len(indices) if len(indices) else None
    remaining = n - len(indices)

    candidate_keys = None
    if n == 0:
        decision, reason = AuditDecision.INCONCLUSIVE, "No sifted bits are available."
    elif requested > n:
        decision, reason = AuditDecision.INCONCLUSIVE, "The requested sample exceeds the sifted key length."
    elif qber is None:
        decision, reason = AuditDecision.INCONCLUSIVE, "The verification sample contains zero bits."
    elif remaining == 0:
        decision, reason = AuditDecision.INCONCLUSIVE, "Disclosure leaves zero candidate bits."
    elif qber >= threshold:
        decision, reason = AuditDecision.ABORT, "Sample QBER meets or exceeds the configured threshold."
    else:
        decision = AuditDecision.BELOW_THRESHOLD
        reason = "Sample QBER is below the configured threshold. Candidate bits are provisional."
        keep = np.ones(n, dtype=bool)
        keep[indices] = False
        # A mask preserves the original order and excludes every public bit.
        candidate_keys = (tuple(alice[keep].tolist()), tuple(bob[keep].tolist()))

    return AuditResult(
        original_sifted_key_length=n,
        verification_indices=tuple(indices.tolist()),
        revealed_alice_bits=tuple(revealed_alice.tolist()),
        revealed_bob_bits=tuple(revealed_bob.tolist()),
        sample_mismatch_count=mismatches,
        sample_qber=qber,
        candidate_key_length=remaining,
        threshold=threshold,
        decision=decision,
        reason=reason,
        candidate_keys=candidate_keys,
    )
