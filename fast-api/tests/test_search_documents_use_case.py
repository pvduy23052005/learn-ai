import unittest
from dataclasses import replace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from httpx import Headers
from qdrant_client.http.exceptions import UnexpectedResponse
from qdrant_client.models import Fusion, FusionQuery

from app.application.abstractions.embedding_model import AbstractEmbeddingModel
from app.application.abstractions.reranker import AbstractReranker
from app.application.abstractions.vector_store import (
  AbstractVectorStore,
  VectorSearchResult,
)
from app.application.use_cases.search_documents_use_case import (
  SearchDocumentsInput,
  SearchDocumentsOutput,
  SearchDocumentsUseCase,
)
from app.domain.document import DocumentChunk
from app.domain.exceptions import BadRequestError
from app.infra.dependencies import get_search_documents_use_case
from app.infra.external_services.bge_reranker import BgeReranker
from app.infra.external_services.qdrant_vector_store import (
  DENSE_VECTOR_NAME,
  SPARSE_VECTOR_NAME,
  QdrantVectorStore,
  encode_sparse_text,
)
from app.main import app


class FakeEmbeddingModel(AbstractEmbeddingModel):
  def __init__(self, query_vector: list[float] | None = None):
    self._query_vector = query_vector if query_vector is not None else [0.1, 0.2, 0.3]
    self.query_calls: list[str] = []

  @property
  def vector_size(self) -> int:
    return len(self._query_vector)

  def embed_documents(self, texts: list[str]) -> list[list[float]]:
    return []

  def embed_query(self, text: str) -> list[float]:
    self.query_calls.append(text)
    return list(self._query_vector)


class FakeVectorStore(AbstractVectorStore):
  def __init__(self, results: list[VectorSearchResult] | None = None):
    self._results = results or []
    self.search_calls: list[tuple[list[float], int, int | None, str | None]] = []

  def ensure_collection(self, vector_size: int) -> None:
    return None

  def upsert_chunks(
    self,
    chunks: list[DocumentChunk],
    vectors: list[list[float]],
  ) -> None:
    return None

  def delete_by_doc_id(self, doc_id: int) -> None:
    return None

  def delete_by_hashes(self, doc_id: int, content_hashes: list[str]) -> None:
    return None

  def search(
    self,
    query_vector: list[float],
    limit: int = 5,
    doc_id: int | None = None,
    query_text: str | None = None,
  ) -> list[VectorSearchResult]:
    self.search_calls.append((query_vector, limit, doc_id, query_text))
    return list(self._results)


def make_result(
  *,
  doc_id: int = 1,
  chunk_index: int = 0,
  score: float = 0.9,
  content: str = "Sample chunk",
) -> VectorSearchResult:
  return VectorSearchResult(
    doc_id=doc_id,
    filename="guide.md",
    section="Intro",
    chunk_index=chunk_index,
    content=content,
    content_hash=f"hash-{doc_id}-{chunk_index}",
    score=score,
  )


