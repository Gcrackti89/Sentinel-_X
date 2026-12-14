import math

from ai.agent_types import AgentContext, EnvironmentalState
from ai.base_agent import AgentResult, BaseAgent
from ai.protocol import AgentCommand, HazardInformation, MovementProposal


class NavigationAgent(BaseAgent[tuple[EnvironmentalState, AgentContext], AgentCommand]):
    name = "navigation"

    def __init__(self, goal_x_m: float = 10.0, goal_y_m: float = 0.0) -> None:
        self._goal_x_m = goal_x_m
        self._goal_y_m = goal_y_m

    def run(
        self, value: tuple[EnvironmentalState, AgentContext]
    ) -> AgentResult[AgentCommand]:
        environment, context = value
        goal_heading = math.atan2(
            self._goal_y_m - environment.y_m, self._goal_x_m - environment.x_m
        )
        heading_error = (goal_heading - environment.heading_rad + math.pi) % (
            2 * math.pi
        ) - math.pi
        linear = 0.35 if abs(heading_error) < 0.45 else 0.0
        angular = max(-0.5, min(0.5, heading_error))
        command = AgentCommand(
            protocol_version=1,
            message_type="movement_proposal",
            agent_id=self.name,
            sequence=context.sequence,
            simulation_timestamp_ms=context.simulation_timestamp_ms,
            robot_id=context.robot_id,
            movement_proposal=MovementProposal(linear_mps=linear, angular_rps=angular),
            confidence=0.9,
            hazard_information=HazardInformation(
                risk_score=0.0,
                nearest_obstacle_distance_m=environment.nearest_obstacle_distance_m,
                hazards=environment.hazards,
                summary="navigation candidate; safety review remains required",
            ),
        )
        return AgentResult(
            self.name, "healthy", command, "candidate motion points toward the goal"
        )
