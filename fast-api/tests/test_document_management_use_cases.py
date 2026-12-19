import re
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.application.abstractions.vector_store import (
  AbstractVectorStore,
  VectorSearchResult,
)
from app.application.use_cases.delete_document_use_case import (
  DeleteDocumentOutput,
  DeleteDocumentUseCase,
)
from app.application.use_cases.get_document_chunks_use_case import (
  GetDocumentChunksInput,
  GetDocumentChunksUseCase,
)
from app.application.use_cases.list_documents_use_case import (
  ListDocumentsInput,
  ListDocumentsOutput,
  ListDocumentsUseCase,
)
from app.domain.document import ChunkMetadata, Document, DocumentChunk
from app.domain.exceptions import BadRequestError, NotFoundError
from app.infra.configs.postgres import Base
from app.infra.database.in_memory import (
  InMemoryDatabase,
  InMemoryDocumentRepository,
)
from app.infra.database.models.document_chunk_model import DocumentChunkModel  # noqa: F401
from app.infra.database.models.document_model import DocumentModel  # noqa: F401
from app.infra.database.postgres_document_repository import PostgresDocumentRepository
from app.infra.dependencies import get_get_document_chunks_use_case
from app.main import app


class FakeVectorStore(AbstractVectorStore):
  def __init__(self, fail_on_delete: bool = False):
    self.fail_on_delete = fail_on_delete
    self.deleted_doc_ids: list[int] = []

  def ensure_collection(self, vector_size: int) -> None:
    return None

  def upsert_chunks(
    self,
    chunks: list[DocumentChunk],
    vectors: list[list[float]],
  ) -> None:
    return None

  def delete_by_doc_id(self, doc_id: int) -> None:
    if self.fail_on_delete:
      raise RuntimeError("Qdrant delete failed")
    self.deleted_doc_ids.append(doc_id)

  def delete_by_hashes(self, doc_id: int, content_hashes: list[str]) -> None:
    return None

  def search(
    self,
    query_vector: list[float],
    limit: int = 5,
    doc_id: int | None = None,
  ) -> list[VectorSearchResult]:
    return []


def seed_document(
  repo: InMemoryDocumentRepository,
  filename: str,
  chunk_count: int = 2,
) -> Document:
  chunks: list[DocumentChunk] = [
    DocumentChunk(
      chunk_index=index,
      content=f"[{filename}]\nChunk {index}",
      content_hash=f"hash-{filename}-{index}",
      token_count=5,
      metadata=ChunkMetadata(doc_id=None, filename=filename, section=""),
    )
    for index in range(chunk_count)
  ]
  saved: Document = repo.save(
    Document(
      id=None,
      filename=filename,
      content_type="text/markdown",
      size=100,
      version=1,
      content="full text",
      chunks=chunks,
    )
  )
  repo.commit()
  return saved


