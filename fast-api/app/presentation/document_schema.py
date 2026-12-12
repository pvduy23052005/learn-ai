from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.application.use_cases.ask_documents_use_case import (
  DEFAULT_ASK_MIN_SCORE,
)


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


class _RetrievalFilterRequest(BaseModel):
  limit: int = Field(default=5, ge=1, le=50)
  doc_id: int | None = Field(default=None, ge=1)
  min_score: float | None = Field(default=None, ge=0.0, le=1.0)


class SearchDocumentsRequest(_RetrievalFilterRequest):
  query: str = Field(
    ..., min_length=1, max_length=2000, description="Nội dung cần tìm kiếm"
  )


class SearchResultItemResponse(BaseModel):
  model_config = ConfigDict(from_attributes=True)

  doc_id: int
  filename: str
  section: str
  chunk_index: int
  content: str
  content_hash: str
  score: float


class SearchDocumentsResponse(BaseModel):
  query: str
  total_results: int
  results: list[SearchResultItemResponse]


class AskDocumentsRequest(_RetrievalFilterRequest):
  question: str = Field(
    ..., min_length=1, max_length=2000, description="Câu hỏi về tài liệu"
  )
  min_score: float | None = Field(
    default=DEFAULT_ASK_MIN_SCORE, ge=0.0, le=1.0
  )


class AskDocumentsResponse(BaseModel):
  question: str
  answer: str
  sources: list[SearchResultItemResponse]


class DocumentSummaryResponse(BaseModel):
  model_config = ConfigDict(from_attributes=True)

  id: int
  filename: str
  content_type: str | None
  size: int
  version: int
  total_chunks: int
  created_at: datetime | None = None
  updated_at: datetime | None = None


class DocumentListResponse(BaseModel):
  model_config = ConfigDict(from_attributes=True)

  total_documents: int
  documents: list[DocumentSummaryResponse]


class DocumentDetailResponse(BaseModel):
  model_config = ConfigDict(from_attributes=True)

  id: int
  filename: str
  content_type: str | None
  size: int
  version: int
  total_chunks: int
  created_at: datetime | None = None
  updated_at: datetime | None = None
  chunks: list[DocumentChunkResponse]


class DeleteDocumentResponse(BaseModel):
  model_config = ConfigDict(from_attributes=True)

  id: int
  filename: str
  deleted: bool
