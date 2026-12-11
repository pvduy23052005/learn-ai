import hashlib

from app.application.abstractions.text_chunker import (
  AbstractTextChunker,
  TextSplitPiece,
)
from app.application.use_cases.extract_clean_use_case import (
  ExtractedDocumentOutput,
)
from app.domain.document import ChunkMetadata, DocumentChunk


class ChunkTextUseCase:

  def __init__(self, chunker: AbstractTextChunker):
    self.chunker = chunker

  def execute(self, extracted: ExtractedDocumentOutput) -> list[DocumentChunk]:
    pieces: list[TextSplitPiece] = self.chunker.split(extracted.content)
    chunks: list[DocumentChunk] = []

    for piece in pieces:
      pure_text: str = piece.content.strip()
      if not pure_text:
        continue

      context: str = (
        f"{extracted.filename} | {piece.header}"
        if piece.header
        else extracted.filename
      )
      chunk_content: str = f"[{context}]\n{pure_text}"
      content_hash: str = hashlib.sha256(
        chunk_content.encode("utf-8")
      ).hexdigest()
      token_count: int = max(1, len(chunk_content) // 4)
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
