from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile

from app.application.extract_clean_use_case import (
  ExtractAndCleanUseCase,
  UploadedFileInput,
)
from app.application.save_document_use_case import SaveDocumentUseCase
from app.infra.dependencies import (
  get_extract_and_clean_use_case,
  get_save_document_use_case,
)
from app.presentation.document_schema import DocumentResponse

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentResponse, status_code=201)
async def upload_document(
  file: Annotated[UploadFile, File(...)],
  extract_uc: Annotated[
    ExtractAndCleanUseCase, Depends(get_extract_and_clean_use_case)
  ],
  save_uc: Annotated[
    SaveDocumentUseCase, Depends(get_save_document_use_case)
  ],
):
  file_input = UploadedFileInput(
    filename=file.filename or "",
    content_type=file.content_type,
    raw_bytes=await file.read(),
  )
  print(file_input.filename)
  extracted = extract_uc.execute(file_input)

  print(extracted)
  return save_uc.execute(extracted)
