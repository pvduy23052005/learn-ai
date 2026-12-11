from typing import Annotated
from fastapi import APIRouter, Depends, File, UploadFile
from app.application.use_cases.chunk_document_use_case import (
  ChunkDocumentUseCase,
)
from app.application.use_cases.embed_chunks_use_case import EmbedChunksUseCase
from app.application.use_cases.extract_clean_use_case import (
  ExtractAndCleanUseCase,
  UploadedFileInput,
)
from app.application.use_cases.save_document_use_case import SaveDocumentUseCase
from app.application.use_cases.save_vectors_use_case import SaveVectorsUseCase
from app.infra.dependencies import (
  get_chunk_document_use_case,
  get_embed_chunks_use_case,
  get_extract_and_clean_use_case,
  get_save_document_use_case,
  get_save_vectors_use_case,
)
from app.presentation.document_schema import DocumentResponse

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentResponse, status_code=201)
async def upload_document(
  file: Annotated[UploadFile, File(...)],
  extract_uc: Annotated[
    ExtractAndCleanUseCase, Depends(get_extract_and_clean_use_case)
  ],
  chunk_uc: Annotated[
    ChunkDocumentUseCase, Depends(get_chunk_document_use_case)
  ],
  save_uc: Annotated[
    SaveDocumentUseCase, Depends(get_save_document_use_case)
  ],
  embed_uc: Annotated[
    EmbedChunksUseCase, Depends(get_embed_chunks_use_case)
  ],
  save_vectors_uc: Annotated[
    SaveVectorsUseCase, Depends(get_save_vectors_use_case)
  ],
):
  file_input = UploadedFileInput(
    filename=file.filename or "",
    content_type=file.content_type,
    raw_bytes=await file.read(),
  )
  extracted = extract_uc.execute(file_input)

  chunk_result = chunk_uc.execute(extracted)

  document = save_uc.execute(extracted, chunk_result.all_chunks)

  new_hashes = {chunk.content_hash for chunk in chunk_result.new_chunks}
  chunks_to_embed = [
    chunk for chunk in document.chunks if chunk.content_hash in new_hashes
  ]
  embedded = embed_uc.execute(chunks_to_embed)

  saved_vectors_count = save_vectors_uc.execute(embedded)

  return {
    "id": document.id,
    "filename": document.filename,
    "content_type": document.content_type,
    "size": document.size,
    "version": document.version,
    "total_chunks": chunk_result.total_chunks,
    "new_chunks_count": len(chunk_result.new_chunks),
    "skipped_chunks_count": len(chunk_result.skipped_chunks),
    "embedded_chunks_count": len(embedded.vectors),
    "saved_vectors_count": saved_vectors_count,
    "vector_size": embedded.vector_size,
    "chunks": document.chunks,
  }
