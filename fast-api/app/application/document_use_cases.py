from dataclasses import dataclass

from app.domain.document import AbstractDocumentRepository, Document
from app.domain.exceptions import BadRequestError


@dataclass(frozen=True)
class UploadedFileInput:
  filename: str
  content_type: str | None
  raw_bytes: bytes


class UploadDocumentUseCase:
  def __init__(self, document_repo: AbstractDocumentRepository):
    self.document_repo = document_repo

  def execute(self, file_input: UploadedFileInput) -> Document:
    filename = file_input.filename.strip()
    if not filename:
      raise BadRequestError("Tên file không hợp lệ")

    if not file_input.raw_bytes:
      raise BadRequestError("File không được để trống")

    try:
      content = file_input.raw_bytes.decode("utf-8").strip()
    except UnicodeDecodeError as error:
      raise BadRequestError(
        "File phải là dạng text UTF-8 (.txt, .md, .csv)"
      ) from error

    if not content:
      raise BadRequestError("Nội dung file không được để trống")

    if self.document_repo.get_by_filename(filename):
      raise BadRequestError(f"File '{filename}' đã tồn tại")

    document = Document(
      id=None,
      filename=filename,
      content_type=file_input.content_type,
      size=len(file_input.raw_bytes),
      content=content,
    )
    return self.document_repo.save(document)
