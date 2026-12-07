from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class Document:
  id: int | None
  filename: str
  content_type: str | None
  size: int
  content: str


class AbstractFileExtractor(ABC):
  @abstractmethod
  def extract(self, filename: str, raw_bytes: bytes) -> str:
    pass


class AbstractDocumentRepository(ABC):
  @abstractmethod
  def get_by_filename(self, filename: str) -> Document | None:
    pass

  @abstractmethod
  def save(self, document: Document) -> Document:
    pass
