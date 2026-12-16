import unittest
from datetime import datetime, timezone
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import tool
from langgraph.graph import MessagesState
from pydantic import Field

from app.application.abstractions.agent_runner import (
  AbstractAgentRunner,
  AgentRunResult,
  AgentStepLog,
)
from app.application.abstractions.conversation_repository import (
  AbstractConversationRepository,
)
from app.application.use_cases.agent_ask_use_case import (
  AgentAskInput,
  AgentAskUseCase,
)
from app.domain.conversation import ChatMessage, Conversation
from app.domain.exceptions import NotFoundError
from app.infra.agent_graph.constants import RouteKey
from app.infra.agent_graph.edges import route_after_agent
from app.infra.agent_graph.langgraph_runner import LangGraphAgentRunner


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


class _FakeAgentRunner(AbstractAgentRunner):
  def __init__(self, results: list[AgentRunResult]) -> None:
    self._results = list(results)
    self.recorded_calls: list[tuple[list[ChatMessage], str, int]] = []

  def run(
    self,
    history: list[ChatMessage],
    question: str,
    max_steps: int = 5,
  ) -> AgentRunResult:
    self.recorded_calls.append((list(history), question, max_steps))
    return self._results.pop(0)


class _FakeLangGraphChatModel(BaseChatModel):
  responses: list[AIMessage]
  recorded_prompts: list[list[BaseMessage]] = Field(default_factory=list)

  @property
  def _llm_type(self) -> str:
    return "fake-langgraph-chat"

  def bind_tools(self, tools: Any, **kwargs: Any):
    return self

  def _generate(
    self,
    messages: list[BaseMessage],
    stop: list[str] | None = None,
    run_manager: Any = None,
    **kwargs: Any,
  ) -> ChatResult:
    self.recorded_prompts.append(list(messages))
    reply = self.responses.pop(0)
    return ChatResult(generations=[ChatGeneration(message=reply)])


class AgentAskUseCaseTests(unittest.TestCase):
  def test_use_case_persists_and_forwards_short_term_memory(self) -> None:
    repo = _InMemoryConversationRepository()
    runner = _FakeAgentRunner([
      AgentRunResult(
        answer="Terraform dùng để tạo hạ tầng.",
        steps=[
          AgentStepLog(
            step=1,
            tool_name="search_documents",
            arguments={"query": "Terraform"},
            output_preview="Terraform...",
          )
        ],
      ),
      AgentRunResult(answer="Nó còn quản lý state nữa.", steps=[]),
    ])
    uc = AgentAskUseCase(agent_runner=runner, conversation_repository=repo)

    first = uc.execute(AgentAskInput(question="Terraform là gì?"))
    self.assertEqual(first.answer, "Terraform dùng để tạo hạ tầng.")
    self.assertEqual(len(first.steps), 1)
    self.assertTrue(repo.committed)

    second = uc.execute(
      AgentAskInput(
        question="Nó còn làm gì nữa?",
        conversation_id=first.conversation_id,
      )
    )
    self.assertEqual(second.answer, "Nó còn quản lý state nữa.")
    history_turn2, _, _ = runner.recorded_calls[1]
    self.assertEqual(
      [(m.role, m.content) for m in history_turn2],
      [
        ("user", "Terraform là gì?"),
        ("assistant", "Terraform dùng để tạo hạ tầng."),
      ],
    )

  def test_unknown_conversation_raises_not_found(self) -> None:
    repo = _InMemoryConversationRepository()
    uc = AgentAskUseCase(
      agent_runner=_FakeAgentRunner([]),
      conversation_repository=repo,
    )
    with self.assertRaises(NotFoundError):
      uc.execute(AgentAskInput(question="Hi", conversation_id="missing-id"))

  def test_route_after_agent_checks_tool_calls(self) -> None:
    state_with_tool: MessagesState = {
      "messages": [
        AIMessage(
          content="",
          tool_calls=[{"id": "1", "name": "list_documents", "args": {}}],
        )
      ]
    }
    state_done: MessagesState = {"messages": [AIMessage(content="Xong")]}
    self.assertEqual(route_after_agent(state_with_tool), RouteKey.GO_TOOLS)
    self.assertEqual(route_after_agent(state_done), RouteKey.FINISH)

  def test_langgraph_runner_executes_react_loop_and_extracts_steps(self) -> None:
    @tool
    def lookup_doc(query: str) -> str:
      """Tra cứu tài liệu."""
      return f"Nội dung về {query}"

    fake_llm = _FakeLangGraphChatModel(
      responses=[
        AIMessage(
          content="",
          tool_calls=[
            {"id": "call_1", "name": "lookup_doc", "args": {"query": "Ansible"}}
          ],
        ),
        AIMessage(content="Ansible dùng để cấu hình máy chủ."),
      ]
    )
    runner = LangGraphAgentRunner(
      llm=fake_llm,
      tools=[lookup_doc],
      system_instruction="System prompt",
    )
    result = runner.run(
      history=[ChatMessage(role="user", content="Chào")],
      question="Ansible là gì?",
      max_steps=5,
    )
    self.assertEqual(result.answer, "Ansible dùng để cấu hình máy chủ.")
    self.assertEqual(len(result.steps), 1)
    self.assertEqual(result.steps[0].tool_name, "lookup_doc")
    self.assertEqual(result.steps[0].arguments, {"query": "Ansible"})
    self.assertEqual(result.steps[0].output_preview, "Nội dung về Ansible")
