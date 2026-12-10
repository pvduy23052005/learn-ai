from app.application.abstractions.document_repository import (
  AbstractDocumentRepository,
)
from app.application.use_cases.extract_clean_use_case import (
  ExtractedDocumentOutput,
)
from app.domain.document import (
  Document,
  DocumentChunk,
)


class SaveDocumentUseCase:
  def __init__(self, document_repo: AbstractDocumentRepository):
    self.document_repo = document_repo

  def execute(
    self,
    extracted: ExtractedDocumentOutput,
    chunks: list[DocumentChunk],
  ) -> Document:
    existing = self.document_repo.get_by_filename(extracted.filename)
    next_version = existing.version + 1 if existing else 1
    doc_id = existing.id if existing else None

    document = Document(
      id=doc_id,
      filename=extracted.filename,
      content_type=extracted.content_type,
      size=extracted.size,
      version=next_version,
      content=extracted.content,
      chunks=chunks,
    )
    return self.document_repo.save(document)
