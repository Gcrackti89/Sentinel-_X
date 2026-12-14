import asyncio
import math
import time

import pytest
from pydantic import ValidationError

from ai.agent_types import (
    AgentContext,
    AgentFailure,
    EnvironmentalState,
    FaultEvent,
    RecoveryInput,
    RiskAssessment,
)
from ai.agents.navigation_agent import NavigationAgent
from ai.agents.perception_agent import PerceptionAgent
from ai.agents.recovery_agent import RecoveryAgent
from ai.agents.risk_agent import RiskAgent
from ai.orchestrator import AgentOrchestrator
from ai.protocol import AgentCommand
from simulation.sensors import SensorReading


def reading(
    *,
    timestamp_ms: int = 2_000,
    obstacle_distance_m: float = 10.0,
    battery_pct: float = 80.0,
) -> SensorReading:
    return SensorReading(
        x_m=0.0,
        y_m=0.0,
        heading_rad=0.0,
        linear_mps=0.0,
        angular_rps=0.0,
        obstacle_distance_m=obstacle_distance_m,
        battery_pct=battery_pct,
        timestamp_ms=timestamp_ms,
    )


def context(sequence: int = 1, timestamp_ms: int = 2_000) -> AgentContext:
    return AgentContext(sequence, timestamp_ms, "test-robot")


def environment(distance_m: float = 10.0) -> EnvironmentalState:
    result = PerceptionAgent(clock_ms=lambda: 2_000).run(
        reading(obstacle_distance_m=distance_m)
    )
    assert result.output is not None
    return result.output.model_copy(update={"robot_id": "test-robot"})


def test_perception_validates_sensor_data_and_detects_hazards() -> None:
    agent = PerceptionAgent(clock_ms=lambda: 2_000)

    detected = agent.run(reading(obstacle_distance_m=1.2))
    stale = agent.run(reading(timestamp_ms=999))
    invalid = agent.run(reading(battery_pct=101.0))
    out_of_range = agent.run(reading(obstacle_distance_m=51.0))

    assert detected.status == "caution"
    assert detected.output is not None
    assert detected.output.obstacle_detected
    assert detected.output.hazards[0].code == "obstacle_proximity"
    assert stale.status == "failed"
    assert "stale" in stale.detail
    assert invalid.status == "failed"
    assert invalid.output is None
    assert out_of_range.status == "failed"


def test_navigation_creates_a_bounded_structured_proposal() -> None:
    result = NavigationAgent().run((environment(), context()))

    assert result.output is not None
    assert result.output.agent_id == "navigation"
    assert result.output.sequence == 1
    assert result.output.robot_id == "test-robot"
    assert result.output.movement_proposal.linear_mps == pytest.approx(0.35)
    assert abs(result.output.movement_proposal.angular_rps) <= 0.5


def test_risk_agent_stops_for_close_obstacle_and_stale_sensor() -> None:
    env = environment(distance_m=0.4)
    candidate = NavigationAgent().run((env, context())).output
    assert candidate is not None
    risk = RiskAgent(clock_ms=lambda: 2_000)
    close_result = risk.run((env, candidate, context()))

    fresh_env = environment()
    fresh_candidate = NavigationAgent().run((fresh_env, context())).output
    assert fresh_candidate is not None
    stale_risk = RiskAgent(clock_ms=lambda: 4_000).run(
        (fresh_env, fresh_candidate, context())
    )

    assert close_result.status == "caution"
    assert isinstance(close_result.output, RiskAssessment)
    assert close_result.output.risk_score >= 0.7
    assert close_result.output.command.movement_proposal.linear_mps == 0.0
    assert stale_risk.status == "caution"
    assert isinstance(stale_risk.output, RiskAssessment)
    assert stale_risk.output.command.movement_proposal.linear_mps == 0.0
    assert any("stale" in risk_text for risk_text in stale_risk.output.risks)


