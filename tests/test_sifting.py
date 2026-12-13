"""Tests for basis comparison and order-preserving bit sifting."""

import numpy as np
import pytest

from q_sentinel.sifting import sift_keys


def test_all_bases_matching_retains_every_bit_in_order():
    result = sift_keys(
        alice_bits=[1, 0, 1, 1],
        alice_bases=[0, 1, 0, 1],
        bob_bits=[1, 0, 0, 1],
        bob_bases=[0, 1, 0, 1],
    )
    assert result.original_transmission_length == 4
    assert result.matching_basis_indices.tolist() == [0, 1, 2, 3]
    assert result.discarded_indices.tolist() == []
    assert result.sifted_alice_key.tolist() == [1, 0, 1, 1]
    assert result.sifted_bob_key.tolist() == [1, 0, 0, 1]
    assert result.retained_bit_count == 4
    assert result.discarded_bit_count == 0
    assert result.sifting_efficiency_percent == 100.0


def test_no_bases_matching_returns_empty_keys_without_crashing():
    # The bits agree, but every basis differs, so all positions must be dropped.
    result = sift_keys([0, 1, 1], [0, 0, 0], [0, 1, 1], [1, 1, 1])
    assert result.matching_basis_indices.tolist() == []
    assert result.discarded_indices.tolist() == [0, 1, 2]
    assert result.sifted_alice_key.size == 0
    assert result.sifted_bob_key.size == 0
    assert result.retained_bit_count == 0
    assert result.discarded_bit_count == 3
    assert result.sifting_efficiency_percent == 0.0


def test_partial_sifting_preserves_signal_order_and_discards_equal_mismatch_bits():
    result = sift_keys(
        alice_bits=[1, 1, 0, 1, 0],
        alice_bases=[0, 1, 0, 1, 0],
        bob_bits=[1, 1, 0, 0, 0],
        bob_bases=[0, 0, 1, 1, 1],
    )
    assert result.matching_basis_indices.tolist() == [0, 3]
    assert result.discarded_indices.tolist() == [1, 2, 4]
    assert result.sifted_alice_key.tolist() == [1, 1]
    assert result.sifted_bob_key.tolist() == [1, 0]
    assert result.retained_bit_count == 2
    assert result.discarded_bit_count == 3
    assert result.sifting_efficiency_percent == 40.0


def test_empty_input_is_supported_with_zero_efficiency():
    result = sift_keys([], [], [], [])
    assert result.original_transmission_length == 0
    assert result.retained_bit_count == 0
    assert result.discarded_bit_count == 0
    assert result.sifting_efficiency_percent == 0.0


def test_inputs_are_not_modified_or_aliased():
    alice_bits = np.array([1, 0, 1], dtype=np.uint8)
    alice_bases = np.array([0, 1, 0], dtype=np.uint8)
    bob_bits = np.array([1, 0, 0], dtype=np.uint8)
    bob_bases = np.array([0, 0, 0], dtype=np.uint8)
    originals = [array.copy() for array in (alice_bits, alice_bases, bob_bits, bob_bases)]

    result = sift_keys(alice_bits, alice_bases, bob_bits, bob_bases)

    for original, expected in zip((alice_bits, alice_bases, bob_bits, bob_bases), originals, strict=True):
        np.testing.assert_array_equal(original, expected)
    result.sifted_alice_key[0] = 0
    assert alice_bits[0] == 1


@pytest.mark.parametrize(
    ("alice_bits", "alice_bases", "bob_bits", "bob_bases", "error"),
    [
        ([0, 2], [0, 1], [0, 1], [0, 1], "alice_bits may contain only"),
        ([0, 1], [0, 1], [0, -1], [0, 1], "bob_bits may contain only"),
        ([0, 1], [0, 2], [0, 1], [0, 1], "alice_bases may contain only"),
        ([0, 1], [0, 1], [0, 1], [0, 3], "bob_bases may contain only"),
    ],
)
def test_non_binary_values_are_rejected(alice_bits, alice_bases, bob_bits, bob_bases, error):
    with pytest.raises(ValueError, match=error):
        sift_keys(alice_bits, alice_bases, bob_bits, bob_bases)


def test_boolean_values_are_rejected_as_not_integer_bit_arrays():
    with pytest.raises(TypeError, match="alice_bits must contain integers"):
        sift_keys([True], [0], [1], [0])


def test_unequal_input_lengths_are_rejected():
    with pytest.raises(ValueError, match="matching lengths"):
        sift_keys([0, 1], [0], [0, 1], [0, 1])


def test_non_one_dimensional_input_is_rejected():
    with pytest.raises(ValueError, match="one-dimensional"):
        sift_keys([[0, 1]], [[0, 1]], [[0, 1]], [[0, 1]])
