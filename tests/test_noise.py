"""Check model construction and actual Aer execution of noisy BB84 circuits."""

import numpy as np
import pytest
from qiskit_aer import AerSimulator

from q_sentinel.bob import measure_message
from q_sentinel.circuits import prepare_bb84_state
from q_sentinel.noise import NoiseConfig, build_noise_model, make_aer_backend


@pytest.mark.parametrize(("config", "expected"), [
    (NoiseConfig(), set()),
    (NoiseConfig(0.02, 0), {"x", "h"}),
    (NoiseConfig(0, 0.02), {"measure"}),
    (NoiseConfig(0.02, 0.02), {"x", "h", "measure"}),
])
def test_noise_model_instruction_targets(config, expected):
    model = build_noise_model(config)
    assert set(model.noise_instructions) == expected
    assert model.is_ideal() == (not expected)
    assert config.enabled == bool(expected)
    assert isinstance(make_aer_backend(config), AerSimulator)


@pytest.mark.parametrize("name", ["gate_depolarizing", "readout_flip"])
@pytest.mark.parametrize("value", [-0.1, 1.1, np.nan, np.inf, -np.inf, True, "0.02"])
def test_rejects_invalid_noise_configuration(name, value):
    with pytest.raises((TypeError, ValueError), match=name):
        NoiseConfig(**{name: value})


def test_zero_noise_and_certain_readout_flips():
    circuits = tuple(prepare_bb84_state(label) for label in ("zero", "one", "plus", "minus"))
    ideal = measure_message(circuits, [0, 0, 1, 1], backend=make_aer_backend(), simulator_seed=22)
    flipped = measure_message(
        circuits, [0, 0, 1, 1], backend=make_aer_backend(NoiseConfig(0, 1)), simulator_seed=22,
    )
    assert ideal.measured_bits.tolist() == [0, 1, 0, 1]
    assert flipped.measured_bits.tolist() == [1, 0, 1, 0]
    assert all(sum(count.values()) == 1 for count in flipped.measurement_counts)


def test_transpiled_gate_noise_preserves_x_two_h_gates_and_barrier():
    minus = prepare_bb84_state("minus")
    config = NoiseConfig(gate_depolarizing=1)
    noisy = measure_message([minus] * 256, [1] * 256,
                            backend=make_aer_backend(config), simulator_seed=913)
    expected = ["x", "h", "barrier", "h", "measure"]
    assert all([item.operation.name for item in c.data] == expected for c in noisy.measurement_circuits)
    # One fully depolarizing gate makes the bit uniform. Use a broad,
    # deterministic-seed check and verify that the declared gates really had an effect.
    assert 0.30 < noisy.measured_bits.mean() < 0.70


def test_combined_noisy_runs_reproduce_across_fresh_backends():
    circuits = [prepare_bb84_state("one")] * 128

    def run(seed):
        return measure_message(
            circuits, [0] * len(circuits),
            backend=make_aer_backend(NoiseConfig(0.20, 0.20)), simulator_seed=seed,
        )

    first, second, other = run(42), run(42), run(43)
    assert first.measurement_counts == second.measurement_counts
    assert first.measurement_counts != other.measurement_counts
