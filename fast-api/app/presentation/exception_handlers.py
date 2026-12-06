import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.domain.exceptions import AppError

logger = logging.getLogger("app.exceptions")

def _error_payload(
  *,
  error: str,
  message: str,
  path: str,
  details: list[dict] | None = None,
) -> dict:
  payload: dict = {
    "success": False,
    "error": error,
    "message": message,
    "path": path,
  }
  if details is not None:
    payload["details"] = details
  return payload


def register_exception_handlers(app: FastAPI) -> None:
  
  @app.exception_handler(AppError)
  async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(
      status_code=exc.status_code,
      content=_error_payload(
        error=exc.__class__.__name__,
        message=exc.message,
        path=request.url.path,
      ),
    )

  @app.exception_handler(RequestValidationError)
  async def validation_error_handler(
    request: Request, exc: RequestValidationError
  ):
    details = [
      {
        "field": ".".join(str(loc) for loc in err["loc"] if loc != "body"),
        "message": err["msg"],
      }
      for err in exc.errors()
    ]
    return JSONResponse(
      status_code=422,
      content=_error_payload(
        error="ValidationError",
        message="Dữ liệu đầu vào không hợp lệ",
        path=request.url.path,
        details=details,
      ),
    )

  @app.exception_handler(StarletteHTTPException)
  async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
  ):
    return JSONResponse(
      status_code=exc.status_code,
      content=_error_payload(
        error="HTTPException",
        message=str(exc.detail),
        path=request.url.path,
      ),
    )

  @app.exception_handler(Exception)
  async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception(
      "Unhandled error on %s %s", request.method, request.url.path
    )
    return JSONResponse(
      status_code=500,
      content=_error_payload(
        error="InternalServerError",
        message="Lỗi hệ thống, vui lòng thử lại sau",
        path=request.url.path,
      ),
    )
