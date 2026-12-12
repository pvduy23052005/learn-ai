from pathlib import Path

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

  qdrant_url: str = "http://localhost:6333"
  qdrant_api_key: str = ""
  qdrant_collection: str = "documents"

  database_url: str = (
    "postgresql+psycopg://postgres:postgres@localhost:5432/fastapi_db"
  )

  gemini_api_key: str = ""
  gemini_embedding_model: str = "gemini-embedding-001"
  gemini_embedding_dimension: int = 768
  gemini_chat_model: str = "gemini-3.5-flash-lite"


settings = Settings()
