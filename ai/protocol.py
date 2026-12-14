import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MovementProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    linear_mps: float = Field(ge=-1.0, le=1.0)
    angular_rps: float = Field(ge=-1.5, le=1.5)

    @field_validator("linear_mps", "angular_rps")
    @classmethod
    def validate_finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("movement values must be finite")
        return value


class Hazard(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    code: str = Field(min_length=1, max_length=32, pattern=r"^[a-z0-9_]+$")
    severity: Literal["low", "moderate", "high", "critical"]
    distance_m: float | None = Field(default=None, ge=0.0, le=1000.0)
    detail: str = Field(max_length=160)

    @field_validator("distance_m")
    @classmethod
    def validate_finite_distance(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("hazard distance must be finite")
        return value


class HazardInformation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    risk_score: float = Field(ge=0.0, le=1.0)
    nearest_obstacle_distance_m: float | None = Field(
        default=None, ge=0.0, le=1000.0
    )
    hazards: tuple[Hazard, ...] = Field(max_length=16)
    summary: str = Field(max_length=240)

    @field_validator("risk_score", "nearest_obstacle_distance_m")
    @classmethod
    def validate_finite(
        cls, value: float | None, info
    ) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError(f"{info.field_name} must be finite")
        return value


class AgentCommand(BaseModel):
    """Versioned AI proposal. It is not a safety approval or actuator command."""

    model_config = ConfigDict(extra="forbid", strict=True)

    protocol_version: Literal[1]
    message_type: Literal["movement_proposal"]
    agent_id: Literal["perception", "navigation", "risk", "recovery"]
    sequence: int = Field(ge=1, le=2**64 - 1)
    simulation_timestamp_ms: int = Field(ge=0, le=2**63 - 1)
    robot_id: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$",
    )
    movement_proposal: MovementProposal
    confidence: float = Field(ge=0.0, le=1.0)
    hazard_information: HazardInformation

    @field_validator("confidence")
    @classmethod
    def validate_finite_confidence(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("confidence must be finite")
        return value
