from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from qdrant_client import QdrantClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.application.use_cases.chunk_document_use_case import (
  ChunkDocumentUseCase,
)
from app.application.use_cases.embed_chunks_use_case import EmbedChunksUseCase
from app.application.use_cases.extract_clean_use_case import (
  ExtractAndCleanUseCase,
)
from app.application.use_cases.save_document_use_case import SaveDocumentUseCase
from app.application.use_cases.save_vectors_use_case import SaveVectorsUseCase
from app.infra.configs.postgres import (
  create_postgres_engine,
  create_session_factory,
)
from app.infra.configs.qdrant import create_qdrant_client
from app.infra.configs.settings import settings
from app.infra.database.postgres_document_repository import (
  PostgresDocumentRepository,
)
from app.infra.external_services.chunker import LangChainTextChunker
from app.infra.external_services.extractor import MarkItDownExtractor
from app.infra.external_services.gemini_embedding_model import (
  GeminiEmbeddingModel,
)
from app.infra.external_services.qdrant_vector_store import QdrantVectorStore

_qdrant_client: QdrantClient | None = None
_postgres_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_qdrant_client() -> QdrantClient:
  global _qdrant_client
  if _qdrant_client is None:
    _qdrant_client = create_qdrant_client()
  return _qdrant_client

def get_postgres_engine() -> Engine:
  global _postgres_engine
  if _postgres_engine is None:
    _postgres_engine = create_postgres_engine()
  return _postgres_engine


def get_db_session() -> Iterator[Session]:
  global _session_factory
  if _session_factory is None:
    _session_factory = create_session_factory(get_postgres_engine())
  session = _session_factory()
  try:
    yield session
  finally:
    session.close()


def get_extract_and_clean_use_case() -> ExtractAndCleanUseCase:
  return ExtractAndCleanUseCase(file_extractor=MarkItDownExtractor())


def get_chunk_document_use_case(
  session: Annotated[Session, Depends(get_db_session)],
) -> ChunkDocumentUseCase:
  return ChunkDocumentUseCase(
    chunker=LangChainTextChunker(),
    document_repo=PostgresDocumentRepository(session=session),
  )


def get_save_document_use_case(
  session: Annotated[Session, Depends(get_db_session)],
) -> SaveDocumentUseCase:
  return SaveDocumentUseCase(
    document_repo=PostgresDocumentRepository(session=session),
  )


def get_embed_chunks_use_case() -> EmbedChunksUseCase:
  embedding_model = GeminiEmbeddingModel(
    api_key=settings.gemini_api_key,
    model_name=settings.gemini_embedding_model,
    dimension=settings.gemini_embedding_dimension,
  )
  return EmbedChunksUseCase(embedding_model=embedding_model)


def get_save_vectors_use_case() -> SaveVectorsUseCase:
  vector_store = QdrantVectorStore(
    client=get_qdrant_client(),
    collection_name=settings.qdrant_collection,
  )
  return SaveVectorsUseCase(vector_store=vector_store)
