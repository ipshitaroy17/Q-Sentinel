"""Deterministic checks for BB84 public sample verification."""

import numpy as np
import pytest

from q_sentinel.auditor import AuditDecision, audit_sifted_keys


def test_default_sample_is_reproducible_unique_and_zero_for_equal_keys():
    bits = np.arange(27) % 2
    audit = audit_sifted_keys(bits, bits, seed=44)
    assert audit == audit_sifted_keys(bits, bits, rng=np.random.default_rng(44))
    assert audit.verification_sample_size == 6
    assert len(set(audit.verification_indices)) == 6
    assert audit.sample_qber == 0
    assert audit.decision is AuditDecision.BELOW_THRESHOLD


def test_disclosed_positions_are_removed_in_order_without_mutating_inputs():
    alice = np.array([0, 0, 1, 0, 1, 1, 1, 0])
    bob = 1 - alice
    # Mirror only Alice's sampled bits. The undisclosed keys can still disagree.
    sample = audit_sifted_keys(alice, alice, sample_size=3, seed=9)
    indices = list(sample.verification_indices)
    bob[indices] = alice[indices]
    original_alice, original_bob = alice.copy(), bob.copy()
    audit = audit_sifted_keys(alice, bob, verification_fraction=0, sample_size=3, seed=9)
    remaining = [index for index in range(len(alice)) if index not in indices]
    assert audit.verification_indices == sample.verification_indices
    assert audit.sample_qber == 0
    assert audit.candidate_key_length == len(remaining)
    assert audit.candidate_keys == (tuple(alice[remaining]), tuple(bob[remaining]))
    assert audit.revealed_alice_bits == audit.revealed_bob_bits == tuple(alice[indices])
    np.testing.assert_array_equal(alice, original_alice)
    np.testing.assert_array_equal(bob, original_bob)


@pytest.mark.parametrize(("mismatches", "decision"), [
    (10, AuditDecision.BELOW_THRESHOLD),
    (11, AuditDecision.ABORT),
    (12, AuditDecision.ABORT),
])
def test_threshold_boundary(mismatches, decision):
    alice = np.zeros(125, dtype=int)
    bob = alice.copy()
    sample = audit_sifted_keys(alice, alice, sample_size=100, seed=12)
    bob[list(sample.verification_indices[:mismatches])] = 1
    audit = audit_sifted_keys(alice, bob, sample_size=100, seed=12)
    assert audit.sample_mismatch_count == mismatches
    assert audit.sample_qber == mismatches / 100
    assert audit.candidate_key_length == 25
    assert audit.decision is decision
    assert (audit.candidate_keys is None) == (decision is AuditDecision.ABORT)


@pytest.mark.parametrize(("length", "size", "disclosed", "remaining"), [
    (0, None, 0, 0), (1, None, 0, 1), (1, 1, 1, 0), (4, 5, 0, 4), (4, 0, 0, 4),
])
def test_insufficient_sample_or_remaining_bits(length, size, disclosed, remaining):
    result = audit_sifted_keys([0] * length, [0] * length, sample_size=size, seed=5)
    assert result.decision is AuditDecision.INCONCLUSIVE
    assert result.reason
    assert result.candidate_keys is None
    assert result.verification_sample_size == disclosed
    assert result.candidate_key_length == remaining
    assert result.sample_qber == (0.0 if disclosed else None)


@pytest.mark.parametrize(("alice", "bob"), [
    ([0, 1], [0]), ([2], [0]), ([0], [np.nan]), ([True], [0]), ([[0]], [0]),
])
def test_invalid_keys(alice, bob):
    with pytest.raises((TypeError, ValueError)):
        audit_sifted_keys(alice, bob)


@pytest.mark.parametrize("field", ["verification_fraction", "threshold"])
@pytest.mark.parametrize("value", [-1, 1.1, np.nan, np.inf, -np.inf, "0.1", True])
def test_invalid_fractions_and_thresholds(field, value):
    with pytest.raises((TypeError, ValueError), match=field):
        audit_sifted_keys([0], [0], **{field: value})


@pytest.mark.parametrize("field", ["sample_size", "seed"])
@pytest.mark.parametrize("value", [-1, 1.5, np.nan, np.inf, True])
def test_invalid_sizes_and_seeds(field, value):
    with pytest.raises((TypeError, ValueError), match=field):
        audit_sifted_keys([0], [0], **{field: value})


def test_two_random_sources_rejected():
    with pytest.raises(ValueError, match="seed or rng"):
        audit_sifted_keys([0], [0], seed=1, rng=np.random.default_rng(1))
