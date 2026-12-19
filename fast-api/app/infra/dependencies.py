from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_ollama import ChatOllama
from qdrant_client import QdrantClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.application.abstractions.conversation_repository import (
  AbstractConversationRepository,
)
from app.application.abstractions.llm_model import AbstractLLMModel
from app.application.abstractions.reranker import AbstractReranker
from app.application.use_cases.agent_ask_use_case import AgentAskUseCase
from app.application.use_cases.ask_documents_use_case import (
  AskDocumentsUseCase,
)
from app.application.use_cases.chunk_text_use_case import ChunkTextUseCase
from app.application.use_cases.delete_document_use_case import (
  DeleteDocumentUseCase,
)
from app.application.use_cases.extract_clean_use_case import (
  ExtractAndCleanUseCase,
)
from app.application.use_cases.get_document_chunks_use_case import (
  GetDocumentChunksUseCase,
)
from app.application.use_cases.list_documents_use_case import (
  ListDocumentsUseCase,
)
from app.application.use_cases.save_document_and_vectors_use_case import (
  SaveDocumentAndVectorsUseCase,
)
from app.application.use_cases.search_documents_use_case import (
  SearchDocumentsUseCase,
)
from app.infra.agent_graph.langgraph_runner import LangGraphAgentRunner
from app.infra.agent_graph.tools import build_langgraph_tools
from app.infra.configs.postgres import (
  create_postgres_engine,
  create_session_factory,
)
from app.infra.configs.qdrant import create_qdrant_client
from app.infra.configs.settings import settings
from app.infra.database.postgres_conversation_repository import (
  PostgresConversationRepository,
)
from app.infra.database.postgres_document_repository import (
  PostgresDocumentRepository,
)
from app.infra.external_services.bge_reranker import BgeReranker
from app.infra.external_services.chunker import LangChainTextChunker
from app.infra.external_services.extractor import MarkItDownExtractor
from app.infra.external_services.gemini_embedding_model import (
  GeminiEmbeddingModel,
)
from app.infra.external_services.gemini_llm_model import GeminiLLMModel
from app.infra.external_services.ollama_llm_model import OllamaLLMModel
from app.infra.external_services.qdrant_vector_store import QdrantVectorStore
from app.infra.prompts.agent_prompt import AGENT_SYSTEM_INSTRUCTION
from app.infra.prompts.ask_documents_prompt import AskDocumentsPromptBuilder

_qdrant_client: QdrantClient | None = None
_postgres_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None
_embedding_model: GeminiEmbeddingModel | None = None
_vector_store: QdrantVectorStore | None = None
_llm_model: AbstractLLMModel | None = None
_prompt_builder: AskDocumentsPromptBuilder | None = None
_reranker: AbstractReranker | None = None
_reranker_initialized: bool = False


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


def get_chunk_text_use_case() -> ChunkTextUseCase:
  return ChunkTextUseCase(chunker=LangChainTextChunker())


def get_embedding_model() -> GeminiEmbeddingModel:
  global _embedding_model
  if _embedding_model is None:
    _embedding_model = GeminiEmbeddingModel(
      api_key=settings.gemini_api_key,
      model_name=settings.gemini_embedding_model,
      dimension=settings.gemini_embedding_dimension,
    )
  return _embedding_model


def get_vector_store() -> QdrantVectorStore:
  global _vector_store
  if _vector_store is None:
    _vector_store = QdrantVectorStore(
      client=get_qdrant_client(),
      collection_name=settings.qdrant_collection,
    )
  return _vector_store


def get_llm_model() -> AbstractLLMModel:
  global _llm_model
  if _llm_model is None:
    if settings.llm_provider == "ollama":
      _llm_model = OllamaLLMModel(
        base_url=settings.ollama_base_url,
        model_name=settings.ollama_chat_model,
        temperature=settings.llm_temperature,
        timeout=settings.ollama_timeout,
        think=settings.ollama_think,
      )
    else:
      _llm_model = GeminiLLMModel(
        api_key=settings.gemini_api_key,
        model_name=settings.gemini_chat_model,
        temperature=settings.llm_temperature,
      )
  return _llm_model


