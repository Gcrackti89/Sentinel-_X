import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Obstacle:
    x_m: float
    y_m: float
    radius_m: float

    def __post_init__(self) -> None:
        if not all(math.isfinite(value) for value in (self.x_m, self.y_m)):
            raise ValueError("obstacle coordinates must be finite")
        if not math.isfinite(self.radius_m) or self.radius_m <= 0:
            raise ValueError("obstacle radius must be finite and positive")


DEFAULT_OBSTACLES = (
    Obstacle(3.0, 1.0, 0.45),
    Obstacle(5.5, -0.8, 0.6),
    Obstacle(8.0, 0.0, 0.5),
)


def nearest_obstacle_distance(
    x_m: float,
    y_m: float,
    obstacles: Sequence[Obstacle] = DEFAULT_OBSTACLES,
    robot_radius_m: float = 0.0,
    max_range_m: float = 50.0,
) -> float:
    values = (x_m, y_m, robot_radius_m, max_range_m)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("distance inputs must be finite")
    if robot_radius_m < 0 or max_range_m <= 0:
        raise ValueError("robot radius and sensor range must be valid")
    if not obstacles:
        return max_range_m

    positions = np.asarray([(item.x_m, item.y_m) for item in obstacles], dtype=float)
    radii = np.asarray([item.radius_m for item in obstacles], dtype=float)
    distances = np.linalg.norm(positions - np.asarray((x_m, y_m)), axis=1)
    clearances = distances - radii - robot_radius_m
    return float(np.clip(np.min(clearances), 0.0, max_range_m))
