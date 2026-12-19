import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from qdrant_client.http.exceptions import (
  ResponseHandlingException,
  UnexpectedResponse,
)
from sqlalchemy.exc import SQLAlchemyError

from app.infra.configs.postgres import (
  check_postgres_connection,
  init_postgres_tables,
)
from app.infra.configs.qdrant import check_qdrant_connection
from app.infra.configs.settings import settings
from app.infra.dependencies import (
  get_postgres_engine,
  get_qdrant_client,
  get_vector_store,
)
from app.presentation.exception_handlers import register_exception_handlers
from app.presentation.rest.agent_rest import router as agent_router
from app.presentation.rest.document_rest import router as document_router

logging.basicConfig(
  level=logging.INFO,
  format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("app.http")


@asynccontextmanager
async def lifespan(application: FastAPI):
  qdrant_client = get_qdrant_client()
  postgres_engine = get_postgres_engine()
  try:
    check_qdrant_connection(qdrant_client)
    get_vector_store().ensure_collection(settings.gemini_embedding_dimension)
    logger.info(
      "Qdrant connected: %s (collection=%s)",
      settings.qdrant_url,
      settings.qdrant_collection,
    )
  except (UnexpectedResponse, ResponseHandlingException, OSError) as error:
    logger.error(
      "Qdrant connection failed (%s): %s",
      settings.qdrant_url,
      error,
    )
  try:
    check_postgres_connection(postgres_engine)
    init_postgres_tables(postgres_engine)
    logger.info("Postgres connected")
  except (SQLAlchemyError, OSError) as error:
    logger.error("Postgres connection failed: %s", error)
  yield
  qdrant_client.close()
  postgres_engine.dispose()


app = FastAPI(
  title=settings.app_name,
  debug=settings.debug,
  lifespan=lifespan,
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
  start_time = time.perf_counter()
  response = await call_next(request)
  duration_ms = (time.perf_counter() - start_time) * 1000
  logger.info(
    "%s %s -> %s (%.2f ms)",
    request.method,
    request.url.path,
    response.status_code,
    duration_ms,
  )
  return response


app.add_middleware(
  CORSMiddleware,
  allow_origins=settings.cors_origins,
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)


register_exception_handlers(app)
app.include_router(document_router)
app.include_router(agent_router)


@app.get("/health", tags=["Health"])
def health_check():
  return {"status": "ok", "app": settings.app_name}


def dev():
  import uvicorn

  uvicorn.run(
    "app.main:app",
    host=settings.host,
    port=settings.port,
    reload=True,
  )


def start():
  import uvicorn

  uvicorn.run(
    "app.main:app",
    host="0.0.0.0",
    port=settings.port,
  )
