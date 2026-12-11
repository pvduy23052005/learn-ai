from abc import ABC, abstractmethod

from app.domain.document import Document


class AbstractDocumentRepository(ABC):
  @abstractmethod
  def get_by_filename(self, filename: str) -> Document | None:
    pass

  @abstractmethod
  def get_chunk_hashes(self, filename: str) -> set[str]:
    pass

  @abstractmethod
  def save(self, document: Document) -> Document:
    pass

  @abstractmethod
  def commit(self) -> None:
    pass

  @abstractmethod
  def rollback(self) -> None:
    pass
