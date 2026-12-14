import math
import time
from collections.abc import Callable

from ai.agent_types import EnvironmentalState
from ai.base_agent import AgentResult, BaseAgent
from ai.protocol import Hazard
from simulation.sensors import SensorReading


class PerceptionAgent(BaseAgent[SensorReading, EnvironmentalState]):
    name = "perception"

    def __init__(
        self,
        max_sensor_age_ms: int = 1000,
        clock_ms: Callable[[], int] | None = None,
        obstacle_detection_range_m: float = 3.0,
        robot_id: str = "virtual-robot-1",
        max_sensor_range_m: float = 50.0,
    ) -> None:
        if max_sensor_age_ms <= 0:
            raise ValueError("max_sensor_age_ms must be positive")
        if (
            not math.isfinite(obstacle_detection_range_m)
            or obstacle_detection_range_m <= 0
        ):
            raise ValueError("obstacle_detection_range_m must be finite and positive")
        if not math.isfinite(max_sensor_range_m) or max_sensor_range_m <= 0:
            raise ValueError("max_sensor_range_m must be finite and positive")
        self._max_sensor_age_ms = max_sensor_age_ms
        self._clock_ms = clock_ms or (lambda: int(time.time() * 1000))
        self._obstacle_detection_range_m = obstacle_detection_range_m
        self._robot_id = robot_id
        self._max_sensor_range_m = min(max_sensor_range_m, 1000.0)

    def run(self, value: SensorReading) -> AgentResult[EnvironmentalState]:
        numeric_values = (
            value.x_m,
            value.y_m,
            value.heading_rad,
            value.linear_mps,
            value.angular_rps,
            value.obstacle_distance_m,
            value.battery_pct,
        )
        try:
            numeric_values_valid = all(
                isinstance(item, (int, float))
                and not isinstance(item, bool)
                and math.isfinite(item)
                for item in numeric_values
            )
        except (OverflowError, TypeError):
            numeric_values_valid = False
        if not numeric_values_valid:
            return self._invalid(
                "sensor data contains a non-finite or non-numeric value"
            )
        if not isinstance(value.timestamp_ms, int) or isinstance(
            value.timestamp_ms, bool
        ):
            return self._invalid("sensor timestamp must be an integer")
        if value.timestamp_ms < 0:
            return self._invalid("sensor timestamp must be nonnegative")
        if not 0.0 <= value.battery_pct <= 100.0:
            return self._invalid("battery percentage is outside [0, 100]")
        if value.obstacle_distance_m > self._max_sensor_range_m:
            return self._invalid("obstacle distance exceeds configured sensor range")

        now_ms = self._clock_ms()
        age_ms = now_ms - value.timestamp_ms
        if age_ms < 0:
            return self._invalid("sensor timestamp is in the future")
        if age_ms > self._max_sensor_age_ms:
            return self._invalid("sensor telemetry is stale")

        distance_m = max(0.0, float(value.obstacle_distance_m))
        obstacle_detected = distance_m <= self._obstacle_detection_range_m
        hazards: list[Hazard] = []
        if obstacle_detected:
            hazards.append(
                Hazard(
                    code="obstacle_proximity",
                    severity="high" if distance_m <= 1.0 else "moderate",
                    distance_m=distance_m,
                    detail="obstacle is within the perception detection range",
                )
            )
        if value.battery_pct <= 15.0:
            hazards.append(
                Hazard(
                    code="low_battery",
                    severity="critical" if value.battery_pct <= 5.0 else "moderate",
                    distance_m=None,
                    detail="battery level is low",
                )
            )

        state = EnvironmentalState(
            robot_id=self._robot_id,
            simulation_timestamp_ms=value.timestamp_ms,
            x_m=float(value.x_m),
            y_m=float(value.y_m),
            heading_rad=float(value.heading_rad),
            linear_mps=float(value.linear_mps),
            angular_rps=float(value.angular_rps),
            nearest_obstacle_distance_m=distance_m,
            obstacle_detected=obstacle_detected,
            battery_pct=float(value.battery_pct),
            hazards=tuple(hazards),
        )
        status = "caution" if hazards else "healthy"
        detail = (
            "environmental state includes detected hazards"
            if hazards
            else "sensor snapshot validated"
        )
        return AgentResult(self.name, status, state, detail)

    def _invalid(self, detail: str) -> AgentResult[EnvironmentalState]:
        return AgentResult(self.name, "failed", None, detail)
