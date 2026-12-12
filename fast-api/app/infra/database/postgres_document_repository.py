from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application.abstractions.document_repository import (
  AbstractDocumentRepository,
)
from app.domain.document import (
  ChunkMetadata,
  Document,
  DocumentChunk,
  DocumentSummary,
)
from app.infra.database.models.document_chunk_model import DocumentChunkModel
from app.infra.database.models.document_model import DocumentModel


class PostgresDocumentRepository(AbstractDocumentRepository):
  def __init__(self, session: Session):
    self.session = session

  def get_by_id(self, doc_id: int) -> Document | None:
    model = self.session.get(DocumentModel, doc_id)
    if model is None:
      return None
    return self._to_domain(model)

  def get_by_filename(self, filename: str) -> Document | None:
    target = filename.strip().lower()
    statement = select(DocumentModel).where(
      func.lower(DocumentModel.filename) == target
    )
    model = self.session.scalar(statement)
    if model is None:
      return None
    return self._to_domain(model)

  def get_chunk_hashes(self, filename: str) -> set[str]:
    target = filename.strip().lower()
    statement = (
      select(DocumentChunkModel.content_hash)
      .join(DocumentModel, DocumentChunkModel.doc_id == DocumentModel.id)
      .where(func.lower(DocumentModel.filename) == target)
    )
    return set(self.session.scalars(statement).all())

  def list_summaries(
    self,
    limit: int = 20,
    offset: int = 0,
  ) -> list[DocumentSummary]:
    statement = (
      select(
        DocumentModel.id,
        DocumentModel.filename,
        DocumentModel.content_type,
        DocumentModel.size,
        DocumentModel.version,
        DocumentModel.created_at,
        DocumentModel.updated_at,
        func.count(DocumentChunkModel.id).label("total_chunks"),
      )
      .outerjoin(
        DocumentChunkModel, DocumentChunkModel.doc_id == DocumentModel.id
      )
      .group_by(DocumentModel.id)
      .order_by(DocumentModel.id.desc())
      .limit(limit)
      .offset(offset)
    )
    rows = self.session.execute(statement).all()
    return [
      DocumentSummary(
        id=row.id,
        filename=row.filename,
        content_type=row.content_type,
        size=row.size,
        version=row.version,
        total_chunks=int(row.total_chunks),
        created_at=row.created_at,
        updated_at=row.updated_at,
      )
      for row in rows
    ]

  def count_all(self) -> int:
    statement = select(func.count(DocumentModel.id))
    return int(self.session.scalar(statement) or 0)

  def save(self, document: Document) -> Document:
    chunk_models = [
      DocumentChunkModel(
        chunk_index=chunk.chunk_index,
        content=chunk.content,
        content_hash=chunk.content_hash,
        token_count=chunk.token_count,
        section=chunk.metadata.section,
      )
      for chunk in document.chunks
    ]

    model: DocumentModel | None = None
    if document.id is not None:
      model = self.session.get(DocumentModel, document.id)

    if model is not None:
      model.filename = document.filename
      model.content_type = document.content_type
      model.size = document.size
      model.version = document.version
      model.content = document.content
      model.chunks = chunk_models
    else:
      model = DocumentModel(
        filename=document.filename,
        content_type=document.content_type,
        size=document.size,
        version=document.version,
        content=document.content,
        chunks=chunk_models,
      )
      self.session.add(model)

    self.session.flush()
    self.session.refresh(model)
    return self._to_domain(model)

  def delete_by_id(self, doc_id: int) -> bool:
    model = self.session.get(DocumentModel, doc_id)
    if model is None:
      return False
    self.session.delete(model)
    self.session.flush()
    return True

  def commit(self) -> None:
    self.session.commit()

  def rollback(self) -> None:
    self.session.rollback()

  def _to_domain(self, model: DocumentModel) -> Document:
    chunks = [
      DocumentChunk(
        chunk_index=chunk.chunk_index,
        content=chunk.content,
        content_hash=chunk.content_hash,
        token_count=chunk.token_count,
        metadata=ChunkMetadata(
          doc_id=model.id,
          filename=model.filename,
          section=chunk.section,
        ),
      )
      for chunk in model.chunks
    ]
    return Document(
      id=model.id,
      filename=model.filename,
      content_type=model.content_type,
      size=model.size,
      version=model.version,
      content=model.content,
      chunks=chunks,
      created_at=model.created_at,
      updated_at=model.updated_at,
    )
