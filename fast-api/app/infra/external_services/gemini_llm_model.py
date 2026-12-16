import logging
from collections.abc import Iterator

from google import genai
from google.genai import types

from app.application.abstractions.llm_model import (
  AbstractLLMModel,
  AgentMessage,
  AgentTurnResponse,
  ToolCall,
  ToolDefinition,
)

logger = logging.getLogger(__name__)


class GeminiLLMModel(AbstractLLMModel):
  def __init__(
    self,
    api_key: str,
    model_name: str = "gemini-3.5-flash-lite",
    temperature: float = 0.2,
  ):
    if not api_key or not api_key.strip():
      raise ValueError("GEMINI_API_KEY chưa được cấu hình")
    if not model_name or not model_name.strip():
      raise ValueError("GEMINI_CHAT_MODEL chưa được cấu hình")
    self._client = genai.Client(api_key=api_key)
    self._model_name = model_name
    self._temperature = temperature

  def stream_answer(
    self,
    system_instruction: str,
    prompt: str,
  ) -> Iterator[str]:
    config = types.GenerateContentConfig(
      system_instruction=system_instruction,
      temperature=self._temperature,
    )
    has_text = False
    for chunk in self._client.models.generate_content_stream(
      model=self._model_name,
      contents=prompt,
      config=config,
    ):
      if text := (getattr(chunk, "text", None) or ""):
        has_text = True
        yield text
    if not has_text:
      logger.warning("Gemini stream returned no text (model=%s)", self._model_name)

  def generate_with_tools(
    self,
    system_instruction: str,
    messages: list[AgentMessage],
    tools: list[ToolDefinition],
    allow_tools: bool = True,
  ) -> AgentTurnResponse:
    contents = _to_gemini_contents(messages)
    gemini_tools = (
      [
        types.Tool(
          function_declarations=[
            types.FunctionDeclaration(
              name=t.name,
              description=t.description,
              parameters_json_schema=t.parameters,
            )
            for t in tools
          ]
        )
      ]
      if tools
      else None
    )
    tool_mode = "AUTO" if (allow_tools and tools) else "NONE"
    config = types.GenerateContentConfig(
      system_instruction=system_instruction,
      temperature=self._temperature,
      tools=gemini_tools,
      tool_config=types.ToolConfig(
        function_calling_config=types.FunctionCallingConfig(mode=tool_mode)
      )
      if gemini_tools
      else None,
      automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )
    response = self._client.models.generate_content(
      model=self._model_name,
      contents=contents,
      config=config,
    )
    calls = [
      ToolCall(
        id=f"call_{idx}",
        name=call.name or "",
        arguments=dict(call.args or {}),
      )
      for idx, call in enumerate(response.function_calls or [], start=1)
    ]
    text = "" if calls else (response.text or "").strip()
    return AgentTurnResponse(content=text, tool_calls=calls)


def _to_gemini_contents(messages: list[AgentMessage]) -> list[types.Content]:
  contents: list[types.Content] = []
  idx = 0
  while idx < len(messages):
    msg = messages[idx]
    if msg.role == "tool":
      tool_parts: list[types.Part] = []
      while idx < len(messages) and messages[idx].role == "tool":
        t_msg = messages[idx]
        tool_parts.append(
          types.Part.from_function_response(
            name=t_msg.tool_name or "",
            response={"result": t_msg.content},
          )
        )
        idx += 1
      contents.append(types.Content(role="tool", parts=tool_parts))
      continue

    if msg.role == "assistant":
      parts: list[types.Part] = []
      if msg.content:
        parts.append(types.Part.from_text(text=msg.content))
      for tc in msg.tool_calls:
        parts.append(types.Part.from_function_call(name=tc.name, args=tc.arguments))
      if not parts:
        parts.append(types.Part.from_text(text=""))
      contents.append(types.Content(role="model", parts=parts))
    else:
      contents.append(
        types.Content(role="user", parts=[types.Part.from_text(text=msg.content)])
      )
    idx += 1
  return contents
