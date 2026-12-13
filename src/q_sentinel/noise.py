"""Custom single-qubit hardware noise for Q-Sentinel's Aer simulations."""

from dataclasses import dataclass
from numbers import Real

import numpy as np
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, ReadoutError, depolarizing_error

NOISY_GATES = ("x", "h")


@dataclass(frozen=True)
class NoiseConfig:
    """Gate depolarizing strength and symmetric readout flip probability."""

    gate_depolarizing: float = 0.0
    readout_flip: float = 0.0

    def __post_init__(self) -> None:
        for name in ("gate_depolarizing", "readout_flip"):
            value = getattr(self, name)
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a real number")
            if not 0 <= value <= 1:
                raise ValueError(f"{name} must be finite and between 0 and 1")
            object.__setattr__(self, name, float(value))

    @property
    def enabled(self) -> bool:
        return self.gate_depolarizing > 0 or self.readout_flip > 0


def build_noise_model(config: NoiseConfig) -> NoiseModel:
    """Attach independent noise after each X/H and when reading each bit."""
    if not isinstance(config, NoiseConfig):
        raise TypeError("config must be a NoiseConfig")
    model = NoiseModel(basis_gates=list(NOISY_GATES))
    if config.gate_depolarizing:
        model.add_all_qubit_quantum_error(
            depolarizing_error(config.gate_depolarizing, 1), list(NOISY_GATES),
        )
    if config.readout_flip:
        r = config.readout_flip
        model.add_all_qubit_readout_error(ReadoutError([[1 - r, r], [r, 1 - r]]))
    return model


def make_aer_backend(config: NoiseConfig = NoiseConfig()) -> AerSimulator:
    """Create a local Aer backend. Set the simulator seed when submitting a batch."""
    model = build_noise_model(config)
    if model.is_ideal():
        return AerSimulator()
    return AerSimulator(noise_model=model, fusion_enable=False)
