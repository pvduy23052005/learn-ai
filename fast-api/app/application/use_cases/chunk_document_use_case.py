import hashlib

from app.application.abstractions.document_abstractions import AbstractTextChunker
from app.application.use_cases.extract_clean_use_case import (
  ExtractedDocumentOutput,
)
from app.domain.document import ChunkMetadata, DocumentChunk


class ChunkDocumentUseCase:
  def __init__(self, chunker: AbstractTextChunker):
    self.chunker = chunker

  def execute(self, extracted: ExtractedDocumentOutput) -> list[DocumentChunk]:
    pieces = self.chunker.split(extracted.content)

    chunks: list[DocumentChunk] = []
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
      chunks.append(
        DocumentChunk(
          chunk_index=len(chunks),
          content=chunk_content,
          content_hash=content_hash,
          token_count=token_count,
          metadata=ChunkMetadata(
            doc_id=None,
            filename=extracted.filename,
            section=piece.header,
          ),
        )
      )

    return chunks
