from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any

from app.domain.conversation import ChatMessage

MIN_AGENT_STEPS: int = 1
MAX_AGENT_STEPS: int = 10
DEFAULT_AGENT_MAX_STEPS: int = 5
DEFAULT_HISTORY_LIMIT: int = 6


class AgentEventType(StrEnum):
  TOOL_CALL = "tool_call"
  TOOL_RESULT = "tool_result"
  TOKEN = "token"
  DONE = "done"
  ERROR = "error"


@dataclass(frozen=True)
class AgentToolCallEvent:
  step: int
  tool_name: str
  arguments: dict[str, Any]
  tool_call_id: str = ""
  event: AgentEventType = AgentEventType.TOOL_CALL

  def to_payload(self) -> dict[str, Any]:
    data = asdict(self)
    data.pop("event", None)
    return data


@dataclass(frozen=True)
class AgentToolResultEvent:
  step: int
  tool_name: str
  output_preview: str
  tool_call_id: str = ""
  event: AgentEventType = AgentEventType.TOOL_RESULT

  def to_payload(self) -> dict[str, Any]:
    data = asdict(self)
    data.pop("event", None)
    return data


@dataclass(frozen=True)
class AgentTokenEvent:
  text: str
  event: AgentEventType = AgentEventType.TOKEN

  def to_payload(self) -> dict[str, Any]:
    return {"text": self.text}


@dataclass(frozen=True)
class AgentDoneEvent:
  conversation_id: str
  answer: str
  event: AgentEventType = AgentEventType.DONE

  def to_payload(self) -> dict[str, Any]:
    data = asdict(self)
    data.pop("event", None)
    return data


@dataclass(frozen=True)
class AgentErrorEvent:
  error: str
  message: str
  event: AgentEventType = AgentEventType.ERROR

  def to_payload(self) -> dict[str, Any]:
    data = asdict(self)
    data.pop("event", None)
    return data


AgentStreamEvent = AgentToolCallEvent | AgentToolResultEvent | AgentTokenEvent


class AbstractAgentRunner(ABC):
  @abstractmethod
  def stream(
    self,
    history: list[ChatMessage],
    question: str,
    max_steps: int = DEFAULT_AGENT_MAX_STEPS,
  ) -> Iterator[AgentStreamEvent]:
    pass
