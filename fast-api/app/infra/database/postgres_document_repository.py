from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application.abstractions.document_repository import (
  AbstractDocumentRepository,
)
from app.domain.document import (
  ChunkMetadata,
  Document,
  DocumentChunk,
)
from app.infra.database.models.document_chunk_model import DocumentChunkModel
from app.infra.database.models.document_model import DocumentModel


class PostgresDocumentRepository(AbstractDocumentRepository):
  def __init__(self, session: Session):
    self.session = session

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
    )
