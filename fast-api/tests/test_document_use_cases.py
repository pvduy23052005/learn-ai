import unittest

from app.application.abstractions.embedding_model import AbstractEmbeddingModel
from app.application.abstractions.file_extractor import AbstractFileExtractor
from app.application.abstractions.text_chunker import (
  AbstractTextChunker,
  TextSplitPiece,
)
from app.application.abstractions.vector_store import (
  AbstractVectorStore,
  VectorSearchResult,
)
from app.application.use_cases.chunk_text_use_case import ChunkTextUseCase
from app.application.use_cases.extract_clean_use_case import (
  ExtractAndCleanUseCase,
  ExtractedDocumentOutput,
  UploadedFileInput,
)
from app.application.use_cases.save_document_and_vectors_use_case import (
  SaveDocumentAndVectorsUseCase,
)
from app.domain.document import DocumentChunk
from app.infra.database.in_memory import (
  InMemoryDatabase,
  InMemoryDocumentRepository,
)
from app.infra.external_services.chunker import LangChainTextChunker


class FakeTextChunker(AbstractTextChunker):
  def __init__(self, pieces_by_content: dict[str, list[TextSplitPiece]]):
    self.pieces_by_content = pieces_by_content

  def split(self, content: str) -> list[TextSplitPiece]:
    return self.pieces_by_content[content]


class FakeEmbeddingModel(AbstractEmbeddingModel):
  def __init__(self, dimension: int = 3, fail: bool = False):
    self._dimension = dimension
    self.fail = fail
    self.embed_calls: list[list[str]] = []

  @property
  def vector_size(self) -> int:
    return self._dimension

  def embed_documents(self, texts: list[str]) -> list[list[float]]:
    self.embed_calls.append(texts)
    if self.fail:
      raise RuntimeError("Gemini API timeout")
    return [[float(idx + 1)] * self._dimension for idx, _ in enumerate(texts)]

  def embed_query(self, text: str) -> list[float]:
    return [0.0] * self._dimension


class FakeVectorStore(AbstractVectorStore):
  def __init__(self, fail_on_upsert: bool = False):
    self.fail_on_upsert = fail_on_upsert
    self.ensured_sizes: list[int] = []
    self.points: dict[tuple[int, int, str], DocumentChunk] = {}
    self.deleted_hashes: list[tuple[int, list[str]]] = []

  def ensure_collection(self, vector_size: int) -> None:
    self.ensured_sizes.append(vector_size)

  def upsert_chunks(
    self,
    chunks: list[DocumentChunk],
    vectors: list[list[float]],
  ) -> None:
    if self.fail_on_upsert:
      raise RuntimeError("Qdrant unavailable")
    for chunk in chunks:
      assert chunk.metadata.doc_id is not None
      key = (chunk.metadata.doc_id, chunk.chunk_index, chunk.content_hash)
      self.points[key] = chunk

  def delete_by_doc_id(self, doc_id: int) -> None:
    self.points = {key: val for key, val in self.points.items() if key[0] != doc_id}

  def delete_by_hashes(self, doc_id: int, content_hashes: list[str]) -> None:
    self.deleted_hashes.append((doc_id, content_hashes))
    target = set(content_hashes)
    self.points = {
      key: val
      for key, val in self.points.items()
      if not (key[0] == doc_id and key[2] in target)
    }

  def search(
    self,
    query_vector: list[float],
    limit: int = 5,
    doc_id: int | None = None,
  ) -> list[VectorSearchResult]:
    return []


def make_extracted(content: str, filename: str = "guide.md") -> ExtractedDocumentOutput:
  return ExtractedDocumentOutput(
    filename=filename,
    content_type="text/markdown",
    size=len(content.encode("utf-8")),
    content=content,
  )


