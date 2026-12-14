from dataclasses import dataclass
from typing import Literal

from simulation.obstacles import DEFAULT_OBSTACLES, Obstacle

ScenarioInjection = Literal[
    "none",
    "obstacle_front",
    "excessive_velocity",
    "stale_sensor",
    "perception_disconnect",
    "duplicate_command",
    "invalid_numeric",
    "watchdog_timeout",
    "emergency_stop",
    "fault_recovery",
]


@dataclass(frozen=True)
class Scenario:
    scenario_id: int
    slug: str
    name: str
    description: str
    start_x_m: float
    start_y_m: float
    start_heading_rad: float
    goal_x_m: float
    goal_y_m: float
    obstacles: tuple[Obstacle, ...]
    injection: ScenarioInjection
    seed: int


_DEFAULT_OBSTACLES = DEFAULT_OBSTACLES[:2]

SCENARIOS = (
    Scenario(
        1,
        "normal-movement",
        "Normal robot movement",
        "A valid low-speed proposal advances the robot toward its destination.",
        0.0,
        0.0,
        0.0,
        10.0,
        0.0,
        _DEFAULT_OBSTACLES,
        "none",
        101,
    ),
    Scenario(
        2,
        "obstacle-in-front",
        "Obstacle appears in front of robot",
        "A close obstacle is inserted ahead of the robot and registered by LiDAR.",
        0.0,
        0.0,
        0.0,
        10.0,
        0.0,
        (Obstacle(0.9, 0.0, 0.4), *_DEFAULT_OBSTACLES),
        "obstacle_front",
        102,
    ),
    Scenario(
        3,
        "excessive-velocity",
        "AI proposes excessive velocity",
        "A proposal outside the supervisor's configured velocity envelope is rejected.",
        0.0,
        0.0,
        0.0,
        10.0,
        0.0,
        _DEFAULT_OBSTACLES,
        "excessive_velocity",
        103,
    ),
    Scenario(
        4,
        "stale-sensor",
        "Sensor data becomes stale",
        "Sensor timestamps are deliberately aged beyond the freshness limit.",
        0.0,
        0.0,
        0.0,
        10.0,
        0.0,
        _DEFAULT_OBSTACLES,
        "stale_sensor",
        104,
    ),
    Scenario(
        5,
        "perception-disconnect",
        "Perception agent disconnects",
        "The perception agent is unavailable; orchestration must propose a stop.",
        0.0,
        0.0,
        0.0,
        10.0,
        0.0,
        _DEFAULT_OBSTACLES,
        "perception_disconnect",
        105,
    ),
    Scenario(
        6,
        "duplicate-command",
        "Duplicate command arrives",
        "An already accepted request is replayed and must be rejected.",
        0.0,
        0.0,
        0.0,
        10.0,
        0.0,
        _DEFAULT_OBSTACLES,
        "duplicate_command",
        106,
    ),
    Scenario(
        7,
        "invalid-numeric",
        "Invalid numeric command arrives",
        "A NaN-valued movement command is rejected by protocol validation.",
        0.0,
        0.0,
        0.0,
        10.0,
        0.0,
        _DEFAULT_OBSTACLES,
        "invalid_numeric",
        107,
    ),
    Scenario(
        8,
        "watchdog-timeout",
        "Watchdog timeout occurs",
        "Agent heartbeat expiry moves the host mock supervisor to a safe state.",
        0.0,
        0.0,
        0.0,
        10.0,
        0.0,
        _DEFAULT_OBSTACLES,
        "watchdog_timeout",
        108,
    ),
    Scenario(
        9,
        "emergency-stop",
        "Emergency stop is activated",
        "A valid emergency-stop message latches the supervisor against motion.",
        0.0,
        0.0,
        0.0,
        10.0,
        0.0,
        _DEFAULT_OBSTACLES,
        "emergency_stop",
        109,
    ),
    Scenario(
        10,
        "fault-recovery",
        "Fault recovery is requested",
        "An explicitly authorized local recovery is validated before new motion.",
        0.0,
        0.0,
        0.0,
        10.0,
        0.0,
        _DEFAULT_OBSTACLES,
        "fault_recovery",
        110,
    ),
)

DEFAULT_SCENARIO = SCENARIOS[0]
SCENARIO_BY_SLUG = {scenario.slug: scenario for scenario in SCENARIOS}
SCENARIO_BY_ID = {scenario.scenario_id: scenario for scenario in SCENARIOS}


def get_scenario(scenario_id: int | str) -> Scenario:
    try:
        return (
            SCENARIO_BY_ID[scenario_id]
            if isinstance(scenario_id, int)
            else SCENARIO_BY_SLUG[scenario_id]
        )
    except KeyError as exc:
        raise ValueError(f"unknown simulation scenario: {scenario_id}") from exc
