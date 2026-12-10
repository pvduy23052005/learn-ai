import hashlib

from app.application.abstractions.document_repository import (
  AbstractDocumentRepository,
)
from app.application.abstractions.text_chunker import AbstractTextChunker
from app.application.use_cases.extract_clean_use_case import (
  ExtractedDocumentOutput,
)
from app.domain.document import (
  ChunkMetadata,
  ChunkResult,
  DocumentChunk,
)


class ChunkDocumentUseCase:
  def __init__(
    self,
    chunker: AbstractTextChunker,
    document_repo: AbstractDocumentRepository,
  ):
    self.chunker = chunker
    self.document_repo = document_repo

  def execute(self, extracted: ExtractedDocumentOutput) -> ChunkResult:
    pieces = self.chunker.split(extracted.content)
    existing_hashes = self.document_repo.get_chunk_hashes(extracted.filename)

    all_chunks: list[DocumentChunk] = []
    new_chunks: list[DocumentChunk] = []
    skipped_chunks: list[DocumentChunk] = []

    for piece in pieces:
      pure_text = piece.content.strip()
      if not pure_text:
        continue

      content_hash = hashlib.sha256(pure_text.encode("utf-8")).hexdigest()
      context = (
        f"{extracted.filename} | {piece.header}"
        if piece.header
        else extracted.filename
      )
      chunk_content = f"[{context}]\n{pure_text}"
      token_count = max(1, len(chunk_content) // 4)
      chunk = DocumentChunk(
        chunk_index=len(all_chunks),
        content=chunk_content,
        content_hash=content_hash,
        token_count=token_count,
        metadata=ChunkMetadata(
          doc_id=None,
          filename=extracted.filename,
          section=piece.header,
        ),
      )
      all_chunks.append(chunk)

      if content_hash in existing_hashes:
        skipped_chunks.append(chunk)
      else:
        new_chunks.append(chunk)

    return ChunkResult(
      all_chunks=all_chunks,
      new_chunks=new_chunks,
      skipped_chunks=skipped_chunks,
    )
