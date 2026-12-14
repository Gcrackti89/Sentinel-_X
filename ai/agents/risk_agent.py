import math
import time
from collections.abc import Callable

from ai.agent_types import AgentContext, EnvironmentalState, RiskAssessment
from ai.base_agent import AgentResult, BaseAgent
from ai.protocol import AgentCommand, HazardInformation, MovementProposal


class RiskAgent(
    BaseAgent[tuple[EnvironmentalState, AgentCommand, AgentContext], RiskAssessment]
):
    name = "risk"

    def __init__(
        self,
        max_sensor_age_ms: int = 1000,
        clock_ms: Callable[[], int] | None = None,
        caution_distance_m: float = 3.0,
    ) -> None:
        if max_sensor_age_ms <= 0:
            raise ValueError("max_sensor_age_ms must be positive")
        if not math.isfinite(caution_distance_m) or caution_distance_m <= 0:
            raise ValueError("caution_distance_m must be finite and positive")
        self._max_sensor_age_ms = max_sensor_age_ms
        self._clock_ms = clock_ms or (lambda: int(time.time() * 1000))
        self._caution_distance_m = caution_distance_m

    def run(
        self, value: tuple[EnvironmentalState, AgentCommand, AgentContext]
    ) -> AgentResult[RiskAssessment]:
        environment, candidate, context = value
        risks: list[str] = []
        distance_m = environment.nearest_obstacle_distance_m
        speed_mps = abs(candidate.movement_proposal.linear_mps)
        age_ms = self._clock_ms() - environment.simulation_timestamp_ms

        if age_ms < 0 or age_ms > self._max_sensor_age_ms:
            risks.append("sensor telemetry is stale or future-dated")
        if distance_m <= self._caution_distance_m:
            risks.append(f"obstacle clearance is {distance_m:.2f} m")
        if speed_mps > 0.5 and distance_m < 2.0:
            risks.append("proposed speed is high for the available clearance")
        if environment.battery_pct <= 5.0:
            risks.append("battery is critically low")

        distance_risk = max(0.0, 1.0 - distance_m / self._caution_distance_m)
        speed_risk = min(1.0, speed_mps / 1.0) * 0.25
        risk_score = max(distance_risk, speed_risk)
        if age_ms < 0 or age_ms > self._max_sensor_age_ms:
            risk_score = 1.0
        if environment.battery_pct <= 5.0:
            risk_score = max(risk_score, 0.8)
        unsafe = bool(risks) and (
            risk_score >= 0.7
            or distance_m <= 0.5
            or age_ms < 0
            or age_ms > self._max_sensor_age_ms
            or environment.battery_pct <= 5.0
        )

        motion = (
            MovementProposal(linear_mps=0.0, angular_rps=0.0)
            if unsafe
            else candidate.movement_proposal
        )
        summary = "; ".join(risks) if risks else "no configured risk trigger detected"
        command = AgentCommand(
            protocol_version=1,
            message_type="movement_proposal",
            agent_id=self.name,
            sequence=context.sequence,
            simulation_timestamp_ms=context.simulation_timestamp_ms,
            robot_id=context.robot_id,
            movement_proposal=motion,
            confidence=0.0 if unsafe else candidate.confidence,
            hazard_information=HazardInformation(
                risk_score=risk_score,
                nearest_obstacle_distance_m=distance_m,
                hazards=environment.hazards,
                summary=summary,
            ),
        )
        result = RiskAssessment(command, risk_score, tuple(risks))
        status = "caution" if risks else "healthy"
        detail = summary if risks else "risk checks passed"
        return AgentResult(self.name, status, result, detail)
