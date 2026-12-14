from pydantic import BaseModel, ConfigDict


class Telemetry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x_m: float
    y_m: float
    heading_rad: float
    linear_mps: float
    angular_rps: float
    obstacle_distance_m: float
    battery_pct: float
    state: str
    timestamp_ms: int
