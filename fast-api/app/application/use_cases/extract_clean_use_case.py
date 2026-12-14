import re
import unicodedata
from dataclasses import dataclass

from app.application.abstractions.file_extractor import (
  AbstractFileExtractor,
)
from app.domain.exceptions import BadRequestError

_NEXT_BLOCK_PATTERN = re.compile(
  r"^(?:#|●|○|[\-\*]|\||\d+\.|(?:CHƯƠNG|Chương|PHẦN|Phần)\s+\d+|(?:Đề tài|ĐỀ TÀI)\s*:)"
)
_TOPIC_HEADING_PATTERN = re.compile(r"^(?:Đề tài|ĐỀ TÀI)\s*:\s*\S.*$")
_CHAPTER_HEADING_PATTERN = re.compile(
  r"^(?:CHƯƠNG|Chương|PHẦN|Phần)\s+\d+(?:\s*[:.\-]\s*.*)?$"
)
_H3_NUMBERED_PATTERN = re.compile(r"^\d+\.\d+\.\d+\.?\s+\S.*$")
_H2_NUMBERED_PATTERN = re.compile(r"^\d+\.\d+\.?\s+\S.*$")
_MAX_HEADING_LENGTH: int = 120


@dataclass(frozen=True)
class UploadedFileInput:
  filename: str
  content_type: str | None
  raw_bytes: bytes


@dataclass(frozen=True)
class ExtractedDocumentOutput:
  filename: str
  content_type: str | None
  size: int
  content: str


class ExtractAndCleanUseCase:
  def __init__(self, file_extractor: AbstractFileExtractor):
    self.file_extractor = file_extractor

  def execute(self, file_input: UploadedFileInput) -> ExtractedDocumentOutput:
    filename = file_input.filename.strip()
    if not filename:
      raise BadRequestError("Tên file không hợp lệ")

    if not file_input.raw_bytes:
      raise BadRequestError("File không được để trống")

    extracted_text = self.file_extractor.extract(filename, file_input.raw_bytes)
    cleaned_content = self._clean_text(extracted_text)

    if not cleaned_content:
      raise BadRequestError(
        "Không trích xuất được nội dung từ file (có thể file rỗng hoặc PDF dạng ảnh scan)"
      )

    return ExtractedDocumentOutput(
      filename=filename,
      content_type=file_input.content_type,
      size=len(file_input.raw_bytes),
      content=cleaned_content,
    )

  def _clean_text(self, text: str) -> str:
    normalized = unicodedata.normalize("NFC", text)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"-\n(?=[a-zA-ZÀ-ỹ])", "", normalized)
    normalized = re.sub(r"[^\S\n]+", " ", normalized)
    normalized = re.sub(r" +\n", "\n", normalized)
    normalized = re.sub(r"\n +", "\n", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    promoted = self._promote_plain_headings(normalized)
    joined = self._join_soft_line_breaks(promoted)
    return re.sub(r" {2,}", " ", joined).strip()

  def _join_soft_line_breaks(self, text: str) -> str:
    lines = text.split("\n")
    result: list[str] = []

    for line in lines:
      stripped = line.strip()
      if not stripped:
        result.append("")
        continue

      if (
        result
        and result[-1]
        and not result[-1].startswith(("#", "|"))
        and not result[-1].endswith((".", "?", "!", ":"))
        and not _NEXT_BLOCK_PATTERN.match(stripped)
      ):
        result[-1] = f"{result[-1]} {stripped}"
      else:
        result.append(stripped)

    return "\n".join(result)

  def _promote_plain_headings(self, text: str) -> str:
    promoted: list[str] = []
    for line in text.split("\n"):
      stripped = line.strip()
      if (
        not stripped
        or len(stripped) > _MAX_HEADING_LENGTH
        or stripped.startswith(("#", "●", "○", "-", "*", "|"))
      ):
        promoted.append(line)
        continue

      if _TOPIC_HEADING_PATTERN.match(stripped) or _CHAPTER_HEADING_PATTERN.match(
        stripped
      ):
        promoted.append(f"# {stripped}")
      elif _H3_NUMBERED_PATTERN.match(stripped) and not stripped.endswith("."):
        promoted.append(f"### {stripped}")
      elif _H2_NUMBERED_PATTERN.match(stripped) and not stripped.endswith("."):
        promoted.append(f"## {stripped}")
      else:
        promoted.append(line)

    return "\n".join(promoted)
