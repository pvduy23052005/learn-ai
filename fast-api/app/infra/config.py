from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
  model_config = SettingsConfigDict(
    env_file=".env",
    env_file_encoding="utf-8",
    extra="ignore",
  )

  app_name: str = "Product Service API"
  debug: bool = True
  host: str = "127.0.0.1"
  port: int = 8000


settings = Settings()
