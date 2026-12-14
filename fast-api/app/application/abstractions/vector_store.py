from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.domain.document import DocumentChunk


@dataclass(frozen=True)
class VectorSearchResult:
  doc_id: int
  filename: str
  section: str
  chunk_index: int
  content: str
  content_hash: str
  score: float


class AbstractVectorStore(ABC):
  @abstractmethod
  def ensure_collection(self, vector_size: int) -> None:
    pass

  @abstractmethod
  def upsert_chunks(
    self,
    chunks: list[DocumentChunk],
    vectors: list[list[float]],
  ) -> None:
    pass

  @abstractmethod
  def delete_by_doc_id(self, doc_id: int) -> None:
    pass

  @abstractmethod
  def delete_by_hashes(self, doc_id: int, content_hashes: list[str]) -> None:
    pass

  @abstractmethod
  def search(
    self,
    query_vector: list[float],
    limit: int = 5,
    doc_id: int | None = None,
    query_text: str | None = None,
  ) -> list[VectorSearchResult]:
    pass
