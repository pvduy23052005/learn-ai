import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.domain.exceptions import AppError
from app.infra.config import settings
from app.presentation.rest.product_rest import router as product_router

logging.basicConfig(
  level=logging.INFO,
  format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("app.http")

app = FastAPI(title=settings.app_name, debug=settings.debug)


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


# Register CORSMiddleware last so it wraps all responses including errors
app.add_middleware(
  CORSMiddleware,
  allow_origins=["*"],
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
  return JSONResponse(
    status_code=exc.status_code,
    content={
      "success": False,
      "error": exc.__class__.__name__,
      "message": exc.message,
      "path": request.url.path,
    },
  )


app.include_router(product_router)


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
