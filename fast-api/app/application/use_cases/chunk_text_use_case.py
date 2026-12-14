import hashlib
import re

from app.application.abstractions.text_chunker import (
  AbstractTextChunker,
  TextSplitPiece,
)
from app.application.use_cases.extract_clean_use_case import (
  ExtractedDocumentOutput,
)
from app.domain.document import ChunkMetadata, DocumentChunk

_MAX_TITLE_CHARS: int = 120
_TOPIC_LINE_PATTERN = re.compile(r"^(?:Đề tài|ĐỀ TÀI)\s*:\s*\S.*$")


def _extract_document_title(content: str) -> str:
  checked = 0
  for raw_line in content.splitlines():
    line = raw_line.strip()
    if not line:
      continue
    checked += 1
    if line.startswith("# "):
      return line[2:].strip()[:_MAX_TITLE_CHARS]
    if _TOPIC_LINE_PATTERN.match(line):
      return line[:_MAX_TITLE_CHARS]
    if checked >= 15:
      break
  return ""


class ChunkTextUseCase:
  def __init__(self, chunker: AbstractTextChunker):
    self.chunker = chunker

  def execute(self, extracted: ExtractedDocumentOutput) -> list[DocumentChunk]:
    doc_title: str = _extract_document_title(extracted.content)
    pieces: list[TextSplitPiece] = self.chunker.split(extracted.content)
    chunks: list[DocumentChunk] = []

    for piece in pieces:
      pure_text: str = piece.content.strip()
      if not pure_text:
        continue

      context_parts: list[str] = [extracted.filename]
      if doc_title and doc_title not in piece.header:
        context_parts.append(doc_title)
      if piece.header:
        context_parts.append(piece.header)

      context: str = " | ".join(context_parts)
      chunk_content: str = f"[{context}]\n{pure_text}"
      content_hash: str = hashlib.sha256(chunk_content.encode("utf-8")).hexdigest()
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
