from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile

from app.application.use_cases.ask_documents_use_case import (
  AskDocumentsInput,
  AskDocumentsOutput,
  AskDocumentsUseCase,
)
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
from app.application.use_cases.search_documents_use_case import (
  SearchDocumentsInput,
  SearchDocumentsOutput,
  SearchDocumentsUseCase,
)
from app.domain.document import DocumentChunk
from app.infra.dependencies import (
  get_ask_documents_use_case,
  get_chunk_text_use_case,
  get_extract_and_clean_use_case,
  get_save_document_and_vectors_use_case,
  get_search_documents_use_case,
)
from app.presentation.document_schema import (
  AskDocumentsRequest,
  AskDocumentsResponse,
  DocumentResponse,
  SearchDocumentsRequest,
  SearchDocumentsResponse,
)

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


@router.post("/search", response_model=SearchDocumentsResponse, status_code=200)
def search_documents(
  body: SearchDocumentsRequest,
  search_use_case: Annotated[
    SearchDocumentsUseCase, Depends(get_search_documents_use_case)
  ],
):
  search_input: SearchDocumentsInput = SearchDocumentsInput(
    query=body.query,
    limit=body.limit,
    doc_id=body.doc_id,
    min_score=body.min_score,
  )
  search_output: SearchDocumentsOutput = search_use_case.execute(search_input)

  return {
    "query": search_output.query,
    "total_results": search_output.total_results,
    "results": search_output.results,
  }


@router.post("/ask", response_model=AskDocumentsResponse, status_code=200)
def ask_documents(
  body: AskDocumentsRequest,
  ask_use_case: Annotated[
    AskDocumentsUseCase, Depends(get_ask_documents_use_case)
  ],
):
  ask_input: AskDocumentsInput = AskDocumentsInput(
    question=body.question,
    limit=body.limit,
    doc_id=body.doc_id,
    min_score=body.min_score,
  )
  ask_output: AskDocumentsOutput = ask_use_case.execute(ask_input)

  return {
    "question": ask_output.question,
    "answer": ask_output.answer,
    "sources": ask_output.sources,
  }
