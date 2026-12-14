import math
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

REQUEST_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")


class ProposalCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    version: Literal[1] = 1
    type: Literal["proposal"] = "proposal"
    request_id: str
    sequence: int = Field(ge=1, le=2**64 - 1)
    created_at_ms: int = Field(ge=0, le=2**63 - 1)
    expires_at_ms: int = Field(ge=0, le=2**63 - 1)
    linear_mps: float
    angular_rps: float

    @field_validator("request_id")
    @classmethod
    def validate_request_id(cls, value: str) -> str:
        if not REQUEST_ID_PATTERN.fullmatch(value):
            raise ValueError("request_id must be 32 lowercase hexadecimal characters")
        return value

    @field_validator("linear_mps", "angular_rps")
    @classmethod
    def validate_finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("velocity values must be finite")
        return value

    @field_validator("expires_at_ms")
    @classmethod
    def validate_expiry_order(cls, value: int, info: ValidationInfo) -> int:
        created_at = info.data.get("created_at_ms")
        if created_at is not None and value <= created_at:
            raise ValueError("expires_at_ms must be later than created_at_ms")
        return value


class EmergencyStopCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    version: Literal[1] = 1
    type: Literal["emergency_stop"] = "emergency_stop"
    request_id: str
    sequence: int = Field(ge=1, le=2**64 - 1)
    created_at_ms: int = Field(ge=0, le=2**63 - 1)

    @field_validator("request_id")
    @classmethod
    def validate_request_id(cls, value: str) -> str:
        if not REQUEST_ID_PATTERN.fullmatch(value):
            raise ValueError("request_id must be 32 lowercase hexadecimal characters")
        return value


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    version: Literal[1]
    type: Literal["decision"]
    request_id: str
    sequence: int = Field(ge=1, le=2**64 - 1)
    decision: Literal["approved", "rejected"]
    reason: str = Field(max_length=64)
    state: Literal["NORMAL", "CAUTION", "STOP", "FAULT", "UNKNOWN"] | None = None

    @field_validator("request_id")
    @classmethod
    def validate_request_id(cls, value: str) -> str:
        if not REQUEST_ID_PATTERN.fullmatch(value):
            raise ValueError("request_id must be 32 lowercase hexadecimal characters")
        return value


class GatewayPing(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    version: Literal[1]
    type: Literal["gateway_ping"]
    request_id: str
    sequence: Literal[0]
    created_at_ms: int = Field(ge=0, le=2**63 - 1)

    @field_validator("request_id")
    @classmethod
    def validate_request_id(cls, value: str) -> str:
        if not REQUEST_ID_PATTERN.fullmatch(value):
            raise ValueError("request_id must be 32 lowercase hexadecimal characters")
        return value


class GatewayPong(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    version: Literal[1]
    type: Literal["gateway_pong"]
    request_id: str
    sequence: Literal[0]
    status: Literal["alive"]

    @field_validator("request_id")
    @classmethod
    def validate_request_id(cls, value: str) -> str:
        if not REQUEST_ID_PATTERN.fullmatch(value):
            raise ValueError("request_id must be 32 lowercase hexadecimal characters")
        return value


class ProposalInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    linear_mps: float = Field(ge=-1.0, le=1.0)
    angular_rps: float = Field(ge=-1.5, le=1.5)

    @field_validator("linear_mps", "angular_rps")
    @classmethod
    def validate_finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("velocity values must be finite")
        return value
