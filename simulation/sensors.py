import math
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from simulation.obstacles import DEFAULT_OBSTACLES, Obstacle, nearest_obstacle_distance
from simulation.robot import VirtualRobot


@dataclass(frozen=True)
class LidarScan:
    bearings_rad: np.ndarray
    ranges_m: np.ndarray


class VirtualLidar:
    """Vectorized 2D ray/circle sensor with reproducible optional range noise."""

    def __init__(
        self,
        num_beams: int = 72,
        max_range_m: float = 50.0,
        noise_std_m: float = 0.0,
        seed: int = 0,
    ) -> None:
        if num_beams < 1:
            raise ValueError("num_beams must be positive")
        if not math.isfinite(max_range_m) or max_range_m <= 0:
            raise ValueError("max_range_m must be finite and positive")
        if not math.isfinite(noise_std_m) or noise_std_m < 0:
            raise ValueError("noise_std_m must be finite and nonnegative")
        if seed < 0:
            raise ValueError("seed must be nonnegative")
        self.num_beams = num_beams
        self.max_range_m = max_range_m
        self.noise_std_m = noise_std_m
        self.seed = seed
        self._rng = np.random.default_rng(seed)
        self._bearings_rad = np.linspace(
            -math.pi, math.pi, num_beams, endpoint=False, dtype=np.float64
        )

    def scan(self, robot: VirtualRobot, obstacles: Sequence[Obstacle]) -> LidarScan:
        bearings = self._bearings_rad
        if not obstacles:
            ranges = np.full(self.num_beams, self.max_range_m, dtype=np.float64)
        else:
            centers = np.asarray(
                [(item.x_m, item.y_m) for item in obstacles], dtype=np.float64
            )
            radii = np.asarray([item.radius_m for item in obstacles], dtype=np.float64)
            directions = np.column_stack(
                (
                    np.cos(robot.heading_rad + bearings),
                    np.sin(robot.heading_rad + bearings),
                )
            )
            offsets = centers - np.asarray((robot.x_m, robot.y_m), dtype=np.float64)
            projections = directions @ offsets.T
            perpendicular_sq = np.maximum(
                np.sum(offsets**2, axis=1)[None, :] - projections**2, 0.0
            )
            intersects = perpendicular_sq <= radii[None, :] ** 2
            half_chord = np.sqrt(
                np.maximum(radii[None, :] ** 2 - perpendicular_sq, 0.0)
            )
            near = projections - half_chord
            far = projections + half_chord
            distances = np.where(near >= 0.0, near, np.where(far >= 0.0, far, np.inf))
            distances = np.where(intersects, distances, np.inf)
            ranges = np.minimum(np.min(distances, axis=1), self.max_range_m)
            ranges[~np.isfinite(ranges)] = self.max_range_m

        if self.noise_std_m:
            ranges = np.clip(
                ranges + self._rng.normal(0.0, self.noise_std_m, self.num_beams),
                0.0,
                self.max_range_m,
            )
        bearings = bearings.copy()
        ranges = np.asarray(ranges, dtype=np.float64)
        bearings.setflags(write=False)
        ranges.setflags(write=False)
        return LidarScan(bearings, ranges)


@dataclass(frozen=True)
class SensorReading:
    x_m: float
    y_m: float
    heading_rad: float
    linear_mps: float
    angular_rps: float
    obstacle_distance_m: float
    battery_pct: float
    timestamp_ms: int
    lidar_bearings_rad: tuple[float, ...] = ()
    lidar_ranges_m: tuple[float, ...] = ()


def read_sensors(
    robot: VirtualRobot,
    obstacles: Sequence[Obstacle] = DEFAULT_OBSTACLES,
    lidar: VirtualLidar | None = None,
    timestamp_ms: int | None = None,
    clock_ms: Callable[[], int] | None = None,
) -> SensorReading:
    sensor = lidar or VirtualLidar()
    scan = sensor.scan(robot, obstacles)
    if timestamp_ms is None:
        now = clock_ms() if clock_ms is not None else int(time.time() * 1000)
    else:
        now = timestamp_ms
    if not isinstance(now, int) or isinstance(now, bool) or now < 0:
        raise ValueError("sensor timestamp must be a nonnegative integer")
    return SensorReading(
        x_m=robot.x_m,
        y_m=robot.y_m,
        heading_rad=robot.heading_rad,
        linear_mps=robot.linear_mps,
        angular_rps=robot.angular_rps,
        obstacle_distance_m=nearest_obstacle_distance(
            robot.x_m,
            robot.y_m,
            obstacles,
            robot_radius_m=robot.body_radius_m,
            max_range_m=sensor.max_range_m,
        ),
        battery_pct=robot.battery_pct,
        timestamp_ms=now,
        lidar_bearings_rad=tuple(float(value) for value in scan.bearings_rad),
        lidar_ranges_m=tuple(float(value) for value in scan.ranges_m),
    )
