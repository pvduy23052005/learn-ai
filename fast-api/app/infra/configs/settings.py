from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
  model_config = SettingsConfigDict(
    env_file=_ENV_FILE,
    env_file_encoding="utf-8",
    extra="ignore",
  )

  app_name: str = "Product Service API"
  debug: bool = True
  host: str = "127.0.0.1"
  port: int = 8000
  cors_origins: list[str] = ["*"]

  qdrant_url: str = "http://localhost:6333"
  qdrant_api_key: str = ""
  qdrant_collection: str = "documents"

  database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/fastapi_db"

  gemini_api_key: str = ""
  gemini_embedding_model: str = "gemini-embedding-001"
  gemini_embedding_dimension: int = 768
  gemini_chat_model: str = "gemini-3.5-flash-lite"
  reranker_enabled: bool = True
  reranker_model_name: str = "BAAI/bge-reranker-v2-m3"

  llm_provider: Literal["gemini", "ollama"] = "ollama"
  llm_temperature: float = 0.2
  ollama_base_url: str = "http://localhost:11434"
  ollama_chat_model: str = "qwen3:4b"
  ollama_timeout: float = 120.0
  ollama_think: bool | None = False

  agent_history_limit: int = 6
  agent_tool_output_chars: int = 4000


settings = Settings()
