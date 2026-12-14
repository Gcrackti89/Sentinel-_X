from backend.app.schemas.telemetry import Telemetry
from simulation.sensors import SensorReading


def to_telemetry(reading: SensorReading, state: str) -> Telemetry:
    return Telemetry(
        x_m=reading.x_m,
        y_m=reading.y_m,
        heading_rad=reading.heading_rad,
        linear_mps=reading.linear_mps,
        angular_rps=reading.angular_rps,
        obstacle_distance_m=reading.obstacle_distance_m,
        battery_pct=reading.battery_pct,
        state=state,
        timestamp_ms=reading.timestamp_ms,
    )
