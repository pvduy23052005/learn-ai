from app.application.abstractions.document_repository import (
  AbstractDocumentRepository,
)
from app.domain.document import Document


class InMemoryDatabase:
  def __init__(self):
    self.documents: dict[int, Document] = {}
    self.next_document_id: int = 1


class InMemoryDocumentRepository(AbstractDocumentRepository):
  def __init__(self, db: InMemoryDatabase):
    self.db = db
    self._staged_documents: dict[int, Document] | None = None
    self._staged_next_id: int | None = None

  def get_by_filename(self, filename: str) -> Document | None:
    target = filename.strip().lower()
    for document in self.db.documents.values():
      if document.filename.lower() == target:
        return document
    return None

  def get_chunk_hashes(self, filename: str) -> set[str]:
    existing = self.get_by_filename(filename)
    if not existing:
      return set()
    return {chunk.content_hash for chunk in existing.chunks}

  def save(self, document: Document) -> Document:
    if self._staged_documents is None:
      self._staged_documents = dict(self.db.documents)
      self._staged_next_id = self.db.next_document_id

    doc_id = (
      document.id if document.id is not None else self.db.next_document_id
    )
    if document.id is None:
      self.db.next_document_id += 1

    for chunk in document.chunks:
      chunk.metadata.doc_id = doc_id

    created = Document(
      id=doc_id,
      filename=document.filename,
      content_type=document.content_type,
      size=document.size,
      version=document.version,
      content=document.content,
      chunks=document.chunks,
    )
    self.db.documents[doc_id] = created
    return created

  def commit(self) -> None:
    self._staged_documents = None
    self._staged_next_id = None

  def rollback(self) -> None:
    if self._staged_documents is not None and self._staged_next_id is not None:
      self.db.documents = self._staged_documents
      self.db.next_document_id = self._staged_next_id
      self._staged_documents = None
      self._staged_next_id = None
