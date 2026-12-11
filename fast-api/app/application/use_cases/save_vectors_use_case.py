from app.application.abstractions.vector_store import AbstractVectorStore
from app.application.use_cases.embed_chunks_use_case import EmbeddedChunksOutput


class SaveVectorsUseCase:
  def __init__(self, vector_store: AbstractVectorStore):
    self.vector_store = vector_store

  def execute(self, embedded: EmbeddedChunksOutput) -> int:
    if not embedded.chunks:
      return 0

    self.vector_store.ensure_collection(embedded.vector_size)
    self.vector_store.upsert_chunks(
      chunks=embedded.chunks,
      vectors=embedded.vectors,
    )
    return len(embedded.chunks)
