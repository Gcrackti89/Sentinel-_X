from dataclasses import dataclass
from typing import Generic, Literal, TypeVar

InputT = TypeVar("InputT")
OutputT = TypeVar("OutputT")
AgentExecutionStatus = Literal["healthy", "caution", "failed", "timeout"]


@dataclass(frozen=True)
class AgentResult(Generic[OutputT]):
    agent: str
    status: AgentExecutionStatus
    output: OutputT | None
    detail: str


class BaseAgent(Generic[InputT, OutputT]):
    name = "agent"

    def run(self, value: InputT) -> AgentResult[OutputT]:
        raise NotImplementedError
