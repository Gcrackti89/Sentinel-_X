from pydantic import BaseModel, ConfigDict, Field


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: int
    timestamp_ms: int
    category: str
    message: str
    details: dict[str, object] = Field(default_factory=dict)
