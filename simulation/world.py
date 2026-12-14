import math
import time
from collections.abc import Callable, Sequence
from typing import Protocol

from simulation.obstacles import Obstacle
from simulation.robot import VirtualRobot
from simulation.scenarios import DEFAULT_SCENARIO, Scenario, get_scenario
from simulation.sensors import SensorReading, VirtualLidar, read_sensors


class MovementCommand(Protocol):
    request_id: str
    sequence: int
    linear_mps: float
    angular_rps: float


class MovementDecision(Protocol):
    request_id: str
    sequence: int
    decision: str


class SimulationWorld:
    """Local simulation; moving a robot requires its matching supervisor approval."""

    def __init__(
        self,
        scenario: Scenario = DEFAULT_SCENARIO,
        seed: int | None = None,
        clock_ms: Callable[[], int] | None = None,
        lidar_beams: int = 72,
        lidar_max_range_m: float = 50.0,
        lidar_noise_std_m: float = 0.0,
    ) -> None:
        self._clock_ms = clock_ms or (lambda: int(time.time() * 1000))
        self._lidar_beams = lidar_beams
        self._lidar_max_range_m = lidar_max_range_m
        self._lidar_noise_std_m = lidar_noise_std_m
        self._seed = scenario.seed if seed is None else seed
        self.scenario = scenario
        self.robot = VirtualRobot()
        self.obstacles: tuple[Obstacle, ...] = ()
        self.goal_x_m = 0.0
        self.goal_y_m = 0.0
        self._lidar = VirtualLidar(
            num_beams=lidar_beams,
            max_range_m=lidar_max_range_m,
            noise_std_m=lidar_noise_std_m,
            seed=self._seed,
        )
        self._stale_sensor_timestamp_ms: int | None = None
        self.reset(scenario, seed=self._seed)

    def reset(self, scenario: Scenario | None = None, seed: int | None = None) -> None:
        if scenario is not None:
            self.scenario = scenario
            if seed is None:
                seed = scenario.seed
        if seed is not None:
            if seed < 0:
                raise ValueError("seed must be nonnegative")
            self._seed = seed
        scenario = self.scenario
        self.robot = VirtualRobot(
            x_m=scenario.start_x_m,
            y_m=scenario.start_y_m,
            heading_rad=scenario.start_heading_rad,
        )
        self.obstacles = tuple(scenario.obstacles)
        self.goal_x_m = scenario.goal_x_m
        self.goal_y_m = scenario.goal_y_m
        self._lidar = VirtualLidar(
            num_beams=self._lidar_beams,
            max_range_m=self._lidar_max_range_m,
            noise_std_m=self._lidar_noise_std_m,
            seed=self._seed,
        )
        self._stale_sensor_timestamp_ms = None
        if scenario.injection == "stale_sensor":
            self.inject_stale_sensor(1000)

    def load_scenario(self, scenario_id: int | str, seed: int | None = None) -> None:
        scenario = get_scenario(scenario_id)
        self.reset(scenario, seed=scenario.seed if seed is None else seed)

    def telemetry(self) -> SensorReading:
        timestamp = (
            self._stale_sensor_timestamp_ms
            if self._stale_sensor_timestamp_ms is not None
            else self._clock_ms()
        )
        return read_sensors(
            self.robot,
            obstacles=self.obstacles,
            lidar=self._lidar,
            timestamp_ms=timestamp,
        )

    def step(
        self,
        command: MovementCommand,
        authorization: MovementDecision,
        dt_s: float = 0.1,
    ) -> SensorReading:
        if authorization.decision != "approved":
            raise PermissionError("movement was not approved by the safety supervisor")
        if (
            authorization.request_id != command.request_id
            or authorization.sequence != command.sequence
        ):
            raise PermissionError("approval does not match the movement proposal")
        self.robot.step(command.linear_mps, command.angular_rps, dt_s)
        return self.telemetry()

    def add_obstacle(self, obstacle: Obstacle) -> None:
        self.obstacles = (*self.obstacles, obstacle)

    def replace_obstacles(self, obstacles: Sequence[Obstacle]) -> None:
        self.obstacles = tuple(obstacles)

    def set_destination(self, x_m: float, y_m: float) -> None:
        if not math.isfinite(x_m) or not math.isfinite(y_m):
            raise ValueError("destination coordinates must be finite")
        self.goal_x_m = float(x_m)
        self.goal_y_m = float(y_m)

    def collision_proximity(self, threshold_m: float = 0.5) -> bool:
        if not math.isfinite(threshold_m) or threshold_m < 0:
            raise ValueError("collision threshold must be finite and nonnegative")
        return self.telemetry().obstacle_distance_m <= threshold_m

    def inject_stale_sensor(self, age_ms: int) -> None:
        if age_ms <= 0:
            raise ValueError("stale sensor age must be positive")
        self._stale_sensor_timestamp_ms = max(0, self._clock_ms() - age_ms)

    def clear_sensor_fault(self) -> None:
        self._stale_sensor_timestamp_ms = None
