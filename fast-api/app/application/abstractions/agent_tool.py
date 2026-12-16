from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.application.abstractions.llm_model import ToolDefinition


@dataclass(frozen=True)
class AgentTool:
  definition: ToolDefinition
  handler: Callable[[dict[str, Any]], str]