class TestSearchDocumentsUseCase(unittest.TestCase):
  def test_search_success_forwards_params_and_strips_query(self) -> None:
    expected_results: list[VectorSearchResult] = [
      make_result(doc_id=2, chunk_index=1, score=0.92),
      make_result(doc_id=2, chunk_index=3, score=0.81),
    ]
    embedding_model = FakeEmbeddingModel([0.5, 0.6])
    vector_store = FakeVectorStore(expected_results)
    search_use_case = SearchDocumentsUseCase(embedding_model, vector_store)

    output: SearchDocumentsOutput = search_use_case.execute(
      SearchDocumentsInput(query="  cách cài đặt  ", limit=10, doc_id=2)
    )

    self.assertEqual(output.query, "cách cài đặt")
    self.assertEqual(output.total_results, 2)
    self.assertEqual(output.results, expected_results)
    self.assertEqual(embedding_model.query_calls, ["cách cài đặt"])
    self.assertEqual(vector_store.search_calls, [([0.5, 0.6], 10, 2, "cách cài đặt")])

  def test_search_filters_by_min_score(self) -> None:
    results: list[VectorSearchResult] = [
      make_result(chunk_index=0, score=0.88),
      make_result(chunk_index=1, score=0.65),
    ]
    search_use_case = SearchDocumentsUseCase(
      FakeEmbeddingModel(), FakeVectorStore(results)
    )

    output: SearchDocumentsOutput = search_use_case.execute(
      SearchDocumentsInput(query="rag", min_score=0.75)
    )

    self.assertEqual(output.total_results, 1)
    self.assertEqual(output.results[0].chunk_index, 0)

  def test_blank_query_raises_bad_request_without_embedding(self) -> None:
    embedding_model = FakeEmbeddingModel()
    vector_store = FakeVectorStore()
    search_use_case = SearchDocumentsUseCase(embedding_model, vector_store)

    with self.assertRaises(BadRequestError):
      search_use_case.execute(SearchDocumentsInput(query="   "))

    self.assertEqual(embedding_model.query_calls, [])
    self.assertEqual(vector_store.search_calls, [])

  def test_empty_embedding_vector_raises_value_error(self) -> None:
    embedding_model = FakeEmbeddingModel(query_vector=[])
    vector_store = FakeVectorStore()
    search_use_case = SearchDocumentsUseCase(embedding_model, vector_store)

    with self.assertRaises(ValueError):
      search_use_case.execute(SearchDocumentsInput(query="hello"))

    self.assertEqual(vector_store.search_calls, [])

  def test_qdrant_search_returns_empty_when_collection_missing(self) -> None:
    mock_client = MagicMock()
    mock_client.query_points.side_effect = UnexpectedResponse(
      status_code=404,
      reason_phrase="Not Found",
      content=b"Collection not found",
      headers=Headers(),
    )
    store = QdrantVectorStore(client=mock_client, collection_name="documents")

    results: list[VectorSearchResult] = store.search(query_vector=[0.1, 0.2])

    self.assertEqual(results, [])
    mock_client.collection_exists.assert_not_called()
    mock_client.query_points.assert_called_once()

  def test_qdrant_search_reraises_non_404_errors(self) -> None:
    mock_client = MagicMock()
    mock_client.query_points.side_effect = UnexpectedResponse(
      status_code=500,
      reason_phrase="Internal Server Error",
      content=b"Qdrant failure",
      headers=Headers(),
    )
    store = QdrantVectorStore(client=mock_client, collection_name="documents")

    with self.assertRaises(UnexpectedResponse):
      store.search(query_vector=[0.1, 0.2])

  def test_qdrant_search_uses_hybrid_rrf_when_query_text_provided(self) -> None:
    mock_client = MagicMock()
    mock_client.query_points.return_value = MagicMock(points=[])
    store = QdrantVectorStore(client=mock_client, collection_name="documents")

    store.search(query_vector=[0.1, 0.2], limit=5, query_text="Terraform UFW")

    mock_client.query_points.assert_called_once()
    kwargs = mock_client.query_points.call_args.kwargs
    self.assertEqual(kwargs["query"], FusionQuery(fusion=Fusion.RRF))
    self.assertEqual(len(kwargs["prefetch"]), 2)
    self.assertEqual(kwargs["prefetch"][0].using, DENSE_VECTOR_NAME)
    self.assertEqual(kwargs["prefetch"][1].using, SPARSE_VECTOR_NAME)

  def test_encode_sparse_text_handles_vietnamese_and_deduplicates(self) -> None:
    sparse = encode_sparse_text("Terraform và Ansible, Terraform!")
    self.assertGreater(len(sparse.indices), 0)
    self.assertEqual(sparse.indices, sorted(sparse.indices))
    self.assertEqual(len(sparse.indices), len(set(sparse.indices)))
    self.assertTrue(all(v >= 1.0 for v in sparse.values))

  def test_search_with_reranker_expands_candidates_and_reranks(self) -> None:
    class FakeReranker(AbstractReranker):
      def __init__(self) -> None:
        self.calls: list[tuple[str, int, int]] = []

      def rerank(
        self,
        query: str,
        results: list[VectorSearchResult],
        top_n: int,
      ) -> list[VectorSearchResult]:
        self.calls.append((query, len(results), top_n))
        reversed_results = [
          replace(item, score=0.95 - idx * 0.1)
          for idx, item in enumerate(reversed(results))
        ]
        return reversed_results[:top_n]

    candidates = [
      make_result(chunk_index=0, score=0.5),
      make_result(chunk_index=1, score=0.4),
      make_result(chunk_index=2, score=0.3),
    ]
    vector_store = FakeVectorStore(candidates)
    reranker = FakeReranker()
    search_use_case = SearchDocumentsUseCase(
      FakeEmbeddingModel([0.1, 0.2]),
      vector_store,
      reranker=reranker,
    )

    output = search_use_case.execute(
      SearchDocumentsInput(query="  VM1 làm gì?  ", limit=2)
    )

    self.assertEqual(vector_store.search_calls, [([0.1, 0.2], 20, None, "VM1 làm gì?")])
    self.assertEqual(reranker.calls, [("VM1 làm gì?", 3, 2)])
    self.assertEqual([r.chunk_index for r in output.results], [2, 1])

  def test_bge_reranker_sorts_by_sigmoid_score_and_falls_back(self) -> None:
    candidates = [
      make_result(chunk_index=0, score=0.5, content="Tín dụng UDAI"),
      make_result(chunk_index=1, score=0.4, content="Máy ảo 1 chạy Nginx"),
    ]
    fake_model = MagicMock()
    fake_model.predict.return_value = [-2.0, 2.5]
    reranker = BgeReranker(model=fake_model)

    reranked = reranker.rerank("VM1 làm gì?", candidates, top_n=2)
    self.assertEqual([r.chunk_index for r in reranked], [1, 0])
    self.assertGreater(reranked[0].score, 0.9)
    self.assertLess(reranked[1].score, 0.2)

    fake_model.predict.side_effect = RuntimeError("OOM")
    fallback = reranker.rerank("VM1 làm gì?", candidates, top_n=1)
    self.assertEqual([r.chunk_index for r in fallback], [0])

  def test_bge_reranker_loads_cross_encoder_with_identity_activation(self) -> None:
    import sys
    import types
    from unittest.mock import patch

    fake_identity_cls = MagicMock(name="Identity")
    fake_identity_instance = MagicMock(name="identity_instance")
    fake_identity_cls.return_value = fake_identity_instance
    fake_torch = types.SimpleNamespace(
      float16="float16",
      nn=types.SimpleNamespace(Identity=fake_identity_cls),
    )
    fake_cross_encoder = MagicMock(name="CrossEncoder")
    fake_st = types.SimpleNamespace(CrossEncoder=fake_cross_encoder)

    reranker = BgeReranker(model_name="BAAI/bge-reranker-v2-m3")
    with patch.dict(
      sys.modules,
      {"torch": fake_torch, "sentence_transformers": fake_st},
    ):
      loaded = reranker._get_model()

    self.assertIs(loaded, fake_cross_encoder.return_value)
    fake_cross_encoder.assert_called_once_with(
      "BAAI/bge-reranker-v2-m3",
      activation_fn=fake_identity_instance,
      model_kwargs={"torch_dtype": "float16"},
    )

  def test_search_endpoint_returns_results_and_validates_blank_query(self) -> None:
    results: list[VectorSearchResult] = [
      make_result(doc_id=1, chunk_index=0, score=0.95, content="FastAPI guide")
    ]
    fake_use_case = SearchDocumentsUseCase(
      FakeEmbeddingModel(), FakeVectorStore(results)
    )
    app.dependency_overrides[get_search_documents_use_case] = lambda: fake_use_case
    try:
      client = TestClient(app)

      response = client.post(
        "/documents/search",
        json={"query": "FastAPI", "limit": 3, "doc_id": 1},
      )
      self.assertEqual(response.status_code, 200)
      payload = response.json()
      self.assertEqual(payload["query"], "FastAPI")
      self.assertEqual(payload["total_results"], 1)
      self.assertEqual(payload["results"][0]["content"], "FastAPI guide")

      blank_response = client.post(
        "/documents/search",
        json={"query": "   "},
      )
      self.assertEqual(blank_response.status_code, 400)
      self.assertEqual(blank_response.json()["error"], "BadRequestError")
    finally:
      app.dependency_overrides.clear()


if __name__ == "__main__":
  unittest.main()