class TestDocumentManagementUseCases(unittest.TestCase):
  def test_list_documents_returns_paginated_summaries(self) -> None:
    repo = InMemoryDocumentRepository(InMemoryDatabase())
    seed_document(repo, "doc1.md", chunk_count=2)
    seed_document(repo, "doc2.md", chunk_count=3)
    seed_document(repo, "doc3.md", chunk_count=1)
    list_use_case = ListDocumentsUseCase(repo)

    output: ListDocumentsOutput = list_use_case.execute(
      ListDocumentsInput(limit=2, offset=1)
    )

    self.assertEqual(output.total_documents, 3)
    self.assertEqual(len(output.documents), 2)
    self.assertEqual(output.documents[0].filename, "doc2.md")
    self.assertEqual(output.documents[0].total_chunks, 3)
    self.assertEqual(output.documents[1].filename, "doc1.md")

  def test_list_documents_validates_pagination_params(self) -> None:
    repo = InMemoryDocumentRepository(InMemoryDatabase())
    list_use_case = ListDocumentsUseCase(repo)

    with self.assertRaises(BadRequestError):
      list_use_case.execute(ListDocumentsInput(limit=0))

    with self.assertRaises(BadRequestError):
      list_use_case.execute(ListDocumentsInput(offset=-1))

  def test_get_document_chunks_use_case_validates_and_slices(self) -> None:
    repo = InMemoryDocumentRepository(InMemoryDatabase())
    seeded: Document = seed_document(repo, "guide.md", chunk_count=4)
    assert seeded.id is not None
    use_case = GetDocumentChunksUseCase(repo)

    chunk_slice = use_case.execute(
      GetDocumentChunksInput(doc_id=seeded.id, start_chunk=1, limit=2)
    )
    self.assertEqual(chunk_slice.document.id, seeded.id)
    self.assertEqual(chunk_slice.document.filename, "guide.md")
    self.assertEqual(chunk_slice.document.total_chunks, 4)
    self.assertEqual([c.chunk_index for c in chunk_slice.chunks], [1, 2])

    with self.assertRaises(NotFoundError):
      use_case.execute(GetDocumentChunksInput(doc_id=999))

    with self.assertRaises(BadRequestError):
      use_case.execute(GetDocumentChunksInput(doc_id=0))

    with self.assertRaises(BadRequestError):
      use_case.execute(GetDocumentChunksInput(doc_id=seeded.id, start_chunk=-1))

    with self.assertRaises(BadRequestError):
      use_case.execute(GetDocumentChunksInput(doc_id=seeded.id, limit=0))

  def test_get_document_endpoint_returns_sliced_chunks(self) -> None:
    repo = InMemoryDocumentRepository(InMemoryDatabase())
    seeded: Document = seed_document(repo, "api-guide.md", chunk_count=5)
    assert seeded.id is not None
    app.dependency_overrides[get_get_document_chunks_use_case] = (
      lambda: GetDocumentChunksUseCase(repo)
    )
    try:
      with TestClient(app) as client:
        response = client.get(
          f"/documents/{seeded.id}",
          params={"start_chunk": 2, "limit": 2},
        )
    finally:
      app.dependency_overrides.clear()

    self.assertEqual(response.status_code, 200)
    payload = response.json()
    self.assertEqual(payload["id"], seeded.id)
    self.assertEqual(payload["filename"], "api-guide.md")
    self.assertEqual(payload["total_chunks"], 5)
    self.assertEqual([c["chunk_index"] for c in payload["chunks"]], [2, 3])

  def test_postgres_repository_get_chunk_slice_queries_only_requested_chunks(
    self,
  ) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    executed_sql: list[str] = []

    @event.listens_for(engine, "before_cursor_execute")
    def _capture_sql(conn, cursor, statement, parameters, context, executemany):
      executed_sql.append(statement)

    try:
      with Session(engine) as session:
        repo = PostgresDocumentRepository(session)
        saved = repo.save(
          Document(
            id=None,
            filename="big-guide.pdf",
            content_type="application/pdf",
            size=500,
            version=2,
            content="FULL_DOCUMENT_BODY_SHOULD_NOT_BE_SELECTED",
            chunks=[
              DocumentChunk(
                chunk_index=idx,
                content=f"Chunk body {idx}",
                content_hash=f"hash-{idx}",
                token_count=10,
                metadata=ChunkMetadata(
                  doc_id=None,
                  filename="big-guide.pdf",
                  section=f"Section {idx}",
                ),
              )
              for idx in range(5)
            ],
          )
        )
        repo.commit()
        assert saved.id is not None

        executed_sql.clear()
        chunk_slice = repo.get_chunk_slice(saved.id, start_chunk=2, limit=2)

        self.assertIsNotNone(chunk_slice)
        assert chunk_slice is not None
        self.assertEqual(chunk_slice.document.id, saved.id)
        self.assertEqual(chunk_slice.document.filename, "big-guide.pdf")
        self.assertEqual(chunk_slice.document.version, 2)
        self.assertEqual(chunk_slice.document.total_chunks, 5)
        self.assertEqual([c.chunk_index for c in chunk_slice.chunks], [2, 3])
        self.assertEqual(chunk_slice.chunks[0].metadata.section, "Section 2")
        self.assertTrue(
          all(
            re.search(r"\bdocuments\.content\b", sql) is None
            for sql in executed_sql
          ),
          f"Unexpectedly selected documents.content in: {executed_sql}",
        )
        self.assertIsNone(repo.get_chunk_slice(999, start_chunk=0, limit=2))
    finally:
      engine.dispose()

  def test_delete_document_removes_from_repo_and_vector_store(self) -> None:
    repo = InMemoryDocumentRepository(InMemoryDatabase())
    seeded: Document = seed_document(repo, "remove-me.md", chunk_count=2)
    assert seeded.id is not None
    vector_store = FakeVectorStore()
    delete_use_case = DeleteDocumentUseCase(repo, vector_store)

    output: DeleteDocumentOutput = delete_use_case.execute(seeded.id)

    self.assertEqual(output.id, seeded.id)
    self.assertEqual(output.filename, "remove-me.md")
    self.assertTrue(output.deleted)
    self.assertIsNone(repo.get_by_id(seeded.id))
    self.assertEqual(vector_store.deleted_doc_ids, [seeded.id])

  def test_delete_missing_document_raises_not_found_without_calling_qdrant(
    self,
  ) -> None:
    repo = InMemoryDocumentRepository(InMemoryDatabase())
    vector_store = FakeVectorStore()
    delete_use_case = DeleteDocumentUseCase(repo, vector_store)

    with self.assertRaises(NotFoundError):
      delete_use_case.execute(123)

    self.assertEqual(vector_store.deleted_doc_ids, [])

  def test_delete_rolls_back_repo_when_qdrant_fails(self) -> None:
    repo = InMemoryDocumentRepository(InMemoryDatabase())
    seeded: Document = seed_document(repo, "keep-me.md", chunk_count=1)
    assert seeded.id is not None
    vector_store = FakeVectorStore(fail_on_delete=True)
    delete_use_case = DeleteDocumentUseCase(repo, vector_store)

    with self.assertRaises(RuntimeError):
      delete_use_case.execute(seeded.id)

    preserved: Document | None = repo.get_by_id(seeded.id)
    self.assertIsNotNone(preserved)
    assert preserved is not None
    self.assertEqual(preserved.filename, "keep-me.md")


if __name__ == "__main__":
  unittest.main()
