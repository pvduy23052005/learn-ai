from pydantic import BaseModel, ConfigDict


class ChunkMetadataResponse(BaseModel):
  model_config = ConfigDict(from_attributes=True)

  doc_id: int
  filename: str
  section: str


class DocumentChunkResponse(BaseModel):
  model_config = ConfigDict(from_attributes=True)

  chunk_index: int
  content: str
  content_hash: str
  token_count: int
  metadata: ChunkMetadataResponse


class DocumentResponse(BaseModel):
  model_config = ConfigDict(from_attributes=True)

  id: int
  filename: str
  content_type: str | None
  size: int
  version: int
  total_chunks: int
  new_chunks_count: int
  skipped_chunks_count: int
  embedded_chunks_count: int
  saved_vectors_count: int
  vector_size: int
  chunks: list[DocumentChunkResponse]
