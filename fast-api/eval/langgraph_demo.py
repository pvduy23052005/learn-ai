"""CLI thực hành LangGraph (State + Node + Edge + Checkpointer) trên dữ liệu RAG của dự án.

Mục tiêu: So sánh trực tiếp với bản code tay (eval/agent_demo.py):
- State: MessagesState (tự động nối messages qua các bước).
- Nodes: "agent" (gọi ChatOllama) và "tools" (ToolNode tự chạy hàm Python).
- Edges: START -> agent -> tools_condition -> tools -> agent -> END.
- Checkpointer: MemorySaver tự nhớ lịch sử theo thread_id.
"""

from enum import StrEnum
from langgraph.constants import END
import argparse
import sys
from pathlib import Path
from uuid import uuid4

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(_PROJECT_ROOT) not in sys.path:
  sys.path.insert(0, str(_PROJECT_ROOT))

from app.application.use_cases.list_documents_use_case import (
  ListDocumentsInput,
  ListDocumentsUseCase,
)
from app.application.use_cases.search_documents_use_case import (
  SearchDocumentsInput,
)
from app.infra.configs.postgres import create_postgres_engine, create_session_factory
from app.infra.configs.settings import settings
from app.infra.database.postgres_document_repository import PostgresDocumentRepository
from app.infra.dependencies import get_search_documents_use_case
from app.infra.prompts.agent_prompt import AGENT_SYSTEM_INSTRUCTION

_engine = create_postgres_engine()
_SessionLocal = create_session_factory(_engine)
_search_uc = None


class NodeName(StrEnum):
  AGENT = "agent"
  TOOLS = "tools"

class RouteKey(StrEnum):
  GO_TOOLS = "go_tools"
  FINISH = "finish"

def _get_search_uc():
  global _search_uc
  if _search_uc is None:
    _search_uc = get_search_documents_use_case()
  return _search_uc


# =====================================================================
# 1. ĐỊNH NGHĨA TOOLS BẰNG @tool (gọi lại Use Case có sẵn)
# =====================================================================
@tool
def list_documents() -> str:
  """Liệt kê tất cả tài liệu hiện có trong hệ thống (gồm doc_id và filename).
  Dùng khi người dùng hỏi hệ thống có những file nào, hoặc khi cần biết doc_id
  trước khi tìm kiếm trong một tài liệu cụ thể.
  """
  try:
    with _SessionLocal() as session:
      uc = ListDocumentsUseCase(PostgresDocumentRepository(session=session))
      output = uc.execute(ListDocumentsInput(limit=50, offset=0))
    if not output.documents:
      return "Hiện chưa có tài liệu nào trong hệ thống."
    return "\n".join(
      f"- doc_id={doc.id}: {doc.filename} (version={doc.version})"
      for doc in output.documents
    )
  except Exception as e:  # noqa: BLE001
    return f"Lỗi khi lấy danh sách tài liệu: {e}"


@tool
def search_documents(
  query: str,
  doc_id: int | None = None,
  limit: int = 5,
) -> str:
  """Tìm kiếm các đoạn văn bản liên quan trong kho tài liệu nội bộ (PDF, DOCX).
  Dùng khi người dùng hỏi thông tin, kiến thức, quy trình trong tài liệu.

  Args:
    query: Câu truy vấn tìm kiếm đầy đủ từ khóa.
    doc_id: ID của tài liệu nếu chỉ muốn tìm trong 1 file.
    limit: Số đoạn kết quả tối đa (1-10, mặc định 5).
  """
  try:
    safe_limit = max(1, min(limit, 10))
    output = _get_search_uc().execute(
      SearchDocumentsInput(query=query.strip(), doc_id=doc_id, limit=safe_limit)
    )
    if not output.results:
      return "Không tìm thấy đoạn tài liệu nào khớp với truy vấn."
    return "\n\n---\n\n".join(
      f"[{idx}] doc_id={item.doc_id} | file={item.filename} | "
      f"section={item.section or 'N/A'} | score={item.score:.4f}\n{item.content}"
      for idx, item in enumerate(output.results, start=1)
    )
  except Exception as e:  # noqa: BLE001
    return f"Lỗi khi tìm kiếm tài liệu: {e}"


