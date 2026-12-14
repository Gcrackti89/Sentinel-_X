from ai.agent_types import RecoveryInput
from ai.base_agent import AgentResult, BaseAgent
from ai.protocol import AgentCommand, Hazard, HazardInformation, MovementProposal


class RecoveryAgent(BaseAgent[RecoveryInput, AgentCommand]):
    name = "recovery"

    def run(self, value: RecoveryInput) -> AgentResult[AgentCommand]:
        stop_reasons = [
            f"{failure.agent_id} {failure.status}: {failure.detail}"
            for failure in value.failures
        ]
        stop_reasons.extend(
            f"fault {fault.code}: {fault.detail}" for fault in value.fault_events
        )
        environment = value.environment
        candidate = value.candidate

        if environment is None:
            stop_reasons.append("environmental state is unavailable")
        elif environment.battery_pct <= 5.0:
            stop_reasons.append("battery is critically low")
        if candidate is None:
            stop_reasons.append("no validated candidate is available")
        elif candidate.hazard_information.risk_score >= 0.7:
            stop_reasons.append("risk assessment requires a stop")

        stopping = bool(stop_reasons)
        motion = (
            MovementProposal(linear_mps=0.0, angular_rps=0.0)
            if stopping
            else candidate.movement_proposal
        )
        hazards = list(environment.hazards) if environment is not None else []
        if stopping:
            hazards.append(
                Hazard(
                    code="recovery_stop",
                    severity="high",
                    distance_m=(
                        environment.nearest_obstacle_distance_m
                        if environment is not None
                        else None
                    ),
                    detail="recovery agent proposes zero motion pending safe review",
                )
            )
        risk_score = (
            max(candidate.hazard_information.risk_score, 0.8)
            if stopping and candidate is not None
            else 0.8
            if stopping
            else candidate.hazard_information.risk_score
        )
        summary = "; ".join(stop_reasons) if stopping else "no recovery action needed"
        command = AgentCommand(
            protocol_version=1,
            message_type="movement_proposal",
            agent_id=self.name,
            sequence=value.context.sequence,
            simulation_timestamp_ms=value.context.simulation_timestamp_ms,
            robot_id=value.context.robot_id,
            movement_proposal=motion,
            confidence=0.0 if stopping else candidate.confidence,
            hazard_information=HazardInformation(
                risk_score=risk_score,
                nearest_obstacle_distance_m=(
                    environment.nearest_obstacle_distance_m
                    if environment is not None
                    else None
                ),
                hazards=tuple(hazards),
                summary=summary,
            ),
        )
        status = "caution" if stopping else "healthy"
        detail = (
            "recovery proposes stop; QNX safety decision is still required"
            if stopping
            else "no recovery action needed"
        )
        return AgentResult(self.name, status, command, detail)
