"""Day 9 text encoding, XOR, and candidate use tests."""

from dataclasses import replace

import numpy as np
import pytest

from q_sentinel.encryption import (
    MAX_TRANSMISSION_SIGNALS, CandidateKeySession, EncryptionRejected, bits_to_text,
    ciphertext_to_base64, ciphertext_to_hex, decrypt_bits, encrypt_bits,
    estimate_transmission_size, run_message_demo, text_to_bits,
)
from q_sentinel.noise import NoiseConfig, make_aer_backend
from q_sentinel.protocol import run_ideal_bb84_session


def test_known_utf8_bits_use_big_endian_order_within_each_byte():
    assert text_to_bits("A").tolist() == [0, 1, 0, 0, 0, 0, 0, 1]
    assert bits_to_text(text_to_bits("é")) == "é"
    assert len(text_to_bits("é")) == 16


@pytest.mark.parametrize("text", ["", "Hello World!", " नमस्ते, café! 🚀 "])
def test_utf8_round_trip(text):
    assert bits_to_text(text_to_bits(text)) == text


@pytest.mark.parametrize(("source", "key", "cipher"), [(0, 0, 0), (0, 1, 1), (1, 0, 1), (1, 1, 0)])
def test_truth_table(source, key, cipher):
    assert encrypt_bits([source], [key]).tolist() == [cipher]
    assert decrypt_bits([cipher], [key]).tolist() == [source]


def test_known_ciphertext_for_ascii_a_and_original_inputs_preserved():
    message = text_to_bits("A")
    key = np.ones(8, dtype=np.uint8)
    key_before = key.copy()
    message_before = message.copy()
    ciphertext = encrypt_bits(message, key)
    assert ciphertext_to_hex(ciphertext) == "be"
    assert ciphertext_to_base64(ciphertext) == "vg=="
    assert bits_to_text(decrypt_bits(ciphertext, key)) == "A"
    np.testing.assert_array_equal(message, message_before)
    np.testing.assert_array_equal(key, key_before)


@pytest.mark.parametrize("bits", [[2], [-1], ["1"], [0.5], [[0]], [np.nan]])
def test_invalid_binary_input(bits):
    with pytest.raises((TypeError, ValueError), match="bits"):
        encrypt_bits(bits, [0])
    with pytest.raises((TypeError, ValueError), match="bits"):
        ciphertext_to_hex(bits)


def test_bad_byte_length_invalid_utf8_and_invalid_plaintext_types():
    with pytest.raises(ValueError, match="multiple of eight"):
        bits_to_text([0])
    with pytest.raises(UnicodeDecodeError):
        bits_to_text([1] * 8)
    with pytest.raises(TypeError, match="string"):
        text_to_bits(b"text")


def test_short_and_long_xor_keys_are_rejected():
    with pytest.raises(EncryptionRejected, match="shorter"):
        encrypt_bits([1, 0], [1])
    with pytest.raises(ValueError, match="same bit length"):
        decrypt_bits([0], [0, 1])


@pytest.mark.parametrize("text", ["Hello!", "é 🚀", ""])
def test_ideal_aer_message_round_trip(text):
    result = run_message_demo(text, transmission_size=256, seed=90301)
    required = len(text.encode("utf-8")) * 8
    assert result.successful and result.decrypted == text
    assert result.required_key_bits == result.message_consumed_bits == result.consumed_bits == required
    assert result.sifted_bits - result.disclosed_bits == result.initial_candidate_bits
    assert result.initial_candidate_bits - required == result.unused_bits
    assert len(bytes.fromhex(result.ciphertext_hex)) == required // 8


def test_actual_retention_can_fall_short_even_with_enough_transmitted_signals():
    with pytest.raises(EncryptionRejected, match="but only") as error:
        run_message_demo("12345678", transmission_size=64, seed=90302)
    assert error.value.code == "INSUFFICIENT_BITS"


def test_estimate_and_transmission_bound():
    assert estimate_transmission_size(40) == 134
    assert estimate_transmission_size(MAX_TRANSMISSION_SIGNALS) == MAX_TRANSMISSION_SIGNALS
    with pytest.raises(ValueError, match="transmission_size"):
        run_message_demo("A", transmission_size=MAX_TRANSMISSION_SIGNALS + 1)


def test_consumption_uses_disjoint_undisclosed_slices_and_rejects_reopening():
    session = run_ideal_bb84_session(96, seed=90104)
    alice_bits, bob_bits = session.audit.candidate_keys
    consumer = CandidateKeySession(session)
    assert consumer.consumed_bits == 0
    first = consumer.encrypt_message("A")
    second = consumer.encrypt_message("B")
    assert first.candidate_offset == 0 and second.candidate_offset == 8
    assert first.ciphertext_hex == ciphertext_to_hex(encrypt_bits(text_to_bits("A"), alice_bits[:8]))
    assert second.ciphertext_hex == ciphertext_to_hex(encrypt_bits(text_to_bits("B"), bob_bits[8:16]))
    assert consumer.original_bits == len(alice_bits)
    assert consumer.consumed_bits == 16
    assert consumer.unused_bits == consumer.original_bits - 16
    assert session.audit.candidate_keys == (alice_bits, bob_bits)
    with pytest.raises(EncryptionRejected, match="already has"):
        CandidateKeySession(session)
    with pytest.raises(EncryptionRejected, match="but only"):
        consumer.encrypt_message("A" * 32)
    assert consumer.consumed_bits == 16


def test_candidate_mismatch_rejected_even_after_below_threshold_audit():
    session = run_ideal_bb84_session(64, seed=90303)
    alice, bob = session.audit.candidate_keys
    changed = replace(session.audit, candidate_keys=(alice, (1 - bob[0], *bob[1:])))
    with pytest.raises(EncryptionRejected, match="differ") as error:
        CandidateKeySession(replace(session, audit=changed))
    assert error.value.code == "KEY_MISMATCH"


@pytest.mark.parametrize(("kwargs", "code"), [
    ({"threshold": 0.0}, "ABORT"),
    ({"sample_size": 0}, "INCONCLUSIVE"),
    ({"interception_probability": 1e-12}, "EVE_ENABLED"),
    ({"noise": NoiseConfig(.0001, .0001)}, "NON_IDEAL_BACKEND"),
    ({"backend": make_aer_backend(NoiseConfig(readout_flip=.0001))}, "NON_IDEAL_BACKEND"),
])
def test_ineligible_sessions_do_not_create_consumer(kwargs, code):
    session = run_ideal_bb84_session(96, seed=90304, **kwargs)
    with pytest.raises(EncryptionRejected) as error:
        CandidateKeySession(session)
    assert error.value.code == code
