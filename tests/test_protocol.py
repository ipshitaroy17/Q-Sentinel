"""Integration tests for reproducible, ideal Alice-to-Bob BB84 sessions."""

from dataclasses import replace

import numpy as np
import pytest
from qiskit_aer import AerSimulator

from q_sentinel.protocol import run_ideal_bb84_session
from q_sentinel.auditor import AuditDecision, audit_sifted_keys
from q_sentinel.noise import NoiseConfig


@pytest.mark.parametrize("n_signals", [8, 128, 256])
def test_protocol_supports_configurable_session_lengths(n_signals):
    session = run_ideal_bb84_session(n_signals, seed=1000 + n_signals)
    assert session.alice.n_qubits == n_signals
    assert len(session.bob.measured_bits) == n_signals
    assert session.sifting.original_transmission_length == n_signals
    assert session.sifting.retained_bit_count + session.sifting.discarded_bit_count == n_signals


def test_session_is_reproducible_and_uses_separate_seed_streams():
    first = run_ideal_bb84_session(128, seed=407)
    second = run_ideal_bb84_session(128, seed=407)
    assert first.alice_seed == second.alice_seed
    assert first.bob_seed == second.bob_seed
    assert first.simulator_seed == second.simulator_seed
    assert len({first.alice_seed, first.bob_seed, first.simulator_seed}) == 3
    np.testing.assert_array_equal(first.alice.original_bits, second.alice.original_bits)
    np.testing.assert_array_equal(first.alice.selected_bases, second.alice.selected_bases)
    np.testing.assert_array_equal(first.bob.selected_bases, second.bob.selected_bases)
    np.testing.assert_array_equal(first.bob.measured_bits, second.bob.measured_bits)
    np.testing.assert_array_equal(first.sifting.sifted_alice_key, second.sifting.sifted_alice_key)


def test_alice_and_bob_bases_are_independent_sequences():
    session = run_ideal_bb84_session(256, seed=501)
    assert not np.array_equal(session.alice.selected_bases, session.bob.selected_bases)
    assert session.alice_seed != session.bob_seed


def test_end_to_end_ideal_session_has_equal_sifted_keys_and_one_shot_signals():
    session = run_ideal_bb84_session(512, seed=1204)
    assert session.sifted_keys_match
    assert session.sifting.sifted_alice_key.size > 0
    assert all(sum(counts.values()) == 1 for counts in session.bob.measurement_counts)
    assert session.eve is not None and session.eve.intercepted_count == 0


def test_full_interception_disturbs_sifted_bits_and_preserves_participant_streams():
    clean = run_ideal_bb84_session(1024, seed=525)
    attacked = run_ideal_bb84_session(1024, seed=525, interception_probability=1)
    eve = attacked.eve
    assert eve is not None and eve.intercepted_count == 1024
    assert len({attacked.alice_seed, attacked.bob_seed, attacked.simulator_seed,
                attacked.eve_seed, attacked.eve_simulator_seed}) == 5
    np.testing.assert_array_equal(clean.alice.original_bits, attacked.alice.original_bits)
    np.testing.assert_array_equal(clean.alice.selected_bases, attacked.alice.selected_bases)
    np.testing.assert_array_equal(clean.bob.selected_bases, attacked.bob.selected_bases)
    np.testing.assert_array_equal(clean.sifting.matching_basis_mask, attacked.sifting.matching_basis_mask)
    assert not np.array_equal(eve.selected_bases, attacked.alice.selected_bases)
    assert not np.array_equal(eve.selected_bases, attacked.bob.selected_bases)
    assert clean.sifted_keys_match
    mismatch = attacked.sifting.sifted_alice_key != attacked.sifting.sifted_bob_key
    assert 0.16 < mismatch.mean() < 0.34
    # Eve causes no error in a retained position when all three bases agree.
    retained = attacked.sifting.matching_basis_indices
    eve_matched = eve.selected_bases[retained] == attacked.alice.selected_bases[retained]
    assert not mismatch[eve_matched].any()


def test_protocol_accepts_an_injected_qiskit_simulator_backend():
    backend = AerSimulator()
    session = run_ideal_bb84_session(32, seed=1304, backend=backend)
    assert session.sifted_keys_match
    assert len(session.bob.measured_bits) == 32


@pytest.mark.parametrize("n_signals", [0, -1])
def test_invalid_session_length_is_rejected(n_signals):
    with pytest.raises(ValueError, match="greater than zero"):
        run_ideal_bb84_session(n_signals)


@pytest.mark.parametrize("n_signals", [True, 3.5, "16"])
def test_non_integer_session_length_is_rejected(n_signals):
    with pytest.raises(TypeError, match="positive integer"):
        run_ideal_bb84_session(n_signals)


