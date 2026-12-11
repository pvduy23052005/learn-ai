from dataclasses import dataclass

from app.application.abstractions.embedding_model import AbstractEmbeddingModel
from app.domain.document import DocumentChunk


@dataclass(frozen=True)
class EmbeddedChunksOutput:
  chunks: list[DocumentChunk]
  vectors: list[list[float]]
  vector_size: int


class EmbedChunksUseCase:
  def __init__(self, embedding_model: AbstractEmbeddingModel):
    self.embedding_model = embedding_model

  def execute(self, chunks: list[DocumentChunk]) -> EmbeddedChunksOutput:
    if not chunks:
      return EmbeddedChunksOutput(
        chunks=[],
        vectors=[],
        vector_size=self.embedding_model.vector_size,
      )

    texts: list[str] = [chunk.content for chunk in chunks]
    vectors: list[list[float]] = self.embedding_model.embed_documents(texts)

    return EmbeddedChunksOutput(
      chunks=chunks,
      vectors=vectors,
      vector_size=self.embedding_model.vector_size,
    )
