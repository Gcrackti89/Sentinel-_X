import math
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ai.protocol import AgentCommand, Hazard


@dataclass(frozen=True)
class AgentContext:
    sequence: int
    simulation_timestamp_ms: int
    robot_id: str


class EnvironmentalState(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    robot_id: str
    simulation_timestamp_ms: int = Field(ge=0, le=2**63 - 1)
    x_m: float
    y_m: float
    heading_rad: float
    linear_mps: float
    angular_rps: float
    nearest_obstacle_distance_m: float = Field(ge=0.0, le=1000.0)
    obstacle_detected: bool
    battery_pct: float = Field(ge=0.0, le=100.0)
    hazards: tuple[Hazard, ...] = Field(max_length=16)

    @field_validator(
        "x_m",
        "y_m",
        "heading_rad",
        "linear_mps",
        "angular_rps",
        "nearest_obstacle_distance_m",
        "battery_pct",
    )
    @classmethod
    def validate_finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("environment values must be finite")
        return value


@dataclass(frozen=True)
class AgentFailure:
    agent_id: str
    status: str
    detail: str


@dataclass(frozen=True)
class FaultEvent:
    code: str
    detail: str


@dataclass(frozen=True)
class RiskAssessment:
    command: AgentCommand
    risk_score: float
    risks: tuple[str, ...]


@dataclass(frozen=True)
class RecoveryInput:
    context: AgentContext
    environment: EnvironmentalState | None
    candidate: AgentCommand | None
    failures: tuple[AgentFailure, ...]
    fault_events: tuple[FaultEvent, ...]
