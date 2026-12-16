import unittest
from collections.abc import Iterator
from datetime import datetime, timezone

from app.application.abstractions.agent_tool import AgentTool
from app.application.abstractions.conversation_repository import (
  AbstractConversationRepository,
)
from app.application.abstractions.llm_model import (
  AbstractLLMModel,
  AgentMessage,
  AgentTurnResponse,
  ToolCall,
  ToolDefinition,
)
from app.application.use_cases.agent_ask_use_case import (
  AgentAskInput,
  AgentAskUseCase,
)
from app.domain.conversation import ChatMessage, Conversation
from app.domain.exceptions import NotFoundError


class _InMemoryConversationRepository(AbstractConversationRepository):
  def __init__(self) -> None:
    self.conversations: dict[str, Conversation] = {}
    self.messages: dict[str, list[ChatMessage]] = {}
    self.committed = False
    self.rolled_back = False

  def create(self, title: str) -> Conversation:
    conv_id = f"conv-{len(self.conversations) + 1}"
    conv = Conversation(
      id=conv_id,
      title=title,
      created_at=datetime.now(timezone.utc),
      updated_at=datetime.now(timezone.utc),
    )
    self.conversations[conv_id] = conv
    self.messages[conv_id] = []
    return conv

  def get_by_id(self, conversation_id: str) -> Conversation | None:
    return self.conversations.get(conversation_id)

  def list_conversations(
    self, limit: int = 20, offset: int = 0
  ) -> list[Conversation]:
    items = list(self.conversations.values())
    return items[offset : offset + limit]

  def get_recent_messages(
    self, conversation_id: str, limit: int = 6
  ) -> list[ChatMessage]:
    return self.messages.get(conversation_id, [])[-limit:]

  def add_message(
    self, conversation_id: str, role: str, content: str
  ) -> ChatMessage:
    msgs = self.messages.setdefault(conversation_id, [])
    msg = ChatMessage(
      id=len(msgs) + 1,
      conversation_id=conversation_id,
      role=role,
      content=content,
      created_at=datetime.now(timezone.utc),
    )
    msgs.append(msg)
    return msg

  def commit(self) -> None:
    self.committed = True

  def rollback(self) -> None:
    self.rolled_back = True


class _FakeToolLLM(AbstractLLMModel):
  def __init__(self, turns: list[AgentTurnResponse]) -> None:
    self._turns = list(turns)
    self.recorded_calls: list[tuple[list[AgentMessage], bool]] = []

  def stream_answer(self, system_instruction: str, prompt: str) -> Iterator[str]:
    yield ""

  def generate_with_tools(
    self,
    system_instruction: str,
    messages: list[AgentMessage],
    tools: list[ToolDefinition],
    allow_tools: bool = True,
  ) -> AgentTurnResponse:
    self.recorded_calls.append((list(messages), allow_tools))
    return self._turns.pop(0)


class AgentAskUseCaseTests(unittest.TestCase):
  def _make_tools(self, call_counter: list[str]) -> list[AgentTool]:
    def _search(args: dict) -> str:
      call_counter.append(str(args.get("query", "")))
      return f"Kết quả cho {args.get('query')}"

    return [
      AgentTool(
        definition=ToolDefinition(
          name="search_documents",
          description="Tìm tài liệu",
          parameters={
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
          },
        ),
        handler=_search,
      )
    ]

  def test_react_loop_runs_tool_and_persists_memory(self) -> None:
    repo = _InMemoryConversationRepository()
    calls: list[str] = []
    llm = _FakeToolLLM([
      AgentTurnResponse(
        content="",
        tool_calls=[
          ToolCall(id="1", name="search_documents", arguments={"query": "Terraform"})
        ],
      ),
      AgentTurnResponse(content="Terraform dùng để tạo hạ tầng.", tool_calls=[]),
      AgentTurnResponse(content="Nó còn quản lý state nữa.", tool_calls=[]),
    ])
    uc = AgentAskUseCase(
      llm_model=llm,
      conversation_repository=repo,
      tools=self._make_tools(calls),
      system_instruction="System",
    )

    first = uc.execute(AgentAskInput(question="Terraform là gì?"))
    self.assertEqual(first.answer, "Terraform dùng để tạo hạ tầng.")
    self.assertEqual(len(first.steps), 1)
    self.assertEqual(calls, ["Terraform"])
    self.assertTrue(repo.committed)

    # Lượt 2 nối tiếp cùng conversation_id phải nhận được 2 message lịch sử từ lượt 1
    second = uc.execute(
      AgentAskInput(
        question="Nó còn làm gì nữa?",
        conversation_id=first.conversation_id,
      )
    )
    self.assertEqual(second.answer, "Nó còn quản lý state nữa.")
    turn3_messages, _ = llm.recorded_calls[2]
    self.assertEqual(
      [(m.role, m.content) for m in turn3_messages],
      [
        ("user", "Terraform là gì?"),
        ("assistant", "Terraform dùng để tạo hạ tầng."),
        ("user", "Nó còn làm gì nữa?"),
      ],
    )

  def test_duplicate_tool_call_is_blocked_and_last_step_disables_tools(self) -> None:
    repo = _InMemoryConversationRepository()
    calls: list[str] = []
    llm = _FakeToolLLM([
      AgentTurnResponse(
        content="",
        tool_calls=[
          ToolCall(id="1", name="search_documents", arguments={"query": "Ansible"})
        ],
      ),
      AgentTurnResponse(
        content="",
        tool_calls=[
          ToolCall(id="2", name="search_documents", arguments={"query": "Ansible"})
        ],
      ),
      AgentTurnResponse(content="Tổng hợp cuối cùng.", tool_calls=[]),
    ])
    uc = AgentAskUseCase(
      llm_model=llm,
      conversation_repository=repo,
      tools=self._make_tools(calls),
      system_instruction="System",
    )

    out = uc.execute(AgentAskInput(question="Ansible làm gì?", max_steps=3))
    self.assertEqual(out.answer, "Tổng hợp cuối cùng.")
    # Hàm handler chỉ bị gọi đúng 1 lần, lần 2 bị guardrail chặn
    self.assertEqual(calls, ["Ansible"])
    self.assertIn("Bạn vừa gọi tool này với đúng tham số y hệt", out.steps[1].output_preview)
    # Bước 3 (max_steps) phải tắt allow_tools
    self.assertTrue(llm.recorded_calls[0][1])
    self.assertTrue(llm.recorded_calls[1][1])
    self.assertFalse(llm.recorded_calls[2][1])

  def test_unknown_conversation_raises_not_found(self) -> None:
    repo = _InMemoryConversationRepository()
    llm = _FakeToolLLM([])
    uc = AgentAskUseCase(
      llm_model=llm,
      conversation_repository=repo,
      tools=self._make_tools([]),
      system_instruction="System",
    )
    with self.assertRaises(NotFoundError):
      uc.execute(AgentAskInput(question="Hi", conversation_id="missing-id"))
