from collections.abc import Callable
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from app.application.abstractions.agent_tool import AgentTool
from app.application.abstractions.llm_model import ToolDefinition

TArgs = TypeVar("TArgs", bound=BaseModel)


def make_pydantic_tool(
  name: str,
  description: str,
  handler: Callable[[TArgs], str],
  args_schema: type[TArgs] | None = None,
) -> AgentTool:
  if args_schema is not None:
    schema = args_schema.model_json_schema()
    schema.pop("title", None)
  else:
    schema = {"type": "object", "properties": {}, "required": []}

  def _wrapped(raw_args: dict[str, Any]) -> str:
    try:
      if args_schema is not None:
        parsed = args_schema.model_validate(raw_args or {})
        return handler(parsed)
      return handler(None)  
    except ValidationError as e:
      return f"Lỗi tham số khi gọi '{name}': {e}"
    except Exception as e: 
      return f"Lỗi khi thực thi '{name}': {e}"

  return AgentTool(
    definition=ToolDefinition(
      name=name,
      description=description,
      parameters=schema,
    ),
    handler=_wrapped,
  )
