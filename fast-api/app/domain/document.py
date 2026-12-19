from dataclasses import dataclass
from datetime import datetime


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
  version: int
  content: str
  chunks: list[DocumentChunk]
  created_at: datetime | None = None
  updated_at: datetime | None = None

  @property
  def total_chunks(self) -> int:
    return len(self.chunks)


@dataclass(frozen=True)
class DocumentSummary:
  id: int
  filename: str
  content_type: str | None
  size: int
  version: int
  total_chunks: int
  created_at: datetime | None = None
  updated_at: datetime | None = None


@dataclass(frozen=True)
class DocumentChunkSlice:
  document: DocumentSummary
  chunks: list[DocumentChunk]
