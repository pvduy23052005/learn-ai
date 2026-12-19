import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(_PROJECT_ROOT) not in sys.path:
  sys.path.insert(0, str(_PROJECT_ROOT))

from app.application.abstractions.agent_runner import (
  AgentTokenEvent,
  AgentToolCallEvent,
  AgentToolResultEvent,
)
from app.application.use_cases.get_document_chunks_use_case import (
  GetDocumentChunksUseCase,
)
from app.application.use_cases.list_documents_use_case import ListDocumentsUseCase
from app.infra.agent_graph.langgraph_runner import LangGraphAgentRunner
from app.infra.agent_graph.tools import build_langgraph_tools
from app.infra.configs.postgres import create_postgres_engine, create_session_factory
from app.infra.configs.settings import settings
from app.infra.database.postgres_document_repository import PostgresDocumentRepository
from app.infra.dependencies import (
  _get_langgraph_chat_model,
  get_search_documents_use_case,
)
from app.infra.prompts.agent_prompt import AGENT_SYSTEM_INSTRUCTION


def _make_call_signature(tool_name: str, arguments: dict[str, Any]) -> str:
  serialized_args = json.dumps(arguments, sort_keys=True, ensure_ascii=False)
  return f"{tool_name}:{serialized_args}"


def _run_agent_question(
  runner: LangGraphAgentRunner,
  question: str,
  max_steps: int,
) -> dict[str, Any]:
  tokens: list[str] = []
  tool_calls: list[dict[str, Any]] = []
  call_index_by_id: dict[str, int] = {}
  seen_signatures: set[str] = set()
  repeated_tool_calls = 0
  error_message: str | None = None

  start_time = time.perf_counter()
  try:
    for event in runner.stream(
      history=[],
      question=question,
      max_steps=max_steps,
    ):
      if isinstance(event, AgentToolCallEvent):
        signature = _make_call_signature(event.tool_name, event.arguments)
        if signature in seen_signatures:
          repeated_tool_calls += 1
        else:
          seen_signatures.add(signature)

        record = {
          "step": event.step,
          "tool_name": event.tool_name,
          "arguments": event.arguments,
          "tool_call_id": event.tool_call_id,
          "output_preview": "",
        }
        if event.tool_call_id:
          call_index_by_id[event.tool_call_id] = len(tool_calls)
        tool_calls.append(record)
      elif isinstance(event, AgentToolResultEvent):
        target_idx = call_index_by_id.get(event.tool_call_id)
        if target_idx is None:
          for idx in range(len(tool_calls) - 1, -1, -1):
            item = tool_calls[idx]
            if (
              not item["output_preview"]
              and item["step"] == event.step
              and item["tool_name"] == event.tool_name
            ):
              target_idx = idx
              break
        if target_idx is not None:
          tool_calls[target_idx]["output_preview"] = event.output_preview
      elif isinstance(event, AgentTokenEvent):
        tokens.append(event.text)
  except Exception as exc:  # noqa: BLE001
    error_message = f"{type(exc).__name__}: {exc}"

  latency_ms = round((time.perf_counter() - start_time) * 1000, 1)
  answer = "".join(tokens).strip()
  steps_count = max((item["step"] for item in tool_calls), default=0)
  hit_max_steps = f"Đã đạt giới hạn {max_steps} bước xử lý." in answer

  return {
    "answer": answer,
    "tool_calls": tool_calls,
    "steps_count": steps_count,
    "tool_call_count": len(tool_calls),
    "repeated_tool_calls": repeated_tool_calls,
    "hit_max_steps": hit_max_steps,
    "latency_ms": latency_ms,
    "error": error_message,
  }


def _build_summary(results: list[dict[str, Any]]) -> dict[str, Any]:
  total = len(results)
  if total == 0:
    return {
      "total_questions": 0,
      "errors": 0,
      "avg_latency_ms": 0.0,
      "avg_steps": 0.0,
      "avg_tool_calls": 0.0,
      "questions_without_tools": 0,
      "questions_with_repeated_calls": 0,
      "hit_max_steps_count": 0,
      "tool_usage": {},
      "by_category": {},
    }

  tool_usage: Counter[str] = Counter()
  by_category_raw: dict[str, list[dict[str, Any]]] = defaultdict(list)

  for item in results:
    by_category_raw[item["category"]].append(item)
    for tc in item["tool_calls"]:
      tool_usage[tc["tool_name"]] += 1

  by_category: dict[str, dict[str, Any]] = {}
  for category, items in sorted(by_category_raw.items()):
    count = len(items)
    by_category[category] = {
      "count": count,
      "avg_latency_ms": round(sum(i["latency_ms"] for i in items) / count, 1),
      "avg_steps": round(sum(i["steps_count"] for i in items) / count, 2),
      "avg_tool_calls": round(sum(i["tool_call_count"] for i in items) / count, 2),
      "errors": sum(1 for i in items if i["error"]),
      "hit_max_steps_count": sum(1 for i in items if i["hit_max_steps"]),
    }

  return {
    "total_questions": total,
    "errors": sum(1 for r in results if r["error"]),
    "avg_latency_ms": round(sum(r["latency_ms"] for r in results) / total, 1),
    "avg_steps": round(sum(r["steps_count"] for r in results) / total, 2),
    "avg_tool_calls": round(sum(r["tool_call_count"] for r in results) / total, 2),
    "questions_without_tools": sum(1 for r in results if r["tool_call_count"] == 0),
    "questions_with_repeated_calls": sum(
      1 for r in results if r["repeated_tool_calls"] > 0
    ),
    "hit_max_steps_count": sum(1 for r in results if r["hit_max_steps"]),
    "tool_usage": dict(tool_usage.most_common()),
    "by_category": by_category,
  }


