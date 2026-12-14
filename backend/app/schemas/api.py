from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SafetyResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    confirm: Literal[True]
    reason: str | None = Field(default=None, max_length=200)
