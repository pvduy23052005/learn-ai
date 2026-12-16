import json
from dataclasses import dataclass, field
from typing import Any

from app.application.abstractions.agent_tool import AgentTool
from app.application.abstractions.conversation_repository import (
  AbstractConversationRepository,
)
from app.application.abstractions.llm_model import (
  AbstractLLMModel,
  AgentMessage,
  ToolDefinition,
)
from app.domain.exceptions import BadRequestError, NotFoundError

_MIN_STEPS: int = 1
_MAX_STEPS: int = 10
_DEFAULT_HISTORY_LIMIT: int = 6
_MAX_TOOL_OUTPUT_CHARS: int = 4000
_PREVIEW_CHARS: int = 200


@dataclass(frozen=True)
class AgentAskInput:
  question: str
  conversation_id: str | None = None
  max_steps: int = 5


@dataclass(frozen=True)
class AgentStepLog:
  step: int
  tool_name: str
  arguments: dict[str, Any]
  output_preview: str


@dataclass(frozen=True)
class AgentAskOutput:
  conversation_id: str
  answer: str
  steps: list[AgentStepLog] = field(default_factory=list)


class AgentAskUseCase:
  def __init__(
    self,
    llm_model: AbstractLLMModel,
    conversation_repository: AbstractConversationRepository,
    tools: list[AgentTool],
    system_instruction: str,
    history_limit: int = _DEFAULT_HISTORY_LIMIT,
  ):
    self.llm_model = llm_model
    self.conversation_repository = conversation_repository
    self.tools = tools
    self.system_instruction = system_instruction
    self.history_limit = history_limit
    self._tool_defs: list[ToolDefinition] = [t.definition for t in tools]
    self._tool_map: dict[str, AgentTool] = {t.definition.name: t for t in tools}

  def execute(self, agent_input: AgentAskInput) -> AgentAskOutput:
    question = agent_input.question.strip()
    if not question:
      raise BadRequestError("Câu hỏi không được để trống")
    if not (_MIN_STEPS <= agent_input.max_steps <= _MAX_STEPS):
      raise BadRequestError(
        f"max_steps phải nằm trong khoảng {_MIN_STEPS} đến {_MAX_STEPS}"
      )

    conversation_id = self._resolve_conversation_id(
      agent_input.conversation_id, question
    )
    history = self.conversation_repository.get_recent_messages(
      conversation_id=conversation_id,
      limit=self.history_limit,
    )

    messages: list[AgentMessage] = [
      AgentMessage(role=msg.role, content=msg.content) for msg in history
    ]
    messages.append(AgentMessage(role="user", content=question))

    steps: list[AgentStepLog] = []
    seen_calls: set[str] = set()
    final_answer = ""

    for step in range(1, agent_input.max_steps + 1):
      allow_tools = step < agent_input.max_steps
      turn = self.llm_model.generate_with_tools(
        system_instruction=self.system_instruction,
        messages=messages,
        tools=self._tool_defs,
        allow_tools=allow_tools,
      )
      if not turn.tool_calls:
        final_answer = turn.content or "Xin lỗi, tôi chưa tạo được câu trả lời."
        break

      messages.append(
        AgentMessage(
          role="assistant",
          content=turn.content,
          tool_calls=turn.tool_calls,
        )
      )
      for call in turn.tool_calls:
        result = self._run_guarded_tool(call.name, call.arguments, seen_calls)
        steps.append(
          AgentStepLog(
            step=step,
            tool_name=call.name,
            arguments=call.arguments,
            output_preview=result[:_PREVIEW_CHARS],
          )
        )
        messages.append(
          AgentMessage(
            role="tool",
            content=result,
            tool_name=call.name,
          )
        )
    else:
      final_answer = f"Đã đạt giới hạn {agent_input.max_steps} bước xử lý."

    try:
      self.conversation_repository.add_message(
        conversation_id=conversation_id,
        role="user",
        content=question,
      )
      self.conversation_repository.add_message(
        conversation_id=conversation_id,
        role="assistant",
        content=final_answer,
      )
      self.conversation_repository.commit()
    except Exception:
      self.conversation_repository.rollback()
      raise

    return AgentAskOutput(
      conversation_id=conversation_id,
      answer=final_answer,
      steps=steps,
    )

  def _resolve_conversation_id(
    self,
    conversation_id: str | None,
    question: str,
  ) -> str:
    if conversation_id and conversation_id.strip():
      existing = self.conversation_repository.get_by_id(conversation_id.strip())
      if existing is None:
        raise NotFoundError(
          f"Không tìm thấy conversation với id='{conversation_id}'"
        )
      return existing.id

    created = self.conversation_repository.create(title=question[:80])
    return created.id

  def _run_guarded_tool(
    self,
    name: str,
    arguments: dict[str, Any],
    seen_calls: set[str],
  ) -> str:
    tool = self._tool_map.get(name)
    if tool is None:
      return (
        f"Lỗi: Tool '{name}' không tồn tại. "
        f"Các tool hợp lệ: {list(self._tool_map.keys())}"
      )

    call_key = f"{name}:{json.dumps(arguments, sort_keys=True, ensure_ascii=False)}"
    if call_key in seen_calls:
      return (
        "Nhắc nhở: Bạn vừa gọi tool này với đúng tham số y hệt và đã có kết quả. "
        "Hãy thử từ khóa/tham số khác hoặc tổng hợp câu trả lời từ dữ liệu đã có."
      )
    seen_calls.add(call_key)

    result = tool.handler(arguments)
    if len(result) > _MAX_TOOL_OUTPUT_CHARS:
      result = (
        result[:_MAX_TOOL_OUTPUT_CHARS]
        + f"\n... [Đã cắt bớt, tổng gốc {len(result)} ký tự]"
      )
    return result
