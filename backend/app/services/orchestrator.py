import time
import uuid

from ai.orchestrator import AgentOrchestrator
from backend.app.config import Settings
from backend.app.schemas.commands import (
    EmergencyStopCommand,
    ProposalCommand,
    ProposalInput,
)
from simulation.world import SimulationWorld


class OrchestrationService:
    def __init__(
        self,
        settings: Settings,
        world: SimulationWorld | None,
        agents: AgentOrchestrator,
    ) -> None:
        self._settings = settings
        self.world = world
        self.agents = agents
        self._sequence = 0

    @property
    def max_linear_mps(self) -> float:
        return self._settings.max_linear_mps

    def create_command(self, motion: ProposalInput) -> ProposalCommand:
        now_ns = time.time_ns()
        self._sequence = max(self._sequence + 1, now_ns)
        created = now_ns // 1_000_000
        return ProposalCommand(
            request_id=uuid.uuid4().hex,
            sequence=self._sequence,
            created_at_ms=created,
            expires_at_ms=created + self._settings.max_command_age_ms,
            linear_mps=motion.linear_mps,
            angular_rps=motion.angular_rps,
        )

    def create_estop_command(self) -> EmergencyStopCommand:
        self._sequence = max(self._sequence + 1, time.time_ns())
        return EmergencyStopCommand(
            request_id=uuid.uuid4().hex,
            sequence=self._sequence,
            created_at_ms=time.time_ns() // 1_000_000,
        )

    async def agent_proposal(self):
        if self.world is None:
            raise RuntimeError("agent proposals require an available telemetry source")
        reading = self.world.telemetry()
        disconnected_agents = (
            frozenset({"perception"})
            if self.world.scenario.injection == "perception_disconnect"
            else frozenset()
        )
        return await self.agents.propose(
            reading, disconnected_agents=disconnected_agents
        )
