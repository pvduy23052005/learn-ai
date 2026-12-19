from abc import ABC, abstractmethod

from app.domain.document import Document, DocumentChunkSlice, DocumentSummary


class AbstractDocumentRepository(ABC):
  @abstractmethod
  def get_by_id(self, doc_id: int) -> Document | None:
    pass

  @abstractmethod
  def get_chunk_slice(
    self,
    doc_id: int,
    start_chunk: int = 0,
    limit: int = 5,
  ) -> DocumentChunkSlice | None:
    pass

  @abstractmethod
  def get_by_filename(self, filename: str) -> Document | None:
    pass

  @abstractmethod
  def get_chunk_hashes(self, filename: str) -> set[str]:
    pass

  @abstractmethod
  def list_summaries(
    self,
    limit: int = 20,
    offset: int = 0,
  ) -> list[DocumentSummary]:
    pass

  @abstractmethod
  def count_all(self) -> int:
    pass

  @abstractmethod
  def save(self, document: Document) -> Document:
    pass

  @abstractmethod
  def delete_by_id(self, doc_id: int) -> bool:
    pass

  @abstractmethod
  def commit(self) -> None:
    pass

  @abstractmethod
  def rollback(self) -> None:
    pass
