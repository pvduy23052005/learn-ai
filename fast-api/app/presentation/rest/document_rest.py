from typing import Annotated
from fastapi import APIRouter, Depends, File, UploadFile
from app.application.document_use_cases import (
  UploadDocumentUseCase,
  UploadedFileInput,
)
from app.infra.dependencies import get_upload_document_use_case
from app.presentation.document_schema import DocumentResponse

router = APIRouter(prefix="/documents", tags=["Documents"])

@router.post("/upload", response_model=DocumentResponse, status_code=201)
async def upload_document(
  file: Annotated[UploadFile, File(...)],
  use_case: Annotated[
    UploadDocumentUseCase, Depends(get_upload_document_use_case)
  ],
):
  print(file.filename)
  file_input = UploadedFileInput(
    filename=file.filename or "",
    content_type=file.content_type,
    raw_bytes=await file.read(),
  )
  return use_case.execute(file_input)