def router_after_agent(state: MessagesState) -> str:
  last_message = state["messages"][-1]
  tool_calls = getattr(last_message,"tool_calls", None) or []

  if tool_calls:
    print(f"  [Router] Có {len(tool_calls)} tool_calls -> rẽ sang Node 'tools'")
    return RouteKey.GO_TOOLS

  return RouteKey.FINISH 

def build_langgraph_agent(model_name: str):
  tools = [list_documents, search_documents]
  llm = ChatOllama(
    base_url=settings.ollama_base_url,
    model=model_name,
    temperature=0.2,
    reasoning=bool(settings.ollama_think),
  ).bind_tools(tools)

  def call_agent(state: MessagesState) -> dict:
    messages = [SystemMessage(content=AGENT_SYSTEM_INSTRUCTION), *state["messages"]]
    response = llm.invoke(messages)
    return {"messages": [response]}

  graph = StateGraph(MessagesState)
  graph.add_node(NodeName.AGENT, call_agent)
  graph.add_node(NodeName.TOOLS, ToolNode(tools))

  graph.add_edge(START, NodeName.AGENT)
  graph.add_conditional_edges(
    NodeName.AGENT, 
    router_after_agent,
    { 
      RouteKey.GO_TOOLS:  NodeName.TOOLS , 
      RouteKey.FINISH : END,
    }
  )

  
  graph.add_edge(NodeName.TOOLS, NodeName.AGENT)

  return graph.compile(checkpointer=MemorySaver())


def run_turn(app, question: str, thread_id: str) -> str:
  config = {
    "configurable": {"thread_id": thread_id},
    "recursion_limit": 12, 
  }
  final_answer = ""
  for event in app.stream(
    {"messages": [HumanMessage(content=question)]},
    config=config,
    stream_mode="updates",
  ):
    for node_name, update in event.items():
      last_msg = update["messages"][-1]
      if node_name == "agent":
        tool_calls = getattr(last_msg, "tool_calls", None) or []
        if tool_calls:
          for tc in tool_calls:
            print(f"  [Node: agent] -> gọi tool: {tc['name']}({tc['args']})")
        else:
          final_answer = str(last_msg.content).strip()
          print("  [Node: agent] -> trả lời cuối")
      elif node_name == "tools":
        for tool_msg in update["messages"]:
          preview = str(tool_msg.content)[:160].replace("\n", " ")
          print(f"  [Node: tools] <- {tool_msg.name}: {preview}...")
  return final_answer


def main() -> None:
  parser = argparse.ArgumentParser(description="CLI thực hành LangGraph Agent")
  parser.add_argument(
    "--model",
    default=settings.ollama_chat_model,
    help="Tên model Ollama (mặc định theo OLLAMA_CHAT_MODEL)",
  )
  parser.add_argument("--question", "-q", default=None, help="Chạy 1 câu rồi thoát")
  args = parser.parse_args()

  app = build_langgraph_agent(args.model)
  thread_id = str(uuid4())

  if args.question:
    answer = run_turn(app, args.question, thread_id)
    print(f"\n=== TRẢ LỜI CUỐI ===\n{answer}")
    return

  print(
    f"LangGraph CLI sẵn sàng (model={args.model}, thread_id={thread_id[:8]}). "
    "Gõ 'reset' để đổi thread mới, 'exit' để thoát."
  )
  while True:
    try:
      question = input("\nBạn: ").strip()
    except (EOFError, KeyboardInterrupt):
      print("\nThoát.")
      break
    if not question:
      continue
    if question.lower() in {"exit", "quit", "q"}:
      break
    if question.lower() == "reset":
      thread_id = str(uuid4())
      print(f"[MemorySaver] Đã tạo thread mới: {thread_id[:8]}")
      continue

    answer = run_turn(app, question, thread_id)
    print(f"\nAgent: {answer}")


if __name__ == "__main__":
  main()