class TestDocumentUseCases(unittest.TestCase):
  def test_chunk_text_is_stateless_and_hashes_header(self) -> None:
    chunker = FakeTextChunker(
      {
        "doc_a": [
          TextSplitPiece(content="Same text", header="Intro"),
          TextSplitPiece(content="   ", header="Empty"),
        ],
        "doc_b": [
          TextSplitPiece(content="Same text", header="Summary"),
        ],
      }
    )
    chunk_uc = ChunkTextUseCase(chunker=chunker)

    chunks_a = chunk_uc.execute(make_extracted("doc_a"))
    chunks_b = chunk_uc.execute(make_extracted("doc_b"))

    self.assertEqual(len(chunks_a), 1)
    self.assertIsNone(chunks_a[0].metadata.doc_id)
    self.assertEqual(chunks_a[0].metadata.section, "Intro")
    self.assertNotEqual(chunks_a[0].content_hash, chunks_b[0].content_hash)

  def test_index_new_document_and_skip_unchanged_reupload(self) -> None:
    chunker = FakeTextChunker(
      {
        "v1": [
          TextSplitPiece(content="Alpha", header="H1"),
          TextSplitPiece(content="Beta", header="H2"),
        ]
      }
    )
    chunk_uc = ChunkTextUseCase(chunker=chunker)
    repo = InMemoryDocumentRepository(InMemoryDatabase())
    embed_model = FakeEmbeddingModel()
    vector_store = FakeVectorStore()
    index_uc = SaveDocumentAndVectorsUseCase(repo, embed_model, vector_store)

    extracted = make_extracted("v1")
    chunks = chunk_uc.execute(extracted)

    first = index_uc.execute(extracted, chunks)
    self.assertEqual(first.document.version, 1)
    self.assertEqual(first.new_chunks_count, 2)
    self.assertEqual(first.saved_vectors_count, 2)
    self.assertEqual(len(vector_store.points), 2)
    self.assertEqual(len(embed_model.embed_calls), 1)

    second = index_uc.execute(extracted, chunk_uc.execute(extracted))
    self.assertEqual(second.document.version, 1)
    self.assertEqual(second.new_chunks_count, 0)
    self.assertEqual(second.skipped_chunks_count, 2)
    self.assertEqual(second.embedded_chunks_count, 0)
    self.assertEqual(second.saved_vectors_count, 0)
    self.assertEqual(len(embed_model.embed_calls), 1)

  def test_index_update_embeds_new_and_deletes_removed_vectors(self) -> None:
    chunker = FakeTextChunker(
      {
        "v1": [
          TextSplitPiece(content="Keep me", header="H1"),
          TextSplitPiece(content="Old text", header="H2"),
        ],
        "v2": [
          TextSplitPiece(content="Keep me", header="H1"),
          TextSplitPiece(content="New text", header="H2"),
        ],
      }
    )
    chunk_uc = ChunkTextUseCase(chunker=chunker)
    repo = InMemoryDocumentRepository(InMemoryDatabase())
    embed_model = FakeEmbeddingModel()
    vector_store = FakeVectorStore()
    index_uc = SaveDocumentAndVectorsUseCase(repo, embed_model, vector_store)

    v1_extracted = make_extracted("v1")
    v1_chunks = chunk_uc.execute(v1_extracted)
    old_hash = v1_chunks[1].content_hash
    index_uc.execute(v1_extracted, v1_chunks)

    v2_extracted = make_extracted("v2")
    v2_chunks = chunk_uc.execute(v2_extracted)
    result = index_uc.execute(v2_extracted, v2_chunks)

    self.assertEqual(result.document.version, 2)
    self.assertEqual(result.new_chunks_count, 1)
    self.assertEqual(result.skipped_chunks_count, 1)
    self.assertEqual(result.embedded_chunks_count, 1)
    self.assertEqual(result.saved_vectors_count, 1)
    self.assertEqual(len(vector_store.points), 2)
    self.assertEqual(vector_store.deleted_hashes, [(1, [old_hash])])

  def test_embed_failure_keeps_db_clean_so_retry_succeeds(self) -> None:
    chunker = FakeTextChunker({"v1": [TextSplitPiece(content="Alpha", header="H1")]})
    chunk_uc = ChunkTextUseCase(chunker=chunker)
    repo = InMemoryDocumentRepository(InMemoryDatabase())
    embed_model = FakeEmbeddingModel(fail=True)
    vector_store = FakeVectorStore()
    index_uc = SaveDocumentAndVectorsUseCase(repo, embed_model, vector_store)

    extracted = make_extracted("v1")
    with self.assertRaises(RuntimeError):
      index_uc.execute(extracted, chunk_uc.execute(extracted))

    self.assertIsNone(repo.get_by_filename("guide.md"))
    self.assertEqual(len(vector_store.points), 0)

    embed_model.fail = False
    retry = index_uc.execute(extracted, chunk_uc.execute(extracted))
    self.assertEqual(retry.new_chunks_count, 1)
    self.assertEqual(retry.saved_vectors_count, 1)
    self.assertEqual(len(vector_store.points), 1)

  def test_qdrant_failure_rolls_back_db_so_retry_succeeds(self) -> None:
    chunker = FakeTextChunker({"v1": [TextSplitPiece(content="Alpha", header="H1")]})
    chunk_uc = ChunkTextUseCase(chunker=chunker)
    repo = InMemoryDocumentRepository(InMemoryDatabase())
    embed_model = FakeEmbeddingModel()
    vector_store = FakeVectorStore(fail_on_upsert=True)
    index_uc = SaveDocumentAndVectorsUseCase(repo, embed_model, vector_store)

    extracted = make_extracted("v1")
    with self.assertRaises(RuntimeError):
      index_uc.execute(extracted, chunk_uc.execute(extracted))

    self.assertIsNone(repo.get_by_filename("guide.md"))
    self.assertEqual(len(vector_store.points), 0)

    vector_store.fail_on_upsert = False
    retry = index_uc.execute(extracted, chunk_uc.execute(extracted))
    self.assertEqual(retry.document.version, 1)
    self.assertEqual(retry.new_chunks_count, 1)
    self.assertEqual(retry.saved_vectors_count, 1)
    self.assertEqual(len(vector_store.points), 1)

  def test_extract_promotes_pdf_headings_and_chunks_include_title_and_section(
    self,
  ) -> None:
    class FakeExtractor(AbstractFileExtractor):
      def extract(self, filename: str, raw_bytes: bytes) -> str:
        return raw_bytes.decode("utf-8")

    raw_pdf_text = (
      "Đề tài: Tự động hóa hạ tầng với Terraform và Ansible\n"
      "CHƯƠNG 1: MỞ ĐẦU\n"
      "1.4. Phạm vi nghiên cứu\n"
      "1.4.1. Trong phạm vi\n"
      "Máy ảo 1 chạy Nginx và Docker Container chứa ứng\n"
      "dụng backend.\n"
    )
    extract_uc = ExtractAndCleanUseCase(file_extractor=FakeExtractor())
    extracted = extract_uc.execute(
      UploadedFileInput(
        filename="CDKTPM.pdf",
        content_type="application/pdf",
        raw_bytes=raw_pdf_text.encode("utf-8"),
      )
    )
    self.assertIn("# Đề tài: Tự động hóa hạ tầng với Terraform và Ansible", extracted.content)
    self.assertIn("# CHƯƠNG 1: MỞ ĐẦU", extracted.content)
    self.assertIn("## 1.4. Phạm vi nghiên cứu", extracted.content)
    self.assertIn("### 1.4.1. Trong phạm vi", extracted.content)
    self.assertIn("chứa ứng dụng backend.", extracted.content)

    chunk_uc = ChunkTextUseCase(chunker=LangChainTextChunker())
    chunks = chunk_uc.execute(extracted)
    self.assertGreaterEqual(len(chunks), 1)
    target = chunks[-1]
    self.assertIn("1.4. Phạm vi nghiên cứu", target.metadata.section)
    self.assertIn("1.4.1. Trong phạm vi", target.metadata.section)
    self.assertIn("Đề tài: Tự động hóa hạ tầng với Terraform và Ansible", target.content)


if __name__ == "__main__":
  unittest.main()
