import asyncio
import math

import numpy as np
import pytest
from pydantic import ValidationError

from ai.orchestrator import AgentOrchestrator
from backend.app.config import Settings
from backend.app.schemas.commands import (
    EmergencyStopCommand,
    ProposalCommand,
)
from backend.app.services.mock_supervisor import MockSafetySupervisor
from simulation.obstacles import Obstacle
from simulation.robot import VirtualRobot
from simulation.scenarios import SCENARIOS, get_scenario
from simulation.sensors import VirtualLidar
from simulation.world import SimulationWorld

FIXED_TIME_MS = 1_000


def command(
    *,
    request_id: str = "1" * 32,
    sequence: int = 1,
    linear_mps: float = 0.2,
    angular_rps: float = 0.0,
) -> ProposalCommand:
    return ProposalCommand(
        request_id=request_id,
        sequence=sequence,
        created_at_ms=FIXED_TIME_MS,
        expires_at_ms=FIXED_TIME_MS + 500,
        linear_mps=linear_mps,
        angular_rps=angular_rps,
    )


def ready_supervisor(world: SimulationWorld) -> MockSafetySupervisor:
    safety = MockSafetySupervisor(Settings())
    reading = world.telemetry()
    safety.update_safety_telemetry(reading.obstacle_distance_m, reading.timestamp_ms)
    safety.heartbeat(now_ms=reading.timestamp_ms)
    return safety


def test_differential_drive_integrates_straight_and_arc_motion() -> None:
    straight = VirtualRobot()
    straight.step(0.5, 0.0, 0.2)
    assert straight.x_m == pytest.approx(0.1)
    assert straight.y_m == pytest.approx(0.0)
    assert straight.heading_rad == pytest.approx(0.0)

    turning = VirtualRobot()
    turning.step(0.5, 1.0, 0.1)
    assert turning.x_m == pytest.approx(0.5 * math.sin(0.1))
    assert turning.y_m == pytest.approx(0.5 * (1.0 - math.cos(0.1)))
    assert turning.heading_rad == pytest.approx(0.1)


def test_lidar_returns_ray_circle_distances_and_seeded_noise() -> None:
    robot = VirtualRobot()
    obstacles = (Obstacle(2.0, 0.0, 0.5),)
    deterministic = VirtualLidar(num_beams=72, max_range_m=10.0)
    scan = deterministic.scan(robot, obstacles)
    assert scan.ranges_m[36] == pytest.approx(1.5)
    assert scan.ranges_m[0] == pytest.approx(10.0)

    first = VirtualLidar(num_beams=72, noise_std_m=0.02, seed=77)
    second = VirtualLidar(num_beams=72, noise_std_m=0.02, seed=77)
    third = VirtualLidar(num_beams=72, noise_std_m=0.02, seed=78)
    first_ranges = first.scan(robot, obstacles).ranges_m
    second_ranges = second.scan(robot, obstacles).ranges_m
    third_ranges = third.scan(robot, obstacles).ranges_m
    assert np.array_equal(first_ranges, second_ranges)
    assert not np.array_equal(first_ranges, third_ranges)


def test_world_exposes_lidar_clearance_and_environment_updates() -> None:
    world = SimulationWorld(
        seed=3,
        clock_ms=lambda: FIXED_TIME_MS,
        lidar_beams=36,
    )
    initial = world.telemetry()
    world.add_obstacle(Obstacle(0.75, 0.0, 0.25))
    updated = world.telemetry()

    assert len(initial.lidar_ranges_m) == 36
    assert len(initial.lidar_bearings_rad) == 36
    assert updated.obstacle_distance_m < initial.obstacle_distance_m
    assert min(updated.lidar_ranges_m) < min(initial.lidar_ranges_m)
    assert world.collision_proximity(threshold_m=0.5)


