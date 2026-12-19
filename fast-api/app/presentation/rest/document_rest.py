import logging
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, File, Path, Query, UploadFile
from fastapi.responses import StreamingResponse

from app.application.use_cases.ask_documents_use_case import (
  AskDocumentsInput,
  AskDocumentsUseCase,
  AskStreamSession,
)
from app.application.use_cases.chunk_text_use_case import ChunkTextUseCase
from app.application.use_cases.delete_document_use_case import (
  DeleteDocumentOutput,
  DeleteDocumentUseCase,
)
from app.application.use_cases.extract_clean_use_case import (
  ExtractAndCleanUseCase,
  ExtractedDocumentOutput,
  UploadedFileInput,
)
from app.application.use_cases.get_document_chunks_use_case import (
  GetDocumentChunksInput,
  GetDocumentChunksUseCase,
)
from app.application.use_cases.list_documents_use_case import (
  ListDocumentsInput,
  ListDocumentsOutput,
  ListDocumentsUseCase,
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
from app.domain.document import DocumentChunk, DocumentChunkSlice
from app.infra.dependencies import (
  get_ask_documents_use_case,
  get_chunk_text_use_case,
  get_delete_document_use_case,
  get_extract_and_clean_use_case,
  get_get_document_chunks_use_case,
  get_list_documents_use_case,
  get_save_document_and_vectors_use_case,
  get_search_documents_use_case,
)
from app.presentation.document_schema import (
  AskDocumentsRequest,
  DeleteDocumentResponse,
  DocumentDetailResponse,
  DocumentListResponse,
  DocumentResponse,
  SearchDocumentsRequest,
  SearchDocumentsResponse,
  SearchResultItemResponse,
)
from app.presentation.rest.document_type import (
  AskStreamDoneEvent,
  AskStreamErrorEvent,
  AskStreamSourcesEvent,
  AskStreamTokenEvent,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentResponse, status_code=201)
async def upload_document(
  file: Annotated[UploadFile, File(...)],
  extract_use_case: Annotated[
    ExtractAndCleanUseCase, Depends(get_extract_and_clean_use_case)
  ],
  chunk_use_case: Annotated[ChunkTextUseCase, Depends(get_chunk_text_use_case)],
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


@router.post("/ask/stream", status_code=200)
def ask_documents_stream(
  body: AskDocumentsRequest,
  ask_use_case: Annotated[AskDocumentsUseCase, Depends(get_ask_documents_use_case)],
) -> StreamingResponse:
  session: AskStreamSession = ask_use_case.prepare_stream(
    AskDocumentsInput(**body.model_dump())
  )

  def event_stream() -> Iterator[str]:
    yield AskStreamSourcesEvent(
      question=session.question,
      sources=[
        SearchResultItemResponse.model_validate(item) for item in session.sources
      ],
    ).to_sse()

    tokens: list[str] = []
    try:
      for token in session.tokens:
        tokens.append(token)
        yield AskStreamTokenEvent(text=token).to_sse()

      yield AskStreamDoneEvent(answer="".join(tokens).strip()).to_sse()
    except Exception:
      logger.exception("Error while streaming answer for /documents/ask/stream")
      yield AskStreamErrorEvent(
        error="InternalServerError",
        message="Lỗi khi tạo câu trả lời, vui lòng thử lại sau",
      ).to_sse()

  return StreamingResponse(
    event_stream(),
    media_type="text/event-stream",
    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
  )


@router.get("", response_model=DocumentListResponse, status_code=200)
def list_documents(
  list_use_case: Annotated[ListDocumentsUseCase, Depends(get_list_documents_use_case)],
  limit: Annotated[int, Query(ge=1, le=100)] = 20,
  offset: Annotated[int, Query(ge=0)] = 0,
):
  list_input: ListDocumentsInput = ListDocumentsInput(
    limit=limit,
    offset=offset,
  )
  output: ListDocumentsOutput = list_use_case.execute(list_input)
  return output


@router.get("/{doc_id}", response_model=DocumentDetailResponse, status_code=200)
def get_document(
  doc_id: Annotated[int, Path(ge=1)],
  get_chunks_use_case: Annotated[
    GetDocumentChunksUseCase, Depends(get_get_document_chunks_use_case)
  ],
  start_chunk: Annotated[int, Query(ge=0)] = 0,
  limit: Annotated[int, Query(ge=1, le=50)] = 10,
):
  chunk_slice: DocumentChunkSlice = get_chunks_use_case.execute(
    GetDocumentChunksInput(
      doc_id=doc_id,
      start_chunk=start_chunk,
      limit=limit,
    )
  )
  doc = chunk_slice.document
  return {
    "id": doc.id,
    "filename": doc.filename,
    "content_type": doc.content_type,
    "size": doc.size,
    "version": doc.version,
    "total_chunks": doc.total_chunks,
    "created_at": doc.created_at,
    "updated_at": doc.updated_at,
    "chunks": chunk_slice.chunks,
  }


@router.delete("/{doc_id}", response_model=DeleteDocumentResponse, status_code=200)
def delete_document(
  doc_id: Annotated[int, Path(ge=1)],
  delete_use_case: Annotated[
    DeleteDocumentUseCase, Depends(get_delete_document_use_case)
  ],
):
  output: DeleteDocumentOutput = delete_use_case.execute(doc_id)
  return output
