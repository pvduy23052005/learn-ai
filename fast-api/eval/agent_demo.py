"""CLI thực hành AI Agent thuần (không dùng framework) trên chính dữ liệu RAG của dự án.

Mục tiêu: Nhìn tận mắt 4 bước của Agent Loop:
1. Backend gửi câu hỏi + danh sách mô tả Tools lên LLM.
2. LLM trả về JSON yêu cầu gọi hàm (tool_calls).
3. Code Python tra bảng TOOLS_MAP để chạy hàm thật (Postgres / Qdrant).
4. Gửi kết quả tool ngược lại cho LLM để đọc tiếp và trả lời.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import httpx
from google import genai
from google.genai import types
from sqlalchemy import select

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(_PROJECT_ROOT) not in sys.path:
  sys.path.insert(0, str(_PROJECT_ROOT))

from app.application.use_cases.search_documents_use_case import (
  SearchDocumentsInput,
)
from app.infra.configs.postgres import create_postgres_engine, create_session_factory
from app.infra.configs.settings import settings
from app.infra.database.models.document_model import DocumentModel
from app.infra.dependencies import get_search_documents_use_case

_SYSTEM_PROMPT = (
  "Bạn là trợ lý AI trả lời dựa trên kho tài liệu nội bộ.\n"
  "- Nếu user chỉ chào hỏi hoặc hỏi xã giao, trả lời trực tiếp, KHÔNG gọi tool.\n"
  "- Nếu cần biết hệ thống có những file nào, gọi `list_documents`.\n"
  "- Nếu cần tìm kiến thức/thông tin trong tài liệu, gọi `search_documents`.\n"
  "- Chỉ trả lời dựa trên kết quả tool trả về, không tự bịa."
)

# =====================================================================
# 1. ĐỊNH NGHĨA CÁC TOOLS (Hàm Python thật chạy dưới Backend)
# =====================================================================
_engine = create_postgres_engine()
_SessionLocal = create_session_factory(_engine)
_search_use_case = None


def _get_search_uc():
  global _search_use_case
  if _search_use_case is None:
    _search_use_case = get_search_documents_use_case()
  return _search_use_case


def list_documents() -> str:
  """Liệt kê tất cả tài liệu hiện có trong hệ thống (gồm doc_id và filename).
  Dùng tool này khi người dùng hỏi hệ thống đang có những file nào,
  hoặc khi cần biết doc_id trước khi tìm kiếm trong một file cụ thể.
  """
  try:
    with _SessionLocal() as db:
      rows = db.execute(
        select(DocumentModel.id, DocumentModel.filename).order_by(DocumentModel.id)
      ).all()
    if not rows:
      return "Hiện chưa có tài liệu nào trong hệ thống."
    return "\n".join(f"- doc_id={doc_id}: {filename}" for doc_id, filename in rows)
  except Exception as e:  # noqa: BLE001
    return f"Lỗi khi lấy danh sách tài liệu: {e}"


def search_documents(
  query: str,
  doc_id: int | None = None,
  limit: int = 5,
) -> str:
  """Tìm kiếm các đoạn văn bản liên quan trong kho tài liệu nội bộ.

  Args:
    query: Câu truy vấn tìm kiếm bằng tiếng Việt hoặc tiếng Anh, đầy đủ từ khóa.
    doc_id: ID tài liệu cụ thể nếu chỉ muốn tìm trong 1 file. Để trống nếu tìm toàn bộ kho.
    limit: Số đoạn kết quả tối đa (mặc định 5, tối đa 10).
  """
  try:
    safe_limit = max(1, min(int(limit), 10))
    safe_doc_id = int(doc_id) if doc_id is not None else None
    output = _get_search_uc().execute(
      SearchDocumentsInput(query=query, doc_id=safe_doc_id, limit=safe_limit)
    )
    if not output.results:
      return "Không tìm thấy đoạn tài liệu nào khớp với truy vấn."
    formatted: list[str] = []
    for idx, item in enumerate(output.results, start=1):
      section = item.section or "N/A"
      formatted.append(
        f"[{idx}] doc_id={item.doc_id} | file={item.filename} | "
        f"section={section} | score={item.score:.4f}\n{item.content}"
      )
    return "\n\n---\n\n".join(formatted)
  except Exception as e:  # noqa: BLE001
    return f"Lỗi khi tìm kiếm tài liệu: {e}"


# Bảng ánh xạ từ tên chuỗi (LLM trả về) -> hàm Python thật
TOOLS_MAP = {
  "list_documents": list_documents,
  "search_documents": search_documents,
}


_MAX_TOOL_OUTPUT_CHARS = 4000
_MAX_HISTORY_MESSAGES = 6  # Giữ 6 tin nhắn gần nhất (3 lượt hỏi-đáp)


def _execute_tool(name: str, args: dict[str, Any]) -> str:
  func = TOOLS_MAP.get(name)
  if func is None:
    return f"Lỗi: Tool '{name}' không tồn tại. Các tool hợp lệ: {list(TOOLS_MAP.keys())}"
  try:
    return str(func(**args))
  except TypeError as e:
    return f"Lỗi tham số khi gọi '{name}': {e}"


def _run_guarded_tool(
  name: str,
  args: dict[str, Any],
  seen_calls: set[str],
) -> str:
  """Chạy tool kèm 2 guardrail: chống gọi trùng lặp và cắt ngắn output."""
  call_key = f"{name}:{json.dumps(args, sort_keys=True, ensure_ascii=False)}"
  if call_key in seen_calls:
    print(f"  [Guardrail] Chặn gọi trùng tool: {name}")
    return (
      "Nhắc nhở: Bạn vừa gọi tool này với đúng tham số y hệt và đã có kết quả trước đó. "
      "Hãy thử từ khóa/tham số khác hoặc tổng hợp câu trả lời từ dữ liệu đã có."
    )
  seen_calls.add(call_key)

  result = _execute_tool(name, args)
  if len(result) > _MAX_TOOL_OUTPUT_CHARS:
    result = (
      result[:_MAX_TOOL_OUTPUT_CHARS]
      + f"\n... [Đã cắt bớt, tổng gốc {len(result)} ký tự]"
    )
  return result


# =====================================================================
# 2. AGENT LOOP CHO GEMINI (Tắt auto để nhìn rõ từng bước vòng lặp)
# =====================================================================
def run_agent_gemini(
  question: str,
  model_name: str,
  max_steps: int = 5,
  debug: bool = False,
  history: list[dict[str, str]] | None = None,
) -> str:
  if not settings.gemini_api_key.strip():
    raise ValueError("Chưa cấu hình GEMINI_API_KEY trong .env")

  client = genai.Client(api_key=settings.gemini_api_key)
  contents: list[types.Content] = []
  for msg in (history or [])[-_MAX_HISTORY_MESSAGES:]:
    role = "model" if msg["role"] == "assistant" else "user"
    contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg["content"])]))
  contents.append(types.Content(role="user", parts=[types.Part.from_text(text=question)]))
  seen_calls: set[str] = set()

  for step in range(1, max_steps + 1):
    is_last_step = step == max_steps
    tool_mode = "NONE" if is_last_step else "AUTO"
    config = types.GenerateContentConfig(
      system_instruction=_SYSTEM_PROMPT,
      temperature=0.2,
      tools=[list_documents, search_documents],
      tool_config=types.ToolConfig(
        function_calling_config=types.FunctionCallingConfig(mode=tool_mode)
      ),
      automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )
    print(
      f"\n[Step {step}/{max_steps}] Gửi {len(contents)} message(s) lên Gemini "
      f"({model_name}, tool_mode={tool_mode})..."
    )
    response = client.models.generate_content(
      model=model_name,
      contents=contents,
      config=config,
    )

    function_calls = response.function_calls or []
    if not function_calls:
      return (response.text or "").strip()

    # Lưu phản hồi của model (chứa yêu cầu gọi tool) vào lịch sử
    if response.candidates and response.candidates[0].content:
      contents.append(response.candidates[0].content)

    # Thực thi từng tool LLM yêu cầu và gom kết quả gửi lại
    tool_response_parts: list[types.Part] = []
    for call in function_calls:
      tool_name = call.name or ""
      tool_args = dict(call.args or {})
      print(f"  -> LLM yêu cầu gọi tool: {tool_name}({json.dumps(tool_args, ensure_ascii=False)})")
      result = _run_guarded_tool(tool_name, tool_args, seen_calls)
      preview = result[:180].replace("\n", " ")
      print(f"  <- Kết quả tool ({len(result)} ký tự): {preview}...")
      tool_response_parts.append(
        types.Part.from_function_response(
          name=tool_name,
          response={"result": result},
        )
      )

    contents.append(types.Content(role="tool", parts=tool_response_parts))
    if debug:
      print(f"  [Debug] Đã nạp {len(tool_response_parts)} tool response vào contents.")

  return f"Đã đạt giới hạn {max_steps} bước mà Agent chưa kết luận xong."


# =====================================================================
# 3. AGENT LOOP CHO OLLAMA (/api/chat)
# =====================================================================
_OLLAMA_TOOLS_SCHEMA = [
  {
    "type": "function",
    "function": {
      "name": "list_documents",
      "description": list_documents.__doc__,
      "parameters": {"type": "object", "properties": {}, "required": []},
    },
  },
  {
    "type": "function",
    "function": {
      "name": "search_documents",
      "description": "Tìm kiếm các đoạn văn bản liên quan trong kho tài liệu nội bộ.",
      "parameters": {
        "type": "object",
        "properties": {
          "query": {"type": "string", "description": "Câu truy vấn tìm kiếm đầy đủ từ khóa."},
          "doc_id": {"type": "integer", "description": "ID tài liệu nếu muốn lọc 1 file."},
          "limit": {"type": "integer", "description": "Số đoạn tối đa (1-10, mặc định 5)."},
        },
        "required": ["query"],
      },
    },
  },
]


def run_agent_ollama(
  question: str,
  model_name: str,
  max_steps: int = 5,
  debug: bool = False,
  history: list[dict[str, str]] | None = None,
) -> str:
  messages: list[dict[str, Any]] = [{"role": "system", "content": _SYSTEM_PROMPT}]
  for msg in (history or [])[-_MAX_HISTORY_MESSAGES:]:
    messages.append({"role": msg["role"], "content": msg["content"]})
  messages.append({"role": "user", "content": question})
  url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
  seen_calls: set[str] = set()

  for step in range(1, max_steps + 1):
    is_last_step = step == max_steps
    print(
      f"\n[Step {step}/{max_steps}] Gửi {len(messages)} message(s) lên Ollama "
      f"({model_name}, tools={'OFF - ép trả lời' if is_last_step else 'ON'})..."
    )
    if debug:
      print(f"[Debug messages trước Step {step}]\n{json.dumps(messages, ensure_ascii=False, indent=2)}")

    payload: dict[str, Any] = {
      "model": model_name,
      "messages": messages,
      "stream": False,
      "options": {"temperature": 0.2},
    }
    if not is_last_step:
      payload["tools"] = _OLLAMA_TOOLS_SCHEMA
    if settings.ollama_think is not None:
      payload["think"] = settings.ollama_think

    with httpx.Client(timeout=settings.ollama_timeout) as client:
      resp = client.post(url, json=payload)
      if resp.status_code == 400 and "think" in payload and "does not support thinking" in resp.text.lower():
        payload.pop("think")
        resp = client.post(url, json=payload)
      resp.raise_for_status()
      assistant_msg = resp.json().get("message", {})

    messages.append(assistant_msg)
    tool_calls = assistant_msg.get("tool_calls") or []
    if not tool_calls:
      return str(assistant_msg.get("content", "")).strip()

    for call in tool_calls:
      fn = call.get("function", {})
      tool_name = fn.get("name", "")
      tool_args = fn.get("arguments") or {}
      if isinstance(tool_args, str):
        tool_args = json.loads(tool_args)
      print(f"  -> LLM yêu cầu gọi tool: {tool_name}({json.dumps(tool_args, ensure_ascii=False)})")
      result = _run_guarded_tool(tool_name, tool_args, seen_calls)
      preview = result[:180].replace("\n", " ")
      print(f"  <- Kết quả tool ({len(result)} ký tự): {preview}...")
      messages.append({"role": "tool", "content": result})

  return f"Đã đạt giới hạn {max_steps} bước mà Agent chưa kết luận xong."


def main() -> None:
  parser = argparse.ArgumentParser(description="CLI thực hành AI Agent thuần")
  parser.add_argument(
    "--provider",
    choices=["gemini", "ollama"],
    default="gemini" if settings.gemini_api_key.strip() else "ollama",
    help="LLM provider để chạy Agent",
  )
  parser.add_argument("--model", default=None, help="Tên model override")
  parser.add_argument("--question", "-q", default=None, help="Chạy 1 câu hỏi rồi thoát")
  parser.add_argument("--max-steps", type=int, default=5, help="Số bước tối đa mỗi lượt")
  parser.add_argument("--debug", action="store_true", help="In toàn bộ messages gửi lên LLM")
  args = parser.parse_args()

  model_name = args.model or (
    settings.gemini_chat_model if args.provider == "gemini" else settings.ollama_chat_model
  )
  runner = run_agent_gemini if args.provider == "gemini" else run_agent_ollama

  if args.question:
    answer = runner(args.question, model_name, args.max_steps, args.debug)
    print(f"\n=== TRẢ LỜI CUỐI ===\n{answer}")
    return

  print(
    f"Agent CLI sẵn sàng (provider={args.provider}, model={model_name}). "
    "Lệnh: 'history' xem trí nhớ, 'reset' xóa lịch sử, 'exit' thoát."
  )
  history: list[dict[str, str]] = []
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
      history.clear()
      print("[Memory] Đã xóa lịch sử trò chuyện (bắt đầu phiên mới).")
      continue
    if question.lower() == "history":
      print(f"[Memory] Đang giữ {len(history)}/{_MAX_HISTORY_MESSAGES} tin nhắn:")
      for item in history:
        preview = item["content"][:120].replace("\n", " ")
        print(f"  - {item['role']}: {preview}")
      continue

    answer = runner(question, model_name, args.max_steps, args.debug, history)
    print(f"\nAgent: {answer}")

    # Chỉ lưu user + câu trả lời cuối (bỏ tool_calls/tool thô giữa chừng)
    history.extend([
      {"role": "user", "content": question},
      {"role": "assistant", "content": answer},
    ])
    history = history[-_MAX_HISTORY_MESSAGES:]


if __name__ == "__main__":
  main()
