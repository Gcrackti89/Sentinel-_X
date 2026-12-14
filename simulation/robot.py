import math
from dataclasses import dataclass

import numpy as np


@dataclass
class VirtualRobot:
    """Differential-drive robot state using body linear/angular velocity inputs."""

    x_m: float = 0.0
    y_m: float = 0.0
    heading_rad: float = 0.0
    linear_mps: float = 0.0
    angular_rps: float = 0.0
    battery_pct: float = 100.0
    wheel_base_m: float = 0.5
    wheel_radius_m: float = 0.1
    body_radius_m: float = 0.25

    def __post_init__(self) -> None:
        values = (
            self.x_m,
            self.y_m,
            self.heading_rad,
            self.linear_mps,
            self.angular_rps,
            self.battery_pct,
            self.wheel_base_m,
            self.wheel_radius_m,
            self.body_radius_m,
        )
        if not all(math.isfinite(value) for value in values):
            raise ValueError("robot state must be finite")
        if not 0.0 <= self.battery_pct <= 100.0:
            raise ValueError("battery percentage must be in [0, 100]")
        if self.wheel_base_m <= 0 or self.wheel_radius_m <= 0:
            raise ValueError("wheel dimensions must be positive")
        if self.body_radius_m < 0:
            raise ValueError("body radius must be nonnegative")
        self.heading_rad = self._normalize_angle(self.heading_rad)

    def step(self, linear_mps: float, angular_rps: float, dt_s: float) -> None:
        if not math.isfinite(dt_s) or dt_s <= 0 or dt_s > 0.25:
            raise ValueError("simulation step must be in (0, 0.25] seconds")
        if not all(math.isfinite(value) for value in (linear_mps, angular_rps)):
            raise ValueError("simulation inputs must be finite")

        left_wheel_rps = (
            linear_mps - angular_rps * self.wheel_base_m / 2.0
        ) / self.wheel_radius_m
        right_wheel_rps = (
            linear_mps + angular_rps * self.wheel_base_m / 2.0
        ) / self.wheel_radius_m
        left_wheel_mps = left_wheel_rps * self.wheel_radius_m
        right_wheel_mps = right_wheel_rps * self.wheel_radius_m
        body_linear_mps = (right_wheel_mps + left_wheel_mps) / 2.0
        body_angular_rps = (right_wheel_mps - left_wheel_mps) / self.wheel_base_m
        start = np.asarray((self.x_m, self.y_m), dtype=np.float64)
        theta = self.heading_rad
        delta_theta = body_angular_rps * dt_s

        if abs(body_angular_rps) < 1e-9:
            delta = (
                body_linear_mps
                * dt_s
                * np.asarray((math.cos(theta), math.sin(theta)), dtype=np.float64)
            )
        else:
            radius = body_linear_mps / body_angular_rps
            delta = radius * np.asarray(
                (
                    math.sin(theta + delta_theta) - math.sin(theta),
                    math.cos(theta) - math.cos(theta + delta_theta),
                ),
                dtype=np.float64,
            )

        position = start + delta
        self.x_m, self.y_m = (float(value) for value in position)
        self.heading_rad = self._normalize_angle(theta + delta_theta)
        self.linear_mps = float(body_linear_mps)
        self.angular_rps = float(body_angular_rps)
        self.battery_pct = max(
            0.0, self.battery_pct - abs(body_linear_mps) * dt_s * 0.002
        )

    @staticmethod
    def _normalize_angle(angle_rad: float) -> float:
        return float(math.atan2(math.sin(angle_rad), math.cos(angle_rad)))
