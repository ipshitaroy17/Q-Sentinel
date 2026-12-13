"""Validated request and response data. Rates are fractions."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Rate = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Seed = Annotated[int, Field(ge=0, le=2**32 - 1)]
Decision = Literal["BELOW_THRESHOLD", "ABORT", "INCONCLUSIVE"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class SimulationInput(StrictModel):
    signals: Annotated[int, Field(ge=8, le=2048)] = 1024
    interception: Rate = 0.0
    gate_noise: Rate = 0.0
    readout_noise: Rate = 0.0
    verification: Rate = .25
    sample_size: Annotated[int, Field(ge=0, le=2048)] | None = None
    threshold: Rate = .11
    seed: Seed | None = None


class SimulationResult(StrictModel):
    configuration: SimulationInput
    intercepted: int
    sifted: int
    discarded: int
    disclosed: int
    undisclosed: int
    mismatches: int
    qber: float | None
    full_error_simulator_only: float | None
    sifting_efficiency: float
    seconds: float
    decision: Decision
    reason: str


class CircuitInput(StrictModel):
    bit: Literal[0, 1] = 0
    alice: Literal["Z", "X"] = "Z"
    bob: Literal["Z", "X"] = "Z"
    eve: Literal["Z", "X"] | None = None

    @field_validator("bit", mode="before")
    @classmethod
    def integer_bit(cls, value):
        if type(value) is not int:
            raise ValueError("bit must be the integer 0 or 1")
        return value


class TeachingInput(CircuitInput):
    shots: Annotated[int, Field(ge=16, le=1024)] = 128
    seed: Seed | None = None


class CircuitResult(StrictModel):
    ket: str
    bloch: list[int]
    theory: list[float]
    gates: dict[str, list[str]]
    eve_outcome: int | None = None
    replacement: str | None = None
    counts: list[int] | None = None
    shots: int | None = None


class CandidateInput(StrictModel):
    signals: Annotated[int, Field(ge=16, le=4096)]
    eve: bool = False
    noise: bool = False


class EncryptInput(StrictModel):
    message: Annotated[str, Field(min_length=1, max_length=128)]
    request_id: Annotated[str, Field(pattern=r"^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$")]

    @field_validator("message")
    @classmethod
    def byte_limit(cls, value):
        try:
            size = len(value.encode("utf-8"))
        except UnicodeEncodeError:
            raise ValueError("Message must contain valid Unicode.") from None
        if size > 128:
            raise ValueError("The message exceeds 128 UTF-8 bytes.")
        return value


class DecryptInput(StrictModel):
    message_id: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{24}$")]


class CipherResult(StrictModel):
    message_id: str
    ciphertext_hex: str
    utf8_bytes: int


class SessionResult(StrictModel):
    signals: int
    sifted: int
    disclosed: int
    initial: int
    consumed: int
    unused: int
    decision: Decision
    qber: float | None
    eve: bool
    noise: bool
    eligible: bool
    rejection: str | None
    last: CipherResult | None


class EncryptResult(CipherResult):
    state: SessionResult


class DecryptResult(StrictModel):
    recovered: str
    verified: bool
