from dataclasses import dataclass

from app.application.abstractions.document_repository import (
  AbstractDocumentRepository,
)
from app.domain.document import DocumentSummary
from app.domain.exceptions import BadRequestError

_MIN_LIMIT: int = 1
_MAX_LIMIT: int = 100


@dataclass(frozen=True)
class ListDocumentsInput:
  limit: int = 20
  offset: int = 0


@dataclass(frozen=True)
class ListDocumentsOutput:
  total_documents: int
  documents: list[DocumentSummary]


class ListDocumentsUseCase:
  def __init__(self, document_repository: AbstractDocumentRepository):
    self.document_repository = document_repository

  def execute(self, list_input: ListDocumentsInput) -> ListDocumentsOutput:
    if not (_MIN_LIMIT <= list_input.limit <= _MAX_LIMIT):
      raise BadRequestError(
        f"limit phải nằm trong khoảng {_MIN_LIMIT} đến {_MAX_LIMIT}"
      )
    if list_input.offset < 0:
      raise BadRequestError("offset phải lớn hơn hoặc bằng 0")

    total_documents: int = self.document_repository.count_all()
    documents: list[DocumentSummary] = self.document_repository.list_summaries(
      limit=list_input.limit,
      offset=list_input.offset,
    )
    return ListDocumentsOutput(
      total_documents=total_documents,
      documents=documents,
    )
