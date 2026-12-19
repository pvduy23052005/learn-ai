import unittest
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import tool
from langgraph.graph import MessagesState
from pydantic import Field

from app.application.abstractions.agent_runner import (
  AbstractAgentRunner,
  AgentEventType,
  AgentStreamEvent,
  AgentTokenEvent,
  AgentToolCallEvent,
  AgentToolResultEvent,
)
from app.application.abstractions.conversation_repository import (
  AbstractConversationRepository,
)
from app.application.abstractions.vector_store import VectorSearchResult
from app.application.use_cases.agent_ask_use_case import (
  AgentAskInput,
  AgentAskUseCase,
)
from app.application.use_cases.get_document_chunks_use_case import (
  GetDocumentChunksUseCase,
)
from app.application.use_cases.list_documents_use_case import ListDocumentsUseCase
from app.application.use_cases.search_documents_use_case import (
  SearchDocumentsOutput,
  SearchDocumentsUseCase,
)
from app.domain.conversation import ChatMessage, Conversation
from app.domain.document import ChunkMetadata, Document, DocumentChunk
from app.domain.exceptions import NotFoundError
from app.infra.agent_graph.constants import RouteKey, ToolName
from app.infra.agent_graph.edges import route_after_agent
from app.infra.agent_graph.langgraph_runner import LangGraphAgentRunner
from app.infra.agent_graph.nodes import inspect_tool_result
from app.infra.agent_graph.state import AgentState, SourceRef, merge_sources
from app.infra.agent_graph.tools import build_langgraph_tools
from app.infra.database.in_memory import (
  InMemoryDatabase,
  InMemoryDocumentRepository,
)
from app.infra.dependencies import get_agent_ask_use_case
from app.main import app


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
  def __init__(self, event_batches: list[list[AgentStreamEvent]]) -> None:
    self._batches = list(event_batches)
    self.recorded_calls: list[tuple[list[ChatMessage], str, int]] = []

  def stream(
    self,
    history: list[ChatMessage],
    question: str,
    max_steps: int = 5,
  ) -> Iterator[AgentStreamEvent]:
    self.recorded_calls.append((list(history), question, max_steps))
    yield from self._batches.pop(0)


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
  def test_prepare_stream_persists_and_forwards_short_term_memory(self) -> None:
    repo = _InMemoryConversationRepository()
    runner = _FakeAgentRunner([
      [
        AgentToolCallEvent(
          step=1,
          tool_name="search_documents",
          arguments={"query": "Terraform"},
          tool_call_id="call_1",
        ),
        AgentTokenEvent(text="Terraform dùng để tạo hạ tầng."),
      ],
      [
        AgentTokenEvent(text="Nó còn quản lý state nữa."),
      ],
    ])
    uc = AgentAskUseCase(agent_runner=runner, conversation_repository=repo)

    session1 = uc.prepare_stream(AgentAskInput(question="Terraform là gì?"))
    events1 = list(session1.events)
    self.assertEqual(
      [item.event for item in events1],
      [AgentEventType.TOOL_CALL, AgentEventType.TOKEN],
    )
    self.assertTrue(repo.committed)

    session2 = uc.prepare_stream(
      AgentAskInput(
        question="Nó còn làm gì nữa?",
        conversation_id=session1.conversation_id,
      )
    )
    list(session2.events)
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
      uc.prepare_stream(AgentAskInput(question="Hi", conversation_id="missing-id"))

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

  def test_langgraph_runner_streams_status_tool_result_and_tokens(self) -> None:
    @tool
    def lookup_doc(query: str) -> str:
      """Tra cứu tài liệu."""
      return f"Nội dung về {query}"

    fake_llm = _FakeLangGraphChatModel(
      responses=[
        AIMessage(
          content="",
          tool_calls=[
            {"id": "call_1", "name": "lookup_doc", "args": {"query": "Docker"}}
          ],
        ),
        AIMessage(content="Docker dùng để đóng gói ứng dụng."),
      ]
    )
    runner = LangGraphAgentRunner(
      llm=fake_llm,
      tools=[lookup_doc],
      system_instruction="System prompt",
    )
    events = list(runner.stream(history=[], question="Docker là gì?", max_steps=5))
    self.assertEqual(
      [stream_event.event for stream_event in events],
      [AgentEventType.TOOL_CALL, AgentEventType.TOOL_RESULT, AgentEventType.TOKEN],
    )
    tool_call_event, tool_event, token_event = events
    self.assertIsInstance(tool_call_event, AgentToolCallEvent)
    self.assertEqual(tool_call_event.tool_name, "lookup_doc")
    self.assertEqual(tool_call_event.tool_call_id, "call_1")
    self.assertIsInstance(tool_event, AgentToolResultEvent)
    self.assertEqual(tool_event.output_preview, "Nội dung về Docker")
    self.assertEqual(tool_event.tool_call_id, "call_1")
    self.assertIsInstance(token_event, AgentTokenEvent)
    self.assertEqual(token_event.text, "Docker dùng để đóng gói ứng dụng.")

  def test_extract_update_events_handles_empty_updates_and_non_dict_args(self) -> None:
    step_num, empty_events = LangGraphAgentRunner._extract_update_events({"agent": {}}, 0)
    self.assertEqual(step_num, 0)
    self.assertEqual(empty_events, [])

    bad_msg = AIMessage(content="")
    bad_msg.tool_calls = [{"id": "c1", "name": "search", "args": "not-a-dict"}]  # type: ignore[assignment]
    step_num, events = LangGraphAgentRunner._extract_update_events(
      {"agent": {"messages": [bad_msg]}}, 0
    )
    self.assertEqual(step_num, 1)
    self.assertEqual(len(events), 1)
    self.assertIsInstance(events[0], AgentToolCallEvent)
    self.assertEqual(events[0].arguments, {"raw": "not-a-dict"})

  def test_agent_ask_stream_endpoint_sse_and_persists_memory(self) -> None:
    repo = _InMemoryConversationRepository()
    runner = _FakeAgentRunner([
      [
        AgentToolCallEvent(
          step=1,
          tool_name="search_documents",
          arguments={"query": "Terraform"},
          tool_call_id="call_1",
        ),
        AgentToolResultEvent(
          step=1,
          tool_name="search_documents",
          output_preview="Terraform...",
          tool_call_id="call_1",
        ),
        AgentTokenEvent(text="Terraform dùng để tạo hạ tầng."),
      ],
    ])
    uc = AgentAskUseCase(agent_runner=runner, conversation_repository=repo)
    app.dependency_overrides[get_agent_ask_use_case] = lambda: uc
    try:
      with TestClient(app) as client:
        response = client.post(
          "/agent/ask/stream",
          json={"question": "Terraform là gì?"},
        )
    finally:
      app.dependency_overrides.clear()

    self.assertEqual(response.status_code, 200)
    self.assertIn("event: tool_call", response.text)
    self.assertIn("event: tool_result", response.text)
    self.assertIn("event: token", response.text)
    self.assertIn("event: done", response.text)
    self.assertTrue(repo.committed)
    saved = next(iter(repo.messages.values()))
    self.assertEqual(
      [(m.role, m.content) for m in saved],
      [
        ("user", "Terraform là gì?"),
        ("assistant", "Terraform dùng để tạo hạ tầng."),
      ],
    )

  def test_langgraph_tools_include_list_search_and_get_document_chunks(
    self,
  ) -> None:
    doc_repo = InMemoryDocumentRepository(db=InMemoryDatabase())
    doc_repo.save(
      Document(
        id=None,
        filename="guide.pdf",
        content_type="application/pdf",
        size=100,
        version=1,
        content="chunk 0 chunk 1 chunk 2",
        chunks=[
          DocumentChunk(
            chunk_index=index,
            content=f"Noi dung chunk {index}",
            content_hash=f"hash_{index}",
            token_count=5,
            metadata=ChunkMetadata(
              doc_id=1,
              filename="guide.pdf",
              section=f"Muc {index}",
            ),
          )
          for index in range(3)
        ],
      )
    )
    tools = {
      tool_item.name: tool_item
      for tool_item in build_langgraph_tools(
        list_use_case=ListDocumentsUseCase(document_repository=doc_repo),
        search_use_case=SearchDocumentsUseCase(
          embedding_model=None,  # type: ignore[arg-type]
          vector_store=None,  # type: ignore[arg-type]
        ),
        get_chunks_use_case=GetDocumentChunksUseCase(document_repository=doc_repo),
      )
    }

    self.assertEqual(
      set(tools.keys()),
      {"list_documents", "search_documents", "get_document_chunks"},
    )
    list_output = tools["list_documents"].invoke({})
    self.assertIn("doc_id=1: guide.pdf (version=1, total_chunks=3)", list_output)

    first_slice = tools["get_document_chunks"].invoke(
      {"doc_id": 1, "start_chunk": 0, "limit": 2}
    )
    self.assertIn(
      "doc_id=1 | file=guide.pdf | version=1 | total_chunks=3 | showing=0..1 | next_start_chunk=2",
      first_slice,
    )
    self.assertIn("[chunk=0] section=Muc 0\nNoi dung chunk 0", first_slice)
    self.assertIn("[chunk=1] section=Muc 1\nNoi dung chunk 1", first_slice)
    self.assertNotIn("[chunk=2]", first_slice)

    last_slice = tools["get_document_chunks"].invoke(
      {"doc_id": 1, "start_chunk": 2, "limit": 2}
    )
    self.assertIn(
      "doc_id=1 | file=guide.pdf | version=1 | total_chunks=3 | showing=2..2 | đã đến cuối tài liệu",
      last_slice,
    )
    self.assertIn("[chunk=2] section=Muc 2\nNoi dung chunk 2", last_slice)

    empty_slice = tools["get_document_chunks"].invoke(
      {"doc_id": 1, "start_chunk": 10, "limit": 2}
    )
    self.assertIn("Không có chunk nào trong khoảng [10..11].", empty_slice)

    missing_output = tools["get_document_chunks"].invoke({"doc_id": 999})
    self.assertIn("Lỗi khi lấy chunk tài liệu", missing_output)

  def test_merge_sources_deduplicates_and_keeps_highest_score(self) -> None:
    existing: list[SourceRef] = [
      {
        "doc_id": 1,
        "filename": "guide.pdf",
        "chunk_index": 2,
        "section": "Muc 2",
        "score": 0.65,
      }
    ]
    incoming: list[SourceRef] = [
      {
        "doc_id": 1,
        "filename": "guide.pdf",
        "chunk_index": 2,
        "section": "Muc 2",
        "score": 0.88,
      },
      {
        "doc_id": 1,
        "filename": "guide.pdf",
        "chunk_index": 3,
        "section": "Muc 3",
        "score": 0.42,
      },
    ]

    merged = merge_sources(existing, incoming)
    self.assertEqual(len(merged), 2)
    by_chunk = {item["chunk_index"]: item for item in merged}
    self.assertEqual(by_chunk[2]["score"], 0.88)
    self.assertEqual(by_chunk[3]["score"], 0.42)

  def test_search_tool_returns_artifact_and_inspect_reads_latest_batch(self) -> None:
    doc_repo = InMemoryDocumentRepository(db=InMemoryDatabase())

    class _FakeSearchUseCase:
      def execute(self, search_input):
        return SearchDocumentsOutput(
          query=search_input.query,
          total_results=1,
          results=[
            VectorSearchResult(
              doc_id=1,
              filename="guide.pdf",
              section="Pham vi",
              chunk_index=2,
              content="Khong dung Kubernetes",
              content_hash="hash_2",
              score=0.91254,
            )
          ],
        )

    tools = {
      tool_item.name: tool_item
      for tool_item in build_langgraph_tools(
        list_use_case=ListDocumentsUseCase(document_repository=doc_repo),
        search_use_case=_FakeSearchUseCase(),  # type: ignore[arg-type]
        get_chunks_use_case=GetDocumentChunksUseCase(document_repository=doc_repo),
      )
    }

    search_msg = tools[ToolName.SEARCH_DOCUMENTS].invoke(
      {
        "name": ToolName.SEARCH_DOCUMENTS,
        "args": {"query": "Kubernetes"},
        "id": "call_new",
        "type": "tool_call",
      }
    )
    self.assertIsInstance(search_msg, ToolMessage)
    self.assertEqual(
      search_msg.artifact,
      [
        {
          "doc_id": 1,
          "filename": "guide.pdf",
          "chunk_index": 2,
          "section": "Pham vi",
          "score": 0.9125,
        }
      ],
    )

    old_search_msg = ToolMessage(
      content="old",
      name=ToolName.SEARCH_DOCUMENTS,
      tool_call_id="call_old",
      artifact=[
        {
          "doc_id": 1,
          "filename": "guide.pdf",
          "chunk_index": 0,
          "section": "",
          "score": 0.4,
        }
      ],
    )
    list_msg = ToolMessage(
      content="- doc_id=1: guide.pdf",
      name=ToolName.LIST_DOCUMENTS,
      tool_call_id="call_list",
    )
    state: AgentState = {
      "messages": [
        HumanMessage(content="Đề tài có dùng k8s không?"),
        old_search_msg,
        AIMessage(content="", tool_calls=[]),
        list_msg,
        search_msg,
      ],
      "question": "Đề tài có dùng k8s không?",
      "search_attempts": 1,
      "best_score": 0.4,
      "sources": [],
    }

    update = inspect_tool_result(state)
    self.assertEqual(update["search_attempts"], 2)
    self.assertEqual(update["best_score"], 0.9125)
    self.assertEqual(update["sources"], search_msg.artifact)
