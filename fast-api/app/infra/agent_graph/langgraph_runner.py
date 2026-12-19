from collections.abc import Iterator, Mapping
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
  AIMessage,
  AIMessageChunk,
  AnyMessage,
  HumanMessage,
)
from langchain_core.tools import BaseTool
from langgraph.errors import GraphRecursionError

from app.application.abstractions.agent_runner import (
  DEFAULT_AGENT_MAX_STEPS,
  AbstractAgentRunner,
  AgentStreamEvent,
  AgentTokenEvent,
  AgentToolCallEvent,
  AgentToolResultEvent,
)
from app.domain.conversation import ChatMessage
from app.infra.agent_graph.constants import PREVIEW_CHARS, NodeName
from app.infra.agent_graph.graph import build_agent_graph


class LangGraphAgentRunner(AbstractAgentRunner):

  def __init__(
    self,
    llm: BaseChatModel,
    tools: list[BaseTool],
    system_instruction: str,
  ):
    self._graph = build_agent_graph(llm, tools, system_instruction)

  def stream(
    self,
    history: list[ChatMessage],
    question: str,
    max_steps: int = DEFAULT_AGENT_MAX_STEPS,
  ) -> Iterator[AgentStreamEvent]:
    input_msgs = self._to_input_messages(history, question)
    step_num = 0
    has_emitted_text = False

    initial_state = {
      "messages": input_msgs,
      "question": question,
      "search_attempts": 0,
      "best_score": 0.0,
      "sources": [],
    }

    try:
      for mode, chunk in self._graph.stream(
        initial_state,
        config={"recursion_limit": max_steps * 3 + 2},
        stream_mode=["updates", "messages"],
      ):
        if mode == "messages":
          if token_event := self._extract_message_token(chunk):
            has_emitted_text = True
            yield token_event
        elif mode == "updates":
          step_num, events = self._extract_update_events(chunk, step_num)
          yield from events
    except GraphRecursionError:
      prefix = "\n\n" if has_emitted_text else ""
      yield AgentTokenEvent(text=f"{prefix}Đã đạt giới hạn {max_steps} bước xử lý.")

  @staticmethod
  def _to_input_messages(
    history: list[ChatMessage],
    question: str,
  ) -> list[AnyMessage]:
    msgs: list[AnyMessage] = [
      AIMessage(content=m.content)
      if m.role == "assistant"
      else HumanMessage(content=m.content)
      for m in history
    ]
    msgs.append(HumanMessage(content=question))
    return msgs

  @classmethod
  def _extract_message_token(
    cls,
    chunk: tuple[Any, dict[str, Any]],
  ) -> AgentTokenEvent | None:
    msg_chunk, metadata = chunk
    if metadata.get("langgraph_node") != NodeName.AGENT:
      return None
    if not isinstance(msg_chunk, (AIMessage, AIMessageChunk)):
      return None
    if getattr(msg_chunk, "tool_calls", None) or getattr(
      msg_chunk, "tool_call_chunks", None
    ):
      return None
    if text := cls._extract_text(msg_chunk.content):
      return AgentTokenEvent(text=text)
    return None

  @staticmethod
  def _extract_update_events(
    chunk: dict[str, Any],
    step_num: int,
  ) -> tuple[int, list[AgentStreamEvent]]:
    events: list[AgentStreamEvent] = []
    for node_name, update in chunk.items():
      messages = (update or {}).get("messages") or []
      if not messages:
        continue

      if node_name == NodeName.AGENT:
        tool_calls = getattr(messages[-1], "tool_calls", None) or []
        if tool_calls:
          step_num += 1
          for tc in tool_calls:
            raw_args = tc.get("args")
            arguments = (
              dict(raw_args)
              if isinstance(raw_args, Mapping)
              else ({"raw": str(raw_args)} if raw_args is not None else {})
            )
            events.append(
              AgentToolCallEvent(
                step=step_num,
                tool_name=str(tc.get("name") or ""),
                arguments=arguments,
                tool_call_id=str(tc.get("id") or ""),
              )
            )
      elif node_name == NodeName.TOOLS:
        for tool_msg in messages:
          content = "" if tool_msg.content is None else str(tool_msg.content)
          events.append(
            AgentToolResultEvent(
              step=step_num,
              tool_name=str(getattr(tool_msg, "name", "") or ""),
              output_preview=content[:PREVIEW_CHARS],
              tool_call_id=str(getattr(tool_msg, "tool_call_id", "") or ""),
            )
          )
    return step_num, events

  @staticmethod
  def _extract_text(content: Any) -> str:
    if isinstance(content, str):
      return content
    if isinstance(content, list):
      parts: list[str] = []
      for block in content:
        if isinstance(block, str):
          parts.append(block)
        elif isinstance(block, dict) and block.get("type") == "text":
          parts.append(str(block.get("text") or ""))
      return "".join(parts)
    return ""
