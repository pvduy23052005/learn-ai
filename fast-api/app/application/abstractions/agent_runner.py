from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.domain.conversation import ChatMessage


@dataclass(frozen=True)
class AgentStepLog:
  step: int
  tool_name: str
  arguments: dict[str, Any]
  output_preview: str


@dataclass(frozen=True)
class AgentRunResult:
  answer: str
  steps: list[AgentStepLog] = field(default_factory=list)


class AbstractAgentRunner(ABC):
  @abstractmethod
  def run(
    self,
    history: list[ChatMessage],
    question: str,
    max_steps: int = 5,
  ) -> AgentRunResult:
    pass