def _print_summary(summary: dict[str, Any]) -> None:
  print("\n=== TỔNG KẾT EVAL AGENT ===")
  print(f"Tổng số câu hỏi           : {summary['total_questions']}")
  print(f"Lỗi thực thi              : {summary['errors']}")
  print(f"Độ trễ trung bình         : {summary['avg_latency_ms']} ms")
  print(f"Số bước ReAct trung bình  : {summary['avg_steps']}")
  print(f"Số tool call trung bình   : {summary['avg_tool_calls']}")
  print(f"Câu không gọi tool        : {summary['questions_without_tools']}")
  print(f"Câu bị lặp tool call      : {summary['questions_with_repeated_calls']}")
  print(f"Câu chạm max_steps        : {summary['hit_max_steps_count']}")
  print(f"Tần suất gọi từng tool    : {summary['tool_usage']}")

  if summary["by_category"]:
    print("\nTheo category:")
    for category, stats in summary["by_category"].items():
      print(
        f"  - {category:<14} | n={stats['count']:<2} | "
        f"avg_steps={stats['avg_steps']:<4} | "
        f"avg_calls={stats['avg_tool_calls']:<4} | "
        f"avg_ms={stats['avg_latency_ms']:<8} | "
        f"errors={stats['errors']}"
      )


def _filter_dataset(
  dataset: list[dict[str, Any]],
  ids_arg: str | None,
  limit: int | None,
) -> list[dict[str, Any]]:
  items = dataset
  if ids_arg:
    wanted = {qid.strip() for qid in ids_arg.split(",") if qid.strip()}
    items = [item for item in items if item.get("id") in wanted]
  if limit is not None and limit > 0:
    items = items[:limit]
  return items


def main() -> None:
  parser = argparse.ArgumentParser(
    description="Chạy bộ câu hỏi Golden Dataset qua LangGraph Agent và lưu trace + thống kê"
  )
  parser.add_argument(
    "--dataset",
    default=str(_PROJECT_ROOT / "eval" / "golden_dataset.json"),
    help="Đường dẫn file golden_dataset.json",
  )
  parser.add_argument(
    "--output",
    default=str(_PROJECT_ROOT / "eval" / "agent_outputs.json"),
    help="Đường dẫn file JSON đầu ra",
  )
  parser.add_argument(
    "--max-steps",
    type=int,
    default=5,
    help="Số bước ReAct tối đa mỗi câu hỏi (mặc định 5)",
  )
  parser.add_argument(
    "--limit",
    type=int,
    default=None,
    help="Chỉ chạy N câu đầu tiên (dùng để test nhanh)",
  )
  parser.add_argument(
    "--ids",
    type=str,
    default=None,
    help="Danh sách id câu hỏi cần chạy, phân tách bởi dấu phẩy (vd: q01,q11,q19)",
  )
  args = parser.parse_args()

  with open(args.dataset, "r", encoding="utf-8") as f:
    raw_dataset: list[dict[str, Any]] = json.load(f)

  dataset = _filter_dataset(raw_dataset, args.ids, args.limit)
  if not dataset:
    print("Không có câu hỏi nào khớp với bộ lọc.")
    return

  model_name = (
    settings.ollama_chat_model
    if settings.llm_provider == "ollama"
    else settings.gemini_chat_model
  )
  print(
    f"Bắt đầu eval Agent cho {len(dataset)} câu | "
    f"provider={settings.llm_provider} | model={model_name} | "
    f"max_steps={args.max_steps}"
  )

  engine = create_postgres_engine()
  session_factory = create_session_factory(engine)
  results: list[dict[str, Any]] = []

  try:
    with session_factory() as session:
      document_repository = PostgresDocumentRepository(session=session)
      tools = build_langgraph_tools(
        list_use_case=ListDocumentsUseCase(document_repository=document_repository),
        search_use_case=get_search_documents_use_case(),
        get_chunks_use_case=GetDocumentChunksUseCase(
          document_repository=document_repository
        ),
      )
      runner = LangGraphAgentRunner(
        llm=_get_langgraph_chat_model(),
        tools=tools,
        system_instruction=AGENT_SYSTEM_INSTRUCTION,
      )

      for idx, item in enumerate(dataset, start=1):
        qid = item["id"]
        print(f"[{idx}/{len(dataset)}] {qid} ({item['category']}): {item['question']}")

        run_result = _run_agent_question(
          runner=runner,
          question=item["question"],
          max_steps=args.max_steps,
        )
        tool_names = [tc["tool_name"] for tc in run_result["tool_calls"]]
        status = f"ERROR: {run_result['error']}" if run_result["error"] else "OK"
        print(
          f"  -> {status} | steps={run_result['steps_count']} | "
          f"tools={tool_names} | {run_result['latency_ms']} ms"
        )

        results.append(
          {
            "id": qid,
            "category": item["category"],
            "question": item["question"],
            "must_refuse": item["must_refuse"],
            "expected_points": item["expected_points"],
            **run_result,
          }
        )
  finally:
    engine.dispose()

  summary = _build_summary(results)
  _print_summary(summary)

  output_payload = {
    "metadata": {
      "dataset": args.dataset,
      "llm_provider": settings.llm_provider,
      "chat_model": model_name,
      "max_steps": args.max_steps,
      "reranker_enabled": settings.reranker_enabled,
    },
    "summary": summary,
    "results": results,
  }
  with open(args.output, "w", encoding="utf-8") as f:
    json.dump(output_payload, f, ensure_ascii=False, indent=2)
  print(f"\nĐã lưu kết quả eval Agent tại: {args.output}")


if __name__ == "__main__":
  main()
