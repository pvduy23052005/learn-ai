from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.errors import GraphRecursionError

from app.application.abstractions.agent_runner import (
  AbstractAgentRunner,
  AgentRunResult,
  AgentStepLog,
)
from app.domain.conversation import ChatMessage
from app.infra.agent_graph.constants import _PREVIEW_CHARS
from app.infra.agent_graph.graph import build_agent_graph


class LangGraphAgentRunner(AbstractAgentRunner):
  """Chạy LangGraph ReAct và trả về (answer, steps) gọn cho Use Case."""

  def __init__(
    self,
    llm: BaseChatModel,
    tools: list[BaseTool],
    system_instruction: str,
  ):
    self._graph = build_agent_graph(llm, tools, system_instruction)

  def run(
    self,
    history: list[ChatMessage],
    question: str,
    max_steps: int = 5,
  ) -> AgentRunResult:
    input_msgs: list[AnyMessage] = [
      AIMessage(content=m.content)
      if m.role == "assistant"
      else HumanMessage(content=m.content)
      for m in history
    ]
    input_msgs.append(HumanMessage(content=question))

    try:
      result = self._graph.invoke(
        {"messages": input_msgs},
        config={"recursion_limit": max_steps * 2 + 2},
      )
    except GraphRecursionError:
      return AgentRunResult(answer=f"Đã đạt giới hạn {max_steps} bước xử lý.")

    return _parse_result(result["messages"][len(input_msgs) :])


def _parse_result(new_messages: list[AnyMessage]) -> AgentRunResult:
  steps: list[AgentStepLog] = []
  pending_calls: dict[str, tuple[int, str, dict]] = {}
  step_num = 0
  answer = "Xin lỗi, tôi chưa tạo được câu trả lời."

  for msg in new_messages:
    if isinstance(msg, AIMessage) and msg.tool_calls:
      step_num += 1
      for tc in msg.tool_calls:
        pending_calls[str(tc.get("id") or "")] = (
          step_num,
          str(tc.get("name") or ""),
          dict(tc.get("args") or {}),
        )
    elif isinstance(msg, ToolMessage):
      step, name, args = pending_calls.get(msg.tool_call_id, (step_num, msg.name or "", {}))
      steps.append(
        AgentStepLog(
          step=step,
          tool_name=name,
          arguments=args,
          output_preview=str(msg.content)[:_PREVIEW_CHARS],
        )
      )
    elif isinstance(msg, AIMessage) and str(msg.content).strip():
      answer = str(msg.content).strip()

  return AgentRunResult(answer=answer, steps=steps)
