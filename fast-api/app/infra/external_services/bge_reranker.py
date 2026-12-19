import logging
import math
from dataclasses import replace
from typing import Any

from app.application.abstractions.reranker import AbstractReranker
from app.application.abstractions.vector_store import VectorSearchResult

logger = logging.getLogger(__name__)

_MAX_PASSAGE_CHARS: int = 1500


def _sigmoid(value: float) -> float:
  if value >= 0:
    return 1.0 / (1.0 + math.exp(-value))
  exp_val = math.exp(value)
  return exp_val / (1.0 + exp_val)


class BgeReranker(AbstractReranker):

  def __init__(
    self,
    model_name: str = "BAAI/bge-reranker-v2-m3",
    model: Any | None = None,
  ):
    self._model_name = model_name
    self._model: Any | None = model

  def _get_model(self) -> Any:
    if self._model is None:
      import torch
      from sentence_transformers import CrossEncoder

      logger.info("Đang tải Cross-Encoder reranker (float16): %s", self._model_name)
      self._model = CrossEncoder(
        self._model_name,
        activation_fn=torch.nn.Identity(),
        model_kwargs={"torch_dtype": torch.float16},
      )
    return self._model

  def rerank(
    self,
    query: str,
    results: list[VectorSearchResult],
    top_n: int,
  ) -> list[VectorSearchResult]:
    if not results or top_n <= 0:
      return []
    if len(results) <= 1:
      return results[:top_n]

    pairs: list[tuple[str, str]] = [
      (query, item.content[:_MAX_PASSAGE_CHARS]) for item in results
    ]

    try:
      model = self._get_model()
      raw_scores = model.predict(pairs)
      reranked: list[VectorSearchResult] = [
        replace(item, score=_sigmoid(float(raw_score)))
        for item, raw_score in zip(results, raw_scores, strict=True)
      ]
      reranked.sort(key=lambda item: item.score, reverse=True)
      return reranked[:top_n]
    except (ImportError, RuntimeError, ValueError, TypeError) as exc:
      logger.warning(
        "BgeReranker lỗi (%s), fallback về kết quả Hybrid Search gốc", exc
      )
      return results[:top_n]
