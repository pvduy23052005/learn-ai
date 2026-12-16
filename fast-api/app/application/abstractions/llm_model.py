from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolDefinition:
  name: str
  description: str
  parameters: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
  id: str
  name: str
  arguments: dict[str, Any]

@dataclass(frozen=True)
class AgentMessage:
  role: str
  content: str = ""
  tool_calls: list[ToolCall] = field(default_factory=list)
  tool_name: str | None = None

@dataclass(frozen=True)
class AgentTurnResponse:
  content: str
  tool_calls: list[ToolCall] = field(default_factory=list)


class AbstractLLMModel(ABC):
  @abstractmethod
  def stream_answer(
    self,
    system_instruction: str,
    prompt: str,
  ) -> Iterator[str]:
    pass

  def generate_with_tools(
    self,
    system_instruction: str,
    messages: list[AgentMessage],
    tools: list[ToolDefinition],
    allow_tools: bool = True,
  ) -> AgentTurnResponse:
    raise NotImplementedError("Model này chưa hỗ trợ tool calling")
