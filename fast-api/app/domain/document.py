from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class ChunkMetadata:
  doc_id: int | None
  filename: str
  section: str


@dataclass
class DocumentChunk:
  chunk_index: int
  content: str
  content_hash: str
  token_count: int
  metadata: ChunkMetadata


@dataclass
class Document:
  id: int | None
  filename: str
  content_type: str | None
  size: int
  content: str
  chunks: list[DocumentChunk]

  @property
  def total_chunks(self) -> int:
    return len(self.chunks)


class AbstractDocumentRepository(ABC):
  @abstractmethod
  def get_by_filename(self, filename: str) -> Document | None:
    pass

  @abstractmethod
  def save(self, document: Document) -> Document:
    pass
