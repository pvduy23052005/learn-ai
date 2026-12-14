from dataclasses import dataclass

from app.application.abstractions.embedding_model import AbstractEmbeddingModel
from app.application.abstractions.reranker import AbstractReranker
from app.application.abstractions.vector_store import (
  AbstractVectorStore,
  VectorSearchResult,
)
from app.domain.exceptions import BadRequestError

_MIN_LIMIT: int = 1
_MAX_LIMIT: int = 50


@dataclass(frozen=True)
class SearchDocumentsInput:
  query: str
  limit: int = 5
  doc_id: int | None = None
  min_score: float | None = None


@dataclass(frozen=True)
class SearchDocumentsOutput:
  query: str
  total_results: int
  results: list[VectorSearchResult]


class SearchDocumentsUseCase:
  def __init__(
    self,
    embedding_model: AbstractEmbeddingModel,
    vector_store: AbstractVectorStore,
    reranker: AbstractReranker | None = None,
  ):
    self.embedding_model = embedding_model
    self.vector_store = vector_store
    self.reranker = reranker

  def execute(self, search_input: SearchDocumentsInput) -> SearchDocumentsOutput:
    cleaned_query: str = search_input.query.strip()
    if not cleaned_query:
      raise BadRequestError("Câu truy vấn không được để trống")

    if not (_MIN_LIMIT <= search_input.limit <= _MAX_LIMIT):
      raise BadRequestError(
        f"limit phải nằm trong khoảng {_MIN_LIMIT} đến {_MAX_LIMIT}"
      )

    if search_input.min_score is not None and not (
      0.0 <= search_input.min_score <= 1.0
    ):
      raise BadRequestError("min_score phải nằm trong khoảng 0.0 đến 1.0")

    query_vector: list[float] = self.embedding_model.embed_query(cleaned_query)
    if not query_vector:
      raise ValueError("Không tạo được embedding vector cho câu truy vấn")

    initial_limit: int = (
      min(max(search_input.limit * 4, 20), _MAX_LIMIT)
      if self.reranker is not None
      else search_input.limit
    )
    results: list[VectorSearchResult] = self.vector_store.search(
      query_vector=query_vector,
      limit=initial_limit,
      doc_id=search_input.doc_id,
      query_text=cleaned_query,
    )

    if self.reranker is not None and results:
      results = self.reranker.rerank(
        query=cleaned_query,
        results=results,
        top_n=search_input.limit,
      )

    if search_input.min_score is not None:
      min_score: float = search_input.min_score
      results = [item for item in results if item.score >= min_score]

    return SearchDocumentsOutput(
      query=cleaned_query,
      total_results=len(results),
      results=results,
    )
