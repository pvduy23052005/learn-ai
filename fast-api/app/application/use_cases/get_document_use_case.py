from app.application.abstractions.document_repository import (
  AbstractDocumentRepository,
)
from app.domain.document import Document
from app.domain.exceptions import BadRequestError, NotFoundError

class GetDocumentUseCase:

  def __init__(self, document_repository: AbstractDocumentRepository):
    self.document_repository = document_repository

  def execute(self, doc_id: int) -> Document:
    if doc_id < 1:
      raise BadRequestError("doc_id phải lớn hơn hoặc bằng 1")

    document: Document | None = self.document_repository.get_by_id(doc_id)
    if document is None:
      raise NotFoundError(f"Không tìm thấy tài liệu với id={doc_id}")
    return document
