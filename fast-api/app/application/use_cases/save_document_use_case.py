from app.application.use_cases.extract_clean_use_case import (
  ExtractedDocumentOutput,
)
from app.domain.document import (
  AbstractDocumentRepository,
  Document,
  DocumentChunk,
)
from app.domain.exceptions import BadRequestError


class SaveDocumentUseCase:
  def __init__(self, document_repo: AbstractDocumentRepository):
    self.document_repo = document_repo

  def execute(
    self,
    extracted: ExtractedDocumentOutput,
    chunks: list[DocumentChunk],
  ) -> Document:
    if self.document_repo.get_by_filename(extracted.filename):
      raise BadRequestError(f"File '{extracted.filename}' đã tồn tại")

    document = Document(
      id=None,
      filename=extracted.filename,
      content_type=extracted.content_type,
      size=extracted.size,
      content=extracted.content,
      chunks=chunks,
    )
    return self.document_repo.save(document)
