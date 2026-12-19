from app.application.abstractions.document_repository import (
  AbstractDocumentRepository,
)
from app.domain.document import Document, DocumentChunkSlice, DocumentSummary


class InMemoryDatabase:
  def __init__(self):
    self.documents: dict[int, Document] = {}
    self.next_document_id: int = 1


class InMemoryDocumentRepository(AbstractDocumentRepository):
  def __init__(self, db: InMemoryDatabase):
    self.db = db
    self._staged_documents: dict[int, Document] | None = None
    self._staged_next_id: int | None = None

  def _stage_snapshot(self) -> None:
    if self._staged_documents is None:
      self._staged_documents = dict(self.db.documents)
      self._staged_next_id = self.db.next_document_id

  def get_by_id(self, doc_id: int) -> Document | None:
    return self.db.documents.get(doc_id)

  def get_chunk_slice(
    self,
    doc_id: int,
    start_chunk: int = 0,
    limit: int = 5,
  ) -> DocumentChunkSlice | None:
    document = self.db.documents.get(doc_id)
    if document is None:
      return None

    safe_start = max(0, start_chunk)
    safe_limit = max(0, limit)
    selected_chunks = sorted(
      (chunk for chunk in document.chunks if chunk.chunk_index >= safe_start),
      key=lambda chunk: chunk.chunk_index,
    )[:safe_limit]
    return DocumentChunkSlice(
      document=self._to_summary(document),
      chunks=selected_chunks,
    )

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

  def list_summaries(
    self,
    limit: int = 20,
    offset: int = 0,
  ) -> list[DocumentSummary]:
    ordered = sorted(
      self.db.documents.values(),
      key=lambda doc: doc.id or 0,
      reverse=True,
    )
    sliced = ordered[offset : offset + limit]
    return [self._to_summary(doc) for doc in sliced]

  @staticmethod
  def _to_summary(doc: Document) -> DocumentSummary:
    return DocumentSummary(
      id=doc.id or 0,
      filename=doc.filename,
      content_type=doc.content_type,
      size=doc.size,
      version=doc.version,
      total_chunks=doc.total_chunks,
      created_at=doc.created_at,
      updated_at=doc.updated_at,
    )

  def count_all(self) -> int:
    return len(self.db.documents)

  def save(self, document: Document) -> Document:
    self._stage_snapshot()

    doc_id = document.id if document.id is not None else self.db.next_document_id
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
      created_at=document.created_at,
      updated_at=document.updated_at,
    )
    self.db.documents[doc_id] = created
    return created

  def delete_by_id(self, doc_id: int) -> bool:
    self._stage_snapshot()
    return self.db.documents.pop(doc_id, None) is not None

  def commit(self) -> None:
    self._staged_documents = None
    self._staged_next_id = None

  def rollback(self) -> None:
    if self._staged_documents is not None and self._staged_next_id is not None:
      self.db.documents = self._staged_documents
      self.db.next_document_id = self._staged_next_id
      self._staged_documents = None
      self._staged_next_id = None
