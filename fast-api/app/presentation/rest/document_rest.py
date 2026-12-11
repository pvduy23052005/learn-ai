from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile

from app.application.use_cases.chunk_text_use_case import ChunkTextUseCase
from app.application.use_cases.extract_clean_use_case import (
  ExtractAndCleanUseCase,
  ExtractedDocumentOutput,
  UploadedFileInput,
)
from app.application.use_cases.save_document_and_vectors_use_case import (
  SaveDocumentAndVectorsOutput,
  SaveDocumentAndVectorsUseCase,
)
from app.domain.document import DocumentChunk
from app.infra.dependencies import (
  get_chunk_text_use_case,
  get_extract_and_clean_use_case,
  get_save_document_and_vectors_use_case,
)
from app.presentation.document_schema import DocumentResponse

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentResponse, status_code=201)
async def upload_document(
  file: Annotated[UploadFile, File(...)],
  extract_use_case: Annotated[
    ExtractAndCleanUseCase, Depends(get_extract_and_clean_use_case)
  ],
  chunk_use_case: Annotated[
    ChunkTextUseCase, Depends(get_chunk_text_use_case)
  ],
  save_use_case: Annotated[
    SaveDocumentAndVectorsUseCase,
    Depends(get_save_document_and_vectors_use_case),
  ],
):
  file_input: UploadedFileInput = UploadedFileInput(
    filename=file.filename or "",
    content_type=file.content_type,
    raw_bytes=await file.read(),
  )
  extracted: ExtractedDocumentOutput = extract_use_case.execute(file_input)
  chunks: list[DocumentChunk] = chunk_use_case.execute(extracted)
  saved: SaveDocumentAndVectorsOutput = save_use_case.execute(extracted, chunks)

  return {
    "id": saved.document.id,
    "filename": saved.document.filename,
    "content_type": saved.document.content_type,
    "size": saved.document.size,
    "version": saved.document.version,
    "total_chunks": saved.total_chunks,
    "new_chunks_count": saved.new_chunks_count,
    "skipped_chunks_count": saved.skipped_chunks_count,
    "embedded_chunks_count": saved.embedded_chunks_count,
    "saved_vectors_count": saved.saved_vectors_count,
    "vector_size": saved.vector_size,
    "chunks": saved.document.chunks,
  }
