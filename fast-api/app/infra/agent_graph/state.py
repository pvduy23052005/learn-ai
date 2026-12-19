from typing import Annotated, TypedDict

from langgraph.graph import MessagesState


class SourceRef(TypedDict):
  doc_id: int
  filename: str
  chunk_index: int
  section: str
  score: float


def merge_sources(
  existing: list[SourceRef],
  incoming: list[SourceRef],
) -> list[SourceRef]:
  by_key: dict[tuple[int, int], SourceRef] = {
    (src["doc_id"], src["chunk_index"]): src for src in existing
  }
  for src in incoming:
    key = (src["doc_id"], src["chunk_index"])
    prev = by_key.get(key)
    if prev is None or src["score"] > prev["score"]:
      by_key[key] = src
  return list(by_key.values())


class AgentState(MessagesState):
  question: str
  search_attempts: int
  best_score: float
  sources: Annotated[list[SourceRef], merge_sources]