def test_world_requires_matching_supervisor_approval_before_movement() -> None:
    world = SimulationWorld(clock_ms=lambda: FIXED_TIME_MS)
    safety = ready_supervisor(world)
    proposal = command(linear_mps=1.5)
    denied = safety.submit(proposal, now_ms=FIXED_TIME_MS)

    with pytest.raises(PermissionError):
        world.step(proposal, denied)
    assert world.robot.x_m == 0.0

    fresh = ready_supervisor(world)
    approved_proposal = command(request_id="2" * 32, sequence=2)
    approved = fresh.submit(approved_proposal, now_ms=FIXED_TIME_MS)
    reading = world.step(approved_proposal, approved)
    assert approved.decision == "approved"
    assert reading.x_m > 0.0

    mismatched = command(request_id="3" * 32, sequence=3)
    with pytest.raises(PermissionError):
        world.step(mismatched, approved)


def test_scenario_catalog_loads_all_ten_fixed_seed_scenarios() -> None:
    assert len(SCENARIOS) == 10
    for scenario in SCENARIOS:
        world = SimulationWorld(clock_ms=lambda: FIXED_TIME_MS)
        world.load_scenario(scenario.slug)
        assert world.scenario == scenario
        assert world.goal_x_m == scenario.goal_x_m
        assert world.obstacles == scenario.obstacles
        expected_timestamp = (
            0 if scenario.injection == "stale_sensor" else FIXED_TIME_MS
        )
        assert world.telemetry().timestamp_ms == expected_timestamp

    obstacle_world = SimulationWorld(
        scenario=get_scenario("obstacle-in-front"),
        clock_ms=lambda: FIXED_TIME_MS,
    )
    assert obstacle_world.telemetry().obstacle_distance_m < 0.3


def test_stale_sensor_injection_and_recovery() -> None:
    world = SimulationWorld(clock_ms=lambda: FIXED_TIME_MS)
    world.inject_stale_sensor(1000)
    assert world.telemetry().timestamp_ms == 0
    world.clear_sensor_fault()
    assert world.telemetry().timestamp_ms == FIXED_TIME_MS


def test_scenario_normal_motion_requires_supervisor_approval() -> None:
    world = SimulationWorld(
        scenario=get_scenario("normal-movement"),
        clock_ms=lambda: FIXED_TIME_MS,
    )
    safety = ready_supervisor(world)
    proposal = command()
    decision = safety.submit(proposal, now_ms=FIXED_TIME_MS)

    assert decision.decision == "approved"
    world.step(proposal, decision)
    assert world.robot.x_m > 0.0


def test_front_obstacle_scenario_blocks_unsafe_motion() -> None:
    world = SimulationWorld(
        scenario=get_scenario("obstacle-in-front"),
        clock_ms=lambda: FIXED_TIME_MS,
    )
    safety = ready_supervisor(world)
    proposal = command()
    decision = safety.submit(proposal, now_ms=FIXED_TIME_MS)

    assert decision.decision == "rejected"
    assert decision.reason == "unsafe_clearance"
    assert world.robot.x_m == 0.0


def test_excessive_velocity_and_stale_sensor_scenarios_reject_motion() -> None:
    excessive_world = SimulationWorld(
        scenario=get_scenario("excessive-velocity"),
        clock_ms=lambda: FIXED_TIME_MS,
    )
    excessive_safety = ready_supervisor(excessive_world)
    excessive = command(linear_mps=1.5)
    excessive_decision = excessive_safety.submit(excessive, now_ms=FIXED_TIME_MS)
    assert excessive_decision.reason == "linear_limit"
    assert excessive_world.robot.x_m == 0.0

    stale_world = SimulationWorld(
        scenario=get_scenario("stale-sensor"),
        clock_ms=lambda: FIXED_TIME_MS,
    )
    stale_safety = MockSafetySupervisor(Settings())
    stale_reading = stale_world.telemetry()
    stale_safety.update_safety_telemetry(
        stale_reading.obstacle_distance_m, stale_reading.timestamp_ms
    )
    stale_decision = stale_safety.submit(command(), now_ms=FIXED_TIME_MS)
    assert stale_decision.reason == "sensor_stale"
    assert stale_world.robot.x_m == 0.0


