from dataclasses import dataclass

from app.application.abstractions.document_repository import (
  AbstractDocumentRepository,
)
from app.application.abstractions.vector_store import AbstractVectorStore
from app.domain.document import Document
from app.domain.exceptions import BadRequestError, NotFoundError


@dataclass(frozen=True)
class DeleteDocumentOutput:
  id: int
  filename: str
  deleted: bool = True


class DeleteDocumentUseCase:

  def __init__(
    self,
    document_repository: AbstractDocumentRepository,
    vector_store: AbstractVectorStore,
  ):
    self.document_repository = document_repository
    self.vector_store = vector_store

  def execute(self, doc_id: int) -> DeleteDocumentOutput:
    if doc_id < 1:
      raise BadRequestError("doc_id phải lớn hơn hoặc bằng 1")

    existing_document: Document | None = self.document_repository.get_by_id(
      doc_id
    )
    if existing_document is None:
      raise NotFoundError(f"Không tìm thấy tài liệu với id={doc_id}")

    try:
      deleted: bool = self.document_repository.delete_by_id(doc_id)
      if not deleted:
        raise NotFoundError(f"Không tìm thấy tài liệu với id={doc_id}")

      self.vector_store.delete_by_doc_id(doc_id)
      self.document_repository.commit()
    except Exception:
      self.document_repository.rollback()
      raise

    return DeleteDocumentOutput(
      id=doc_id,
      filename=existing_document.filename,
      deleted=True,
    )
