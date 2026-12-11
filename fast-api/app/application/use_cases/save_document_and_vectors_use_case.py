import logging
from dataclasses import dataclass

from app.application.abstractions.document_repository import (
  AbstractDocumentRepository,
)
from app.application.abstractions.embedding_model import AbstractEmbeddingModel
from app.application.abstractions.vector_store import AbstractVectorStore
from app.application.use_cases.extract_clean_use_case import (
  ExtractedDocumentOutput,
)
from app.domain.document import Document, DocumentChunk

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SaveDocumentAndVectorsOutput:
  document: Document
  total_chunks: int
  new_chunks_count: int
  skipped_chunks_count: int
  embedded_chunks_count: int
  saved_vectors_count: int
  vector_size: int


@dataclass(frozen=True)
class _ChunkDiff:
  new_chunks: list[DocumentChunk]
  skipped_chunks: list[DocumentChunk]
  removed_hashes: list[str]


class SaveDocumentAndVectorsUseCase:
  def __init__(
    self,
    document_repository: AbstractDocumentRepository,
    embedding_model: AbstractEmbeddingModel,
    vector_store: AbstractVectorStore,
  ):
    self.document_repository = document_repository
    self.embedding_model = embedding_model
    self.vector_store = vector_store

  def execute(
    self,
    extracted: ExtractedDocumentOutput,
    chunks: list[DocumentChunk],
  ) -> SaveDocumentAndVectorsOutput:
    existing_document: Document | None = (
      self.document_repository.get_by_filename(extracted.filename)
    )
    diff: _ChunkDiff = self._diff_chunks(existing_document, chunks)
    vector_size: int = self.embedding_model.vector_size

    if self._is_unchanged(existing_document, extracted, chunks, diff):
      assert existing_document is not None
      return SaveDocumentAndVectorsOutput(
        document=existing_document,
        total_chunks=len(chunks),
        new_chunks_count=0,
        skipped_chunks_count=len(diff.skipped_chunks),
        embedded_chunks_count=0,
        saved_vectors_count=0,
        vector_size=vector_size,
      )

    vectors: list[list[float]] = self._embed_new_chunks(diff.new_chunks)
    staged_document: Document = self._build_document(
      existing_document, extracted, chunks
    )

    document: Document
    saved_vectors_count: int
    document, saved_vectors_count = self._save_and_sync_vectors(
      staged_document=staged_document,
      is_new_document=existing_document is None,
      diff=diff,
      vectors=vectors,
      vector_size=vector_size,
    )

    return SaveDocumentAndVectorsOutput(
      document=document,
      total_chunks=len(chunks),
      new_chunks_count=len(diff.new_chunks),
      skipped_chunks_count=len(diff.skipped_chunks),
      embedded_chunks_count=len(vectors),
      saved_vectors_count=saved_vectors_count,
      vector_size=vector_size,
    )

  def _diff_chunks(
    self, 
    existing_document: Document | None,
    chunks: list[DocumentChunk],
  ) -> _ChunkDiff:
    if existing_document is None:
      return _ChunkDiff(
        new_chunks=list(chunks),
        skipped_chunks=[],
        removed_hashes=[],
      )

    existing_hashes: set[str] = {
      chunk.content_hash for chunk in existing_document.chunks
    }
    incoming_hashes: set[str] = {chunk.content_hash for chunk in chunks}

    return _ChunkDiff(
      new_chunks=[
        chunk for chunk in chunks if chunk.content_hash not in existing_hashes
      ],
      skipped_chunks=[
        chunk for chunk in chunks if chunk.content_hash in existing_hashes
      ],
      removed_hashes=list(existing_hashes - incoming_hashes),
    )

  def _is_unchanged(
    self,
    existing_document: Document | None,
    extracted: ExtractedDocumentOutput,
    chunks: list[DocumentChunk],
    diff: _ChunkDiff,
  ) -> bool:
    if existing_document is None or diff.new_chunks or diff.removed_hashes:
      return False

    existing_sequence: list[tuple[int, str]] = [
      (chunk.chunk_index, chunk.content_hash)
      for chunk in existing_document.chunks
    ]
    incoming_sequence: list[tuple[int, str]] = [
      (chunk.chunk_index, chunk.content_hash) for chunk in chunks
    ]
    return (
      existing_sequence == incoming_sequence
      and existing_document.content == extracted.content
    )

  def _embed_new_chunks(
    self, new_chunks: list[DocumentChunk]
  ) -> list[list[float]]:
    if not new_chunks:
      return []

    texts: list[str] = [chunk.content for chunk in new_chunks]
    vectors: list[list[float]] = self.embedding_model.embed_documents(texts)
    if len(vectors) != len(new_chunks):
      raise ValueError("Số lượng chunks và vectors không khớp")
    return vectors

  def _build_document(
    self,
    existing_document: Document | None,
    extracted: ExtractedDocumentOutput,
    chunks: list[DocumentChunk],
  ) -> Document:
    doc_id: int | None
    next_version: int
    if existing_document is not None:
      doc_id = existing_document.id
      next_version = existing_document.version + 1
    else:
      doc_id = None
      next_version = 1

    return Document(
      id=doc_id,
      filename=extracted.filename,
      content_type=extracted.content_type,
      size=extracted.size,
      version=next_version,
      content=extracted.content,
      chunks=chunks,
    )

  def _save_and_sync_vectors(
    self,
    staged_document: Document,
    is_new_document: bool,
    diff: _ChunkDiff,
    vectors: list[list[float]],
    vector_size: int,
  ) -> tuple[Document, int]:
    saved_doc_id: int | None = None
    vectors_synced: bool = False

    try:
      document: Document = self.document_repository.save(staged_document)
      if document.id is None:
        raise ValueError("Document ID phải được cấp trước khi đồng bộ vector")
      saved_doc_id = document.id

      saved_vectors_count: int = self._sync_vectors(
        document=document,
        is_new_document=is_new_document,
        diff=diff,
        vectors=vectors,
        vector_size=vector_size,
      )
      vectors_synced = True

      self.document_repository.commit()
      return document, saved_vectors_count
    except Exception:
      self.document_repository.rollback()
      if vectors_synced and is_new_document and saved_doc_id is not None:
        self._cleanup_orphaned_vectors(saved_doc_id)
      raise

  def _sync_vectors(
    self,
    document: Document,
    is_new_document: bool,
    diff: _ChunkDiff,
    vectors: list[list[float]],
    vector_size: int,
  ) -> int:
    assert document.id is not None

    if not is_new_document and diff.removed_hashes:
      self.vector_store.delete_by_hashes(document.id, diff.removed_hashes)

    new_chunk_indices: set[int] = {
      chunk.chunk_index for chunk in diff.new_chunks
    }
    chunks_to_upsert: list[DocumentChunk] = [
      chunk
      for chunk in document.chunks
      if chunk.chunk_index in new_chunk_indices
    ]
    if not chunks_to_upsert:
      return 0

    self.vector_store.ensure_collection(vector_size)
    self.vector_store.upsert_chunks(
      chunks=chunks_to_upsert,
      vectors=vectors,
    )
    return len(chunks_to_upsert)

  def _cleanup_orphaned_vectors(self, doc_id: int) -> None:
    try:
      self.vector_store.delete_by_doc_id(doc_id)
    except Exception:
      logger.exception(
        "Không thể dọn vector trên Qdrant cho doc_id=%s sau khi commit lỗi",
        doc_id,
      )