def get_ask_prompt_builder() -> AskDocumentsPromptBuilder:
  global _prompt_builder
  if _prompt_builder is None:
    _prompt_builder = AskDocumentsPromptBuilder()
  return _prompt_builder


def get_save_document_and_vectors_use_case(
  session: Annotated[Session, Depends(get_db_session)],
) -> SaveDocumentAndVectorsUseCase:
  return SaveDocumentAndVectorsUseCase(
    document_repository=PostgresDocumentRepository(session=session),
    embedding_model=get_embedding_model(),
    vector_store=get_vector_store(),
  )


def get_reranker() -> AbstractReranker | None:
  global _reranker, _reranker_initialized
  if not _reranker_initialized:
    if settings.reranker_enabled:
      _reranker = BgeReranker(model_name=settings.reranker_model_name)
    _reranker_initialized = True
  return _reranker


def get_search_documents_use_case() -> SearchDocumentsUseCase:
  return SearchDocumentsUseCase(
    embedding_model=get_embedding_model(),
    vector_store=get_vector_store(),
    reranker=get_reranker(),
  )


def get_ask_documents_use_case() -> AskDocumentsUseCase:
  return AskDocumentsUseCase(
    search_use_case=get_search_documents_use_case(),
    llm_model=get_llm_model(),
    prompt_builder=get_ask_prompt_builder(),
  )


def get_list_documents_use_case(
  session: Annotated[Session, Depends(get_db_session)],
) -> ListDocumentsUseCase:
  return ListDocumentsUseCase(
    document_repository=PostgresDocumentRepository(session=session),
  )


def get_get_document_chunks_use_case(
  session: Annotated[Session, Depends(get_db_session)],
) -> GetDocumentChunksUseCase:
  return GetDocumentChunksUseCase(
    document_repository=PostgresDocumentRepository(session=session),
  )


def get_delete_document_use_case(
  session: Annotated[Session, Depends(get_db_session)],
) -> DeleteDocumentUseCase:
  return DeleteDocumentUseCase(
    document_repository=PostgresDocumentRepository(session=session),
    vector_store=get_vector_store(),
  )


def get_conversation_repository(
  session: Annotated[Session, Depends(get_db_session)],
) -> AbstractConversationRepository:
  return PostgresConversationRepository(session=session)


def _get_langgraph_chat_model() -> BaseChatModel:
  if settings.llm_provider == "ollama":
    return ChatOllama(
      base_url=settings.ollama_base_url,
      model=settings.ollama_chat_model,
      temperature=settings.llm_temperature,
      reasoning=bool(settings.ollama_think),
    )
  return ChatGoogleGenerativeAI(
    model=settings.gemini_chat_model,
    google_api_key=settings.gemini_api_key,
    temperature=settings.llm_temperature,
  )


def get_agent_ask_use_case(
  session: Annotated[Session, Depends(get_db_session)],
) -> AgentAskUseCase:
  document_repository = PostgresDocumentRepository(session=session)
  tools = build_langgraph_tools(
    list_use_case=ListDocumentsUseCase(document_repository=document_repository),
    search_use_case=get_search_documents_use_case(),
    get_chunks_use_case=GetDocumentChunksUseCase(
      document_repository=document_repository
    ),
    max_output_chars=settings.agent_tool_output_chars,
  )
  runner = LangGraphAgentRunner(
    llm=_get_langgraph_chat_model(),
    tools=tools,
    system_instruction=AGENT_SYSTEM_INSTRUCTION,
  )
  return AgentAskUseCase(
    agent_runner=runner,
    conversation_repository=PostgresConversationRepository(session=session),
    history_limit=settings.agent_history_limit,
  )