@pytest.mark.parametrize("seed", [-1, True, 3.5, "seed"])
def test_invalid_root_seed_is_rejected(seed):
    with pytest.raises((TypeError, ValueError), match="seed"):
        run_ideal_bb84_session(8, seed=seed)


def test_ideal_audit_has_a_separate_seed_and_leaves_sifted_data_intact():
    default = run_ideal_bb84_session(48, seed=613)
    explicit = run_ideal_bb84_session(48, seed=613, sample_size=4, audit_seed=22)
    assert len({default.alice_seed, default.bob_seed, default.eve_seed,
                default.simulator_seed, default.eve_simulator_seed, default.audit_seed}) == 6
    assert explicit.audit_seed == 22
    np.testing.assert_array_equal(default.sifting.sifted_alice_key, explicit.sifting.sifted_alice_key)
    np.testing.assert_array_equal(default.sifting.sifted_bob_key, explicit.sifting.sifted_bob_key)
    assert explicit.audit == audit_sifted_keys(
        explicit.sifting.sifted_alice_key, explicit.sifting.sifted_bob_key, sample_size=4, seed=22,
    )
    assert explicit.audit.decision is AuditDecision.BELOW_THRESHOLD
    assert explicit.audit.sample_qber == explicit.simulator_full_sifted_mismatch_rate == 0


def test_decision_uses_public_sample_and_ignores_eve_metadata(monkeypatch):
    from q_sentinel import protocol
    from q_sentinel.sifting import sift_keys

    seed = 17
    alice = np.zeros(10, dtype=int)
    bob = np.ones(10, dtype=int)
    index = np.random.default_rng(seed).choice(10, size=1, replace=False)[0]
    bob[index] = 0
    fixed_sifting = sift_keys(alice, alice, bob, alice)
    real_intercept = protocol.intercept_resend

    def simulate_metadata(circuits, probability, **kwargs):
        clean = real_intercept(circuits, 0, **kwargs)
        return replace(clean, interception_probability=probability)

    monkeypatch.setattr(protocol, "sift_keys", lambda *args: fixed_sifting)
    monkeypatch.setattr(protocol, "intercept_resend", simulate_metadata)
    clean = run_ideal_bb84_session(10, seed=93, sample_size=1, audit_seed=seed)
    marked = run_ideal_bb84_session(
        10, seed=93, sample_size=1, audit_seed=seed, interception_probability=1,
        noise=NoiseConfig(0.20, 0.20),
    )
    assert clean.eve.interception_probability != marked.eve.interception_probability
    assert clean.audit == marked.audit
    assert marked.audit.decision is AuditDecision.BELOW_THRESHOLD
    assert marked.audit.sample_qber == 0
    assert marked.simulator_full_sifted_mismatch_rate == 0.9


@pytest.mark.parametrize(("interception", "noise"), [
    (0, NoiseConfig()), (0, NoiseConfig(0.02, 0.02)),
    (1, NoiseConfig()), (1, NoiseConfig(0.02, 0.02)),
])
def test_all_four_modes_keep_basis_sifting_and_independent_execution_seeds(interception, noise):
    session = run_ideal_bb84_session(48, seed=712, interception_probability=interception, noise=noise)
    assert session.noise == noise
    assert session.eve.intercepted_count == 48 * interception
    assert session.eve_simulator_seed != session.simulator_seed
    np.testing.assert_array_equal(
        session.sifting.matching_basis_mask,
        session.alice.selected_bases == session.bob.selected_bases,
    )
    assert all(sum(count.values()) == 1 for count in session.bob.measurement_counts)
    assert all(sum(count.values()) == 1 for count in session.eve.measurement_counts)
    if not interception and not noise.enabled:
        assert session.sifted_keys_match


def test_noisy_execution_on_both_legs_and_abort_withholding():
    config = NoiseConfig(readout_flip=1)
    clean = run_ideal_bb84_session(48, seed=712)
    bob_only = run_ideal_bb84_session(48, seed=712, noise=config)
    both = run_ideal_bb84_session(48, seed=712, noise=config, interception_probability=1)
    eve_ideal = run_ideal_bb84_session(48, seed=712, interception_probability=1)
    sifted = clean.sifting.matching_basis_mask
    np.testing.assert_array_equal(bob_only.bob.measured_bits[sifted], 1 - clean.bob.measured_bits[sifted])
    matching = both.eve.selected_bases == both.alice.selected_bases
    assert matching.any()
    np.testing.assert_array_equal(both.eve.measured_bits[matching], 1 - eve_ideal.eve.measured_bits[matching])
    assert bob_only.audit.sample_qber == 1
    assert bob_only.audit.decision is AuditDecision.ABORT
    assert bob_only.audit.candidate_keys is None


def test_conflicting_noise_and_backend_are_rejected():
    with pytest.raises(ValueError, match="either noise or a custom backend"):
        run_ideal_bb84_session(8, noise=NoiseConfig(), backend=AerSimulator())
