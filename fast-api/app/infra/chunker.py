import re

from langchain_text_splitters import (
  MarkdownHeaderTextSplitter,
  RecursiveCharacterTextSplitter,
)

from app.application.abstractions.document_abstractions import (
  AbstractTextChunker,
  TextSplitPiece,
)

_TRAILING_HEADING_PATTERN = re.compile(
  r"^(?:#{1,6}\s+.+|(?:[●○\-\*]|\d+(?:\.\d+)*\.?)\s+.*:|.{1,120}:)$"
)


class LangChainTextChunker(AbstractTextChunker):
  def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 150):
    self._header_splitter = MarkdownHeaderTextSplitter(
      headers_to_split_on=[
        ("#", "h1"),
        ("##", "h2"),
        ("###", "h3"),
      ],
      strip_headers=False,
    )
    self._text_splitter = RecursiveCharacterTextSplitter(
      chunk_size=chunk_size,
      chunk_overlap=chunk_overlap,
      separators=["\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ", ""],
    )

  def split(self, content: str) -> list[TextSplitPiece]:
    header_docs = self._header_splitter.split_text(content)
    split_docs = self._text_splitter.split_documents(header_docs)

    pieces: list[TextSplitPiece] = []
    for doc in split_docs:
      header_parts = [
        doc.metadata[key]
        for key in ("h1", "h2", "h3")
        if doc.metadata.get(key)
      ]
      cleaned_piece = "\n".join(
        line.rstrip() for line in doc.page_content.splitlines()
      ).strip()
      pieces.append(
        TextSplitPiece(
          content=cleaned_piece,
          header=" > ".join(header_parts),
        )
      )

    return self._fix_hanging_headings(pieces)

  def _fix_hanging_headings(
    self, pieces: list[TextSplitPiece]
  ) -> list[TextSplitPiece]:
    if len(pieces) <= 1:
      return pieces

    mutable = [
      TextSplitPiece(content=piece.content, header=piece.header)
      for piece in pieces
    ]
    index = 0
    while index < len(mutable) - 1:
      lines = mutable[index].content.splitlines()
      if not lines:
        index += 1
        continue

      last_line = lines[-1].strip()
      if _TRAILING_HEADING_PATTERN.match(last_line):
        remaining = "\n".join(lines[:-1]).strip()
        next_content = f"{last_line}\n{mutable[index + 1].content}".strip()
        mutable[index + 1] = TextSplitPiece(
          content=next_content,
          header=mutable[index + 1].header or mutable[index].header,
        )
        if remaining:
          mutable[index] = TextSplitPiece(
            content=remaining,
            header=mutable[index].header,
          )
        else:
          mutable.pop(index)
          continue

      index += 1

    return [piece for piece in mutable if piece.content.strip()]