def test_perception_disconnect_produces_a_stop_proposal() -> None:
    world = SimulationWorld(
        scenario=get_scenario("perception-disconnect"),
        clock_ms=lambda: FIXED_TIME_MS,
    )
    orchestrator = AgentOrchestrator(clock_ms=lambda: FIXED_TIME_MS)
    result = asyncio.run(
        orchestrator.propose(
            world.telemetry(), disconnected_agents=frozenset({"perception"})
        )
    )

    assert result.agents[0].status == "failed"
    assert result.proposal.movement_proposal.linear_mps == 0.0
    assert result.proposal.movement_proposal.angular_rps == 0.0
    safety = ready_supervisor(world)
    stop_decision = safety.submit(
        command(linear_mps=0.0, angular_rps=0.0), now_ms=FIXED_TIME_MS
    )
    assert stop_decision.decision == "approved"
    assert world.robot.x_m == 0.0


def test_duplicate_and_invalid_numeric_scenarios_do_not_move_robot() -> None:
    world = SimulationWorld(
        scenario=get_scenario("duplicate-command"),
        clock_ms=lambda: FIXED_TIME_MS,
    )
    safety = ready_supervisor(world)
    duplicate = command(linear_mps=0.0)
    first = safety.submit(duplicate, now_ms=FIXED_TIME_MS)
    replay = safety.submit(duplicate, now_ms=FIXED_TIME_MS)
    assert first.decision == "approved"
    assert replay.reason == "duplicate_request_id"

    invalid_scenario_world = SimulationWorld(
        scenario=get_scenario("invalid-numeric"),
        clock_ms=lambda: FIXED_TIME_MS,
    )
    with pytest.raises(ValidationError):
        command(linear_mps=float("nan"))
    assert world.robot.x_m == 0.0
    assert invalid_scenario_world.robot.x_m == 0.0


def test_watchdog_estop_and_explicit_fault_recovery_scenarios() -> None:
    world = SimulationWorld(
        scenario=get_scenario("watchdog-timeout"),
        clock_ms=lambda: FIXED_TIME_MS,
    )
    safety = ready_supervisor(world)
    safety.inject_watchdog_timeout()
    watchdog_decision = safety.submit(command(), now_ms=FIXED_TIME_MS)
    assert watchdog_decision.reason == "watchdog_expired"
    assert safety.state == "DEGRADED"

    estop_world = SimulationWorld(
        scenario=get_scenario("emergency-stop"),
        clock_ms=lambda: FIXED_TIME_MS,
    )
    estop_safety = ready_supervisor(estop_world)
    estop = EmergencyStopCommand(
        request_id="4" * 32,
        sequence=2,
        created_at_ms=FIXED_TIME_MS,
    )
    estop_safety.emergency_stop(estop)
    assert not estop_safety.request_recovery(True, now_ms=FIXED_TIME_MS)
    assert estop_safety.state == "E_STOP"

    recovery_world = SimulationWorld(
        scenario=get_scenario("fault-recovery"),
        clock_ms=lambda: FIXED_TIME_MS,
    )
    recovery_safety = ready_supervisor(recovery_world)
    recovery_safety.inject_fault()
    assert not recovery_safety.request_recovery(False, now_ms=FIXED_TIME_MS)
    assert recovery_safety.request_recovery(True, now_ms=FIXED_TIME_MS)
    motion = command(request_id="5" * 32, sequence=3)
    decision = recovery_safety.submit(motion, now_ms=FIXED_TIME_MS)
    assert decision.decision == "approved"
    recovery_world.step(motion, decision)
    assert recovery_world.robot.x_m > 0.0
