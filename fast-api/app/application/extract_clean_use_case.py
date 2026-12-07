import re
import unicodedata
from dataclasses import dataclass

from app.domain.document import AbstractFileExtractor
from app.domain.exceptions import BadRequestError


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

    extracted_text = self.file_extractor.extract(
      filename, file_input.raw_bytes
    )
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
    lines = [line.rstrip() for line in normalized.split("\n")]
    joined = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", joined).strip()
