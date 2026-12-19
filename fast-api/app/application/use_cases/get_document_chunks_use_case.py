from dataclasses import dataclass

from app.application.abstractions.document_repository import (
  AbstractDocumentRepository,
)
from app.domain.document import DocumentChunkSlice
from app.domain.exceptions import BadRequestError, NotFoundError

_MIN_LIMIT: int = 1
_MAX_LIMIT: int = 50


@dataclass(frozen=True)
class GetDocumentChunksInput:
  doc_id: int
  start_chunk: int = 0
  limit: int = 5


class GetDocumentChunksUseCase:
  def __init__(self, document_repository: AbstractDocumentRepository):
    self.document_repository = document_repository

  def execute(self, chunk_input: GetDocumentChunksInput) -> DocumentChunkSlice:
    if chunk_input.doc_id < 1:
      raise BadRequestError("doc_id phải lớn hơn hoặc bằng 1")
    if chunk_input.start_chunk < 0:
      raise BadRequestError("start_chunk phải lớn hơn hoặc bằng 0")
    if not (_MIN_LIMIT <= chunk_input.limit <= _MAX_LIMIT):
      raise BadRequestError(
        f"limit phải nằm trong khoảng {_MIN_LIMIT} đến {_MAX_LIMIT}"
      )

    chunk_slice = self.document_repository.get_chunk_slice(
      doc_id=chunk_input.doc_id,
      start_chunk=chunk_input.start_chunk,
      limit=chunk_input.limit,
    )
    if chunk_slice is None:
      raise NotFoundError(f"Không tìm thấy tài liệu với id={chunk_input.doc_id}")
    return chunk_slice
