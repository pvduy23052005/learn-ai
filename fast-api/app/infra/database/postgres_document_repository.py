from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application.abstractions.document_repository import (
  AbstractDocumentRepository,
)
from app.domain.document import (
  ChunkMetadata,
  Document,
  DocumentChunk,
  DocumentChunkSlice,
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

  def get_chunk_slice(
    self,
    doc_id: int,
    start_chunk: int = 0,
    limit: int = 5,
  ) -> DocumentChunkSlice | None:
    summary_stmt = self._build_summary_select().where(DocumentModel.id == doc_id)
    summary_row = self.session.execute(summary_stmt).one_or_none()
    if summary_row is None:
      return None

    summary = self._row_to_summary(summary_row)
    safe_start = max(0, start_chunk)
    safe_limit = max(0, limit)

    chunks: list[DocumentChunk] = []
    if safe_limit > 0 and summary.total_chunks > 0:
      chunk_stmt = (
        select(DocumentChunkModel)
        .where(
          DocumentChunkModel.doc_id == doc_id,
          DocumentChunkModel.chunk_index >= safe_start,
        )
        .order_by(DocumentChunkModel.chunk_index.asc())
        .limit(safe_limit)
      )
      chunk_rows = self.session.scalars(chunk_stmt).all()
      chunks = [
        self._to_chunk(chunk_row, summary.id, summary.filename)
        for chunk_row in chunk_rows
      ]

    return DocumentChunkSlice(document=summary, chunks=chunks)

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
      self._build_summary_select()
      .order_by(DocumentModel.id.desc())
      .limit(limit)
      .offset(offset)
    )
    rows = self.session.execute(statement).all()
    return [self._row_to_summary(row) for row in rows]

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

  def _build_summary_select(self):
    return (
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
      .outerjoin(DocumentChunkModel, DocumentChunkModel.doc_id == DocumentModel.id)
      .group_by(DocumentModel.id)
    )

  def _row_to_summary(self, row) -> DocumentSummary:
    return DocumentSummary(
      id=row.id,
      filename=row.filename,
      content_type=row.content_type,
      size=row.size,
      version=row.version,
      total_chunks=int(row.total_chunks),
      created_at=row.created_at,
      updated_at=row.updated_at,
    )

  def _to_chunk(
    self,
    chunk: DocumentChunkModel,
    doc_id: int,
    filename: str,
  ) -> DocumentChunk:
    return DocumentChunk(
      chunk_index=chunk.chunk_index,
      content=chunk.content,
      content_hash=chunk.content_hash,
      token_count=chunk.token_count,
      metadata=ChunkMetadata(
        doc_id=doc_id,
        filename=filename,
        section=chunk.section,
      ),
    )

  def _to_domain(self, model: DocumentModel) -> Document:
    chunks = [
      self._to_chunk(chunk, model.id, model.filename) for chunk in model.chunks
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
