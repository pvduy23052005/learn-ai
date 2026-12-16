from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.infra.configs.settings import settings


class Base(DeclarativeBase):
  pass


def create_postgres_engine() -> Engine:
  return create_engine(
    settings.database_url,
    pool_pre_ping=True,
  )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
  return sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
  )


def check_postgres_connection(engine: Engine) -> bool:
  with engine.connect() as connection:
    connection.execute(text("SELECT 1"))
  return True


def init_postgres_tables(engine: Engine) -> None:
  import app.infra.database.models.conversation_model
  import app.infra.database.models.document_chunk_model
  import app.infra.database.models.document_model  # noqa: F401

  Base.metadata.create_all(bind=engine)