def test_recovery_stops_for_faults_and_preserves_a_safe_candidate() -> None:
    env = environment()
    candidate = NavigationAgent().run((env, context())).output
    assert candidate is not None
    agent = RecoveryAgent()
    normal = agent.run(RecoveryInput(context(), env, candidate, (), ()))
    fault = agent.run(
        RecoveryInput(
            context(),
            env,
            candidate,
            (),
            (FaultEvent("watchdog_timeout", "agent heartbeat expired"),),
        )
    )
    failed_agent = agent.run(
        RecoveryInput(
            context(),
            env,
            candidate,
            (AgentFailure("navigation", "timeout", "execution exceeded limit"),),
            (),
        )
    )

    assert normal.output is not None
    assert normal.output.movement_proposal.linear_mps == pytest.approx(0.35)
    assert fault.output is not None
    assert fault.output.agent_id == "recovery"
    assert fault.output.movement_proposal.linear_mps == 0.0
    assert failed_agent.output is not None
    assert failed_agent.output.movement_proposal.angular_rps == 0.0


def test_agent_command_schema_rejects_malformed_and_non_finite_data() -> None:
    environment_state = environment()
    command = NavigationAgent().run((environment_state, context())).output
    assert command is not None
    payload = command.model_dump()

    assert AgentCommand.model_validate(payload).sequence == 1
    assert AgentCommand.model_validate_json(command.model_dump_json()).sequence == 1
    with pytest.raises(ValidationError):
        AgentCommand.model_validate({**payload, "unknown": True})
    with pytest.raises(ValidationError):
        AgentCommand.model_validate(
            {
                **payload,
                "movement_proposal": {"linear_mps": math.nan, "angular_rps": 0.0},
            }
        )
    with pytest.raises(ValidationError):
        AgentCommand.model_validate(
            {key: value for key, value in payload.items() if key != "robot_id"}
        )


def test_orchestrator_tracks_sequence_and_publishes_all_decisions() -> None:
    orchestrator = AgentOrchestrator(
        max_sensor_age_ms=1000, clock_ms=lambda: 2_000, robot_id="test-robot"
    )
    first = asyncio.run(orchestrator.propose(reading()))
    second = asyncio.run(orchestrator.propose(reading()))

    assert first.proposal.sequence == 1
    assert second.proposal.sequence == 2
    assert {event.agent_id for event in first.events} == {
        "perception",
        "navigation",
        "risk",
        "recovery",
    }
    assert all(event.output is not None for event in first.events)
    assert set(orchestrator.health) == {
        "perception",
        "navigation",
        "risk",
        "recovery",
    }


def test_orchestrator_timeouts_become_visible_safe_stop_proposals() -> None:
    class SlowPerception(PerceptionAgent):
        def run(self, value: SensorReading):
            time.sleep(0.03)
            return super().run(value)

    orchestrator = AgentOrchestrator(
        agent_timeout_s=0.001,
        max_sensor_age_ms=1000,
        clock_ms=lambda: 2_000,
        perception=SlowPerception(clock_ms=lambda: 2_000),
    )
    result = asyncio.run(orchestrator.propose(reading()))

    assert result.agents[0].status == "timeout"
    assert result.proposal.agent_id == "recovery"
    assert result.proposal.movement_proposal.linear_mps == 0.0
    assert result.proposal.movement_proposal.angular_rps == 0.0
    assert result.events[0].output is None
    assert result.events[-1].output is not None


def test_orchestrator_agent_exception_is_recorded_and_stops() -> None:
    class BrokenNavigation(NavigationAgent):
        def run(self, value):
            raise RuntimeError("navigation calculation failed")

    orchestrator = AgentOrchestrator(
        max_sensor_age_ms=1000,
        clock_ms=lambda: 2_000,
        robot_id="test-robot",
        navigation=BrokenNavigation(),
    )
    result = asyncio.run(orchestrator.propose(reading()))

    assert result.agents[1].status == "failed"
    assert result.agents[2].status == "skipped"
    assert result.proposal.movement_proposal.linear_mps == 0.0
    assert "navigation" in result.proposal.hazard_information.summary
