from google import genai
from google.genai import types
from app.application.abstractions.embedding_model import AbstractEmbeddingModel


class GeminiEmbeddingModel(AbstractEmbeddingModel):
  def __init__(
    self,
    api_key: str,
    model_name: str = "gemini-embedding-001",
    dimension: int = 768,
    batch_size: int = 100,
  ):
    if not api_key:
      raise ValueError("GEMINI_API_KEY chưa được cấu hình")
    self._client = genai.Client(api_key=api_key)
    self._model_name = model_name
    self._dimension = dimension
    self._batch_size = batch_size

  @property
  def vector_size(self) -> int:
    return self._dimension

  def embed_documents(self, texts: list[str]) -> list[list[float]]:
    if not texts:
      return []

    vectors: list[list[float]] = []
    config = types.EmbedContentConfig(
      task_type="RETRIEVAL_DOCUMENT",
      output_dimensionality=self._dimension,
    )
    for start in range(0, len(texts), self._batch_size):
      batch = texts[start : start + self._batch_size]
      response = self._client.models.embed_content(
        model=self._model_name,
        contents=batch,
        config=config,
      )
      for embedding in response.embeddings or []:
        vectors.append(list(embedding.values or []))
    return vectors

  def embed_query(self, text: str) -> list[float]:
    config = types.EmbedContentConfig(
      task_type="RETRIEVAL_QUERY",
      output_dimensionality=self._dimension,
    )
    response = self._client.models.embed_content(
      model=self._model_name,
      contents=text,
      config=config,
    )
    if not response.embeddings:
      return []
    return list(response.embeddings[0].values or [])
