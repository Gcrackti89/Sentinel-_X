import asyncio
import logging
import math
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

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
from ai.base_agent import AgentResult, BaseAgent
from ai.protocol import AgentCommand, Hazard, HazardInformation, MovementProposal
from simulation.sensors import SensorReading

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AgentStatus:
    name: str
    status: str
    detail: str
    latency_ms: float


@dataclass(frozen=True)
class AgentEvent:
    agent_id: str
    sequence: int
    simulation_timestamp_ms: int
    status: str
    detail: str
    latency_ms: float
    output: dict[str, Any] | None


@dataclass(frozen=True)
class OrchestrationResult:
    proposal: AgentCommand
    agents: tuple[AgentStatus, ...]
    events: tuple[AgentEvent, ...]


class AgentOrchestrator:
    """Runs deterministic agents and emits proposals; it has no actuator authority."""

    def __init__(
        self,
        agent_timeout_s: float = 0.2,
        max_sensor_age_ms: int = 250,
        max_sensor_range_m: float = 50.0,
        robot_id: str = "virtual-robot-1",
        clock_ms: Callable[[], int] | None = None,
        perception: BaseAgent[Any, Any] | None = None,
        navigation: BaseAgent[Any, Any] | None = None,
        risk: BaseAgent[Any, Any] | None = None,
        recovery: BaseAgent[Any, Any] | None = None,
    ) -> None:
        if not math.isfinite(agent_timeout_s) or agent_timeout_s <= 0:
            raise ValueError("agent_timeout_s must be finite and positive")
        if max_sensor_age_ms <= 0:
            raise ValueError("max_sensor_age_ms must be positive")
        if not math.isfinite(max_sensor_range_m) or max_sensor_range_m <= 0:
            raise ValueError("max_sensor_range_m must be finite and positive")
        if not isinstance(robot_id, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", robot_id
        ):
            raise ValueError("robot_id must be a non-empty protocol-safe identifier")
        self.agent_timeout_s = agent_timeout_s
        self.robot_id = robot_id
        self._clock_ms = clock_ms or (lambda: int(time.time() * 1000))
        self.perception = perception or PerceptionAgent(
            max_sensor_age_ms=max_sensor_age_ms,
            clock_ms=self._clock_ms,
            robot_id=robot_id,
            max_sensor_range_m=min(max_sensor_range_m, 1000.0),
        )
        self.navigation = navigation or NavigationAgent()
        self.risk = risk or RiskAgent(
            max_sensor_age_ms=max_sensor_age_ms, clock_ms=self._clock_ms
        )
        self.recovery = recovery or RecoveryAgent()
        self._sequence = 0
        self._sequence_lock = asyncio.Lock()
        self._health: dict[str, AgentStatus] = {}

    @property
    def health(self) -> dict[str, AgentStatus]:
        return dict(self._health)

    async def propose(
        self,
        telemetry: SensorReading,
        fault_events: tuple[FaultEvent, ...] = (),
        disconnected_agents: frozenset[str] = frozenset(),
    ) -> OrchestrationResult:
        known_agents = {"perception", "navigation", "risk", "recovery"}
        if not disconnected_agents <= known_agents:
            raise ValueError("disconnected_agents contains an unknown agent")
        sequence = await self._next_sequence()
        timestamp = self._valid_timestamp(telemetry.timestamp_ms)
        context = AgentContext(sequence, timestamp, self.robot_id)
        statuses: list[AgentStatus] = []
        events: list[AgentEvent] = []
        failures: list[AgentFailure] = []

        perception_result, status, failure = await self._execute(
            self.perception,
            telemetry,
            context,
            disconnected="perception" in disconnected_agents,
        )
        self._record(
            status,
            context,
            events,
            perception_result.output if perception_result else None,
        )
        statuses.append(status)
        if failure is not None:
            failures.append(failure)
        environment = (
            perception_result.output
            if perception_result is not None
            and isinstance(perception_result.output, EnvironmentalState)
            else None
        )

        navigation_command: AgentCommand | None = None
        risk_command: AgentCommand | None = None
        if environment is None:
            for agent in (self.navigation, self.risk):
                skipped = self._skipped_status(
                    agent.name, "skipped: perception unavailable"
                )
                statuses.append(skipped)
                self._record(skipped, context, events, None)
        else:
            nav_result, status, failure = await self._execute(
                self.navigation,
                (environment, context),
                context,
                disconnected="navigation" in disconnected_agents,
            )
            nav_output = nav_result.output if nav_result is not None else None
            self._record(status, context, events, nav_output)
            statuses.append(status)
            if failure is not None:
                failures.append(failure)
            if isinstance(nav_output, AgentCommand):
                navigation_command = nav_output

            if navigation_command is None:
                skipped = self._skipped_status(
                    self.risk.name, "skipped: navigation produced no valid proposal"
                )
                statuses.append(skipped)
                self._record(skipped, context, events, None)
            else:
                risk_result, status, failure = await self._execute(
                    self.risk,
                    (environment, navigation_command, context),
                    context,
                    disconnected="risk" in disconnected_agents,
                )
                risk_output = risk_result.output if risk_result is not None else None
                self._record(status, context, events, risk_output)
                statuses.append(status)
                if failure is not None:
                    failures.append(failure)
                if isinstance(risk_output, RiskAssessment):
                    risk_command = risk_output.command

        candidate = risk_command or navigation_command
        recovery_input = RecoveryInput(
            context=context,
            environment=environment,
            candidate=candidate,
            failures=tuple(failures),
            fault_events=fault_events,
        )
        recovery_result, status, failure = await self._execute(
            self.recovery,
            recovery_input,
            context,
            disconnected="recovery" in disconnected_agents,
        )
        recovery_output = (
            recovery_result.output if recovery_result is not None else None
        )
        if failure is not None:
            failures.append(failure)
        if isinstance(recovery_output, AgentCommand):
            final_proposal = recovery_output
        else:
            final_proposal = self._safe_stop(context, failures, fault_events)
            status = AgentStatus(
                name=self.recovery.name,
                status="failed",
                detail="recovery output invalid; emitted explicit zero-motion proposal",
                latency_ms=status.latency_ms,
            )
            self._health[self.recovery.name] = status
        self._record(status, context, events, final_proposal)
        statuses.append(status)

        return OrchestrationResult(
            proposal=final_proposal,
            agents=tuple(statuses),
            events=tuple(events),
        )

    async def _next_sequence(self) -> int:
        async with self._sequence_lock:
            if self._sequence >= 2**64 - 1:
                raise RuntimeError("AI proposal sequence space exhausted")
            self._sequence += 1
            return self._sequence

    async def _execute(
        self,
        agent: BaseAgent,
        value: Any,
        context: AgentContext,
        disconnected: bool = False,
    ) -> tuple[AgentResult | None, AgentStatus, AgentFailure | None]:
        if disconnected:
            detail = "simulated agent connection failure"
            status = AgentStatus(agent.name, "failed", detail, 0.0)
            return None, status, AgentFailure(agent.name, "failed", detail)
        started = time.monotonic()
        try:
            result = await asyncio.wait_for(
                asyncio.to_thread(agent.run, value), timeout=self.agent_timeout_s
            )
            if not isinstance(result, AgentResult):
                raise TypeError("agent returned an invalid result envelope")
            if result.agent != agent.name:
                raise ValueError("agent result identity does not match its runner")
            if result.status in {"failed", "timeout"}:
                latency = (time.monotonic() - started) * 1000
                status = AgentStatus(agent.name, result.status, result.detail, latency)
                return (
                    result,
                    status,
                    AgentFailure(agent.name, result.status, result.detail),
                )
            if result.status not in {"healthy", "caution"}:
                raise ValueError(
                    f"agent returned non-operational status {result.status!r}"
                )
            self._validate_output(agent.name, result.output, context)
        except TimeoutError:
            latency = (time.monotonic() - started) * 1000
            detail = f"agent exceeded {self.agent_timeout_s:.3f}s execution timeout"
            status = AgentStatus(agent.name, "timeout", detail, latency)
            logger.warning("%s: %s", agent.name, detail)
            return None, status, AgentFailure(agent.name, "timeout", detail)
        except Exception as exc:
            latency = (time.monotonic() - started) * 1000
            detail = f"{type(exc).__name__}: {exc}"
            status = AgentStatus(agent.name, "failed", detail, latency)
            logger.exception("AI agent %s failed validation or execution", agent.name)
            return None, status, AgentFailure(agent.name, "failed", detail)

        latency = (time.monotonic() - started) * 1000
        status = AgentStatus(agent.name, result.status, result.detail, latency)
        return result, status, None

    @staticmethod
    def _validate_output(agent_name: str, output: Any, context: AgentContext) -> None:
        if output is None:
            raise ValueError("agent returned no output")
        if agent_name == "perception":
            validated = EnvironmentalState.model_validate(output.model_dump())
            if (
                validated.robot_id != context.robot_id
                or validated.simulation_timestamp_ms != context.simulation_timestamp_ms
            ):
                raise ValueError("perception output does not match the current tick")
            return
        if agent_name == "risk":
            if not isinstance(output, RiskAssessment):
                raise TypeError("risk agent must return a RiskAssessment")
            if (
                not math.isfinite(output.risk_score)
                or not 0.0 <= output.risk_score <= 1.0
            ):
                raise ValueError("risk score is outside [0, 1]")
            command = output.command
        else:
            command = output
        if not isinstance(command, AgentCommand):
            raise TypeError("agent must return a validated movement proposal")
        validated_command = AgentCommand.model_validate(command.model_dump())
        if validated_command.agent_id != agent_name:
            raise ValueError("proposal agent_id does not match its producer")
        if (
            validated_command.sequence != context.sequence
            or validated_command.robot_id != context.robot_id
            or validated_command.simulation_timestamp_ms
            != context.simulation_timestamp_ms
        ):
            raise ValueError("proposal metadata does not match the current tick")

    def _record(
        self,
        status: AgentStatus,
        context: AgentContext,
        events: list[AgentEvent],
        output: Any,
    ) -> None:
        self._health[status.name] = status
        events.append(
            AgentEvent(
                agent_id=status.name,
                sequence=context.sequence,
                simulation_timestamp_ms=context.simulation_timestamp_ms,
                status=status.status,
                detail=status.detail,
                latency_ms=round(status.latency_ms, 3),
                output=self._output_summary(output),
            )
        )

    @staticmethod
    def _output_summary(output: Any) -> dict[str, Any] | None:
        if isinstance(output, EnvironmentalState):
            return output.model_dump(mode="json")
        if isinstance(output, AgentCommand):
            return output.model_dump(mode="json")
        if isinstance(output, RiskAssessment):
            return {
                "command": output.command.model_dump(mode="json"),
                "risk_score": output.risk_score,
                "risks": list(output.risks),
            }
        return None

    @staticmethod
    def _skipped_status(name: str, detail: str) -> AgentStatus:
        return AgentStatus(name, "skipped", detail, 0.0)

    def _valid_timestamp(self, timestamp_ms: Any) -> int:
        if (
            isinstance(timestamp_ms, int)
            and not isinstance(timestamp_ms, bool)
            and 0 <= timestamp_ms <= 2**63 - 1
        ):
            return timestamp_ms
        fallback = self._clock_ms()
        if not isinstance(fallback, int) or isinstance(fallback, bool) or fallback < 0:
            raise ValueError("clock_ms must return a nonnegative integer")
        return fallback

    @staticmethod
    def _safe_stop(
        context: AgentContext,
        failures: list[AgentFailure],
        fault_events: tuple[FaultEvent, ...],
    ) -> AgentCommand:
        reasons = [f"{item.agent_id} {item.status}" for item in failures]
        reasons.extend(f"fault {item.code}" for item in fault_events)
        reasons.append("recovery output unavailable")
        return AgentCommand(
            protocol_version=1,
            message_type="movement_proposal",
            agent_id="recovery",
            sequence=context.sequence,
            simulation_timestamp_ms=context.simulation_timestamp_ms,
            robot_id=context.robot_id,
            movement_proposal=MovementProposal(linear_mps=0.0, angular_rps=0.0),
            confidence=0.0,
            hazard_information=HazardInformation(
                risk_score=1.0,
                nearest_obstacle_distance_m=None,
                hazards=(
                    Hazard(
                        code="agent_failure",
                        severity="critical",
                        distance_m=None,
                        detail="; ".join(reasons)[:160],
                    ),
                ),
                summary="; ".join(reasons)[:240],
            ),
        )
