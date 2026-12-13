"""Compare public basis choices and retain matching-basis bits in order."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class SiftingResult:
    """A basis comparison and the resulting unverified sifted bit strings."""

    original_transmission_length: int
    matching_basis_mask: np.ndarray
    matching_basis_indices: np.ndarray
    discarded_indices: np.ndarray
    sifted_alice_key: np.ndarray
    sifted_bob_key: np.ndarray
    retained_bit_count: int
    discarded_bit_count: int
    sifting_efficiency_percent: float


def _binary_array(name: str, values: object) -> np.ndarray:
    array = np.asarray(values)
    if array.ndim != 1:
        raise ValueError(f"{name} must be a one-dimensional sequence")
    if array.size == 0:
        return array.astype(np.uint8, copy=True)
    if not np.issubdtype(array.dtype, np.integer) or np.issubdtype(array.dtype, np.bool_):
        raise TypeError(f"{name} must contain integers 0 or 1")
    if not np.isin(array, (0, 1)).all():
        raise ValueError(f"{name} may contain only 0 or 1")
    # Copy now so the returned sifting operation never aliases caller memory.
    return array.astype(np.uint8, copy=True)


def sift_keys(
    alice_bits: object,
    alice_bases: object,
    bob_bits: object,
    bob_bases: object,
) -> SiftingResult:
    """Keep bits only where Alice's and Bob's bases match.

    BB84 basis sifting publicly compares bases, not private bit values. Every
    mismatched-basis position is discarded even when the measured bits happen
    to be equal. Retained bits preserve their original transmission order.
    """
    arrays = {
        "alice_bits": _binary_array("alice_bits", alice_bits),
        "alice_bases": _binary_array("alice_bases", alice_bases),
        "bob_bits": _binary_array("bob_bits", bob_bits),
        "bob_bases": _binary_array("bob_bases", bob_bases),
    }
    lengths = {len(array) for array in arrays.values()}
    if len(lengths) != 1:
        raise ValueError("Alice's bits/bases and Bob's bits/bases must all have matching lengths")

    a_bits = arrays["alice_bits"]
    a_bases = arrays["alice_bases"]
    b_bits = arrays["bob_bits"]
    b_bases = arrays["bob_bases"]
    matching_mask = a_bases == b_bases
    matching_indices = np.flatnonzero(matching_mask)
    discarded_indices = np.flatnonzero(~matching_mask)
    retained_count = int(matching_indices.size)
    discarded_count = int(discarded_indices.size)
    original_length = len(a_bits)
    efficiency = 100.0 * retained_count / original_length if original_length else 0.0

    return SiftingResult(
        original_transmission_length=original_length,
        matching_basis_mask=matching_mask.copy(),
        matching_basis_indices=matching_indices,
        discarded_indices=discarded_indices,
        sifted_alice_key=a_bits[matching_mask].copy(),
        sifted_bob_key=b_bits[matching_mask].copy(),
        retained_bit_count=retained_count,
        discarded_bit_count=discarded_count,
        sifting_efficiency_percent=efficiency,
    )
