import argparse
import json
import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(_PROJECT_ROOT) not in sys.path:
  sys.path.insert(0, str(_PROJECT_ROOT))

from app.application.use_cases.ask_documents_use_case import (
  DEFAULT_ASK_MIN_SCORE,
  AskDocumentsInput,
  AskDocumentsUseCase,
)
from app.infra.configs.settings import settings
from app.infra.dependencies import get_ask_documents_use_case


def _run_rag(
  use_case: AskDocumentsUseCase,
  question: str,
  limit: int,
  doc_id: int | None,
  min_score: float | None,
) -> tuple[str, list[dict]]:
  session = use_case.prepare_stream(
    AskDocumentsInput(
      question=question,
      limit=limit,
      doc_id=doc_id,
      min_score=min_score,
    )
  )
  answer = "".join(session.tokens).strip()
  sources = [
    {
      "doc_id": src.doc_id,
      "filename": src.filename,
      "section": src.section,
      "chunk_index": src.chunk_index,
      "score": round(src.score, 4),
      "content": src.content,
    }
    for src in session.sources
  ]
  return answer, sources


def main() -> None:
  parser = argparse.ArgumentParser(
    description="Chạy bộ câu hỏi Golden Dataset qua RAG và lưu output"
  )
  parser.add_argument(
    "--dataset",
    default=str(_PROJECT_ROOT / "eval" / "golden_dataset.json"),
    help="Đường dẫn file golden_dataset.json",
  )
  parser.add_argument(
    "--output",
    default=str(_PROJECT_ROOT / "eval" / "rag_outputs.json"),
    help="Đường dẫn file JSON đầu ra",
  )
  parser.add_argument("--doc-id", type=int, default=None, help="Lọc theo doc_id cụ thể")
  parser.add_argument("--limit", type=int, default=5, help="Số chunk top-K lấy về")
  parser.add_argument(
    "--min-score",
    type=float,
    default=DEFAULT_ASK_MIN_SCORE,
    help="Ngưỡng điểm similarity tối thiểu",
  )
  args = parser.parse_args()

  with open(args.dataset, "r", encoding="utf-8") as f:
    dataset: list[dict] = json.load(f)

  use_case = get_ask_documents_use_case()
  print(
    f"Bắt đầu thu thập output RAG cho {len(dataset)} câu | "
    f"RAG LLM: {settings.llm_provider}"
  )

  results: list[dict] = []
  for idx, item in enumerate(dataset, start=1):
    qid = item["id"]
    print(f"[{idx}/{len(dataset)}] {qid} ({item['category']}): {item['question']}")

    answer, sources = _run_rag(
      use_case=use_case,
      question=item["question"],
      limit=args.limit,
      doc_id=args.doc_id,
      min_score=args.min_score,
    )
    print(f"  -> Đã lấy câu trả lời ({len(sources)} chunks)")

    results.append(
      {
        "id": qid,
        "category": item["category"],
        "question": item["question"],
        "must_refuse": item["must_refuse"],
        "expected_points": item["expected_points"],
        "answer": answer,
        "sources": sources,
      }
    )

  with open(args.output, "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
  print(f"\nĐã lưu toàn bộ output RAG tại: {args.output}")


if __name__ == "__main__":
  main()
