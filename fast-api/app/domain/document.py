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
  version: int
  content: str
  chunks: list[DocumentChunk]

  @property
  def total_chunks(self) -> int:
    return len(self.chunks)


@dataclass(frozen=True)
class ChunkResult:
  all_chunks: list[DocumentChunk]
  new_chunks: list[DocumentChunk]
  skipped_chunks: list[DocumentChunk]

  @property
  def total_chunks(self) -> int:
    return len(self.all_chunks)
