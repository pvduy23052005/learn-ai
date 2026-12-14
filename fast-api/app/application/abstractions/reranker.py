from abc import ABC, abstractmethod

from app.application.abstractions.vector_store import VectorSearchResult


class AbstractReranker(ABC):
  @abstractmethod
  def rerank(
    self,
    query: str,
    results: list[VectorSearchResult],
    top_n: int,
  ) -> list[VectorSearchResult]:
    pass
