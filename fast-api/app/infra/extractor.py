import io
from pathlib import Path

from markitdown import MarkItDown, UnsupportedFormatException

from app.application.abstractions.document_abstractions import (
  AbstractFileExtractor,
)
from app.domain.exceptions import BadRequestError


class MarkItDownExtractor(AbstractFileExtractor):
  def __init__(self):
    self._converter = MarkItDown()

  def extract(self, filename: str, raw_bytes: bytes) -> str:
    extension = Path(filename).suffix.lower() or None
    stream = io.BytesIO(raw_bytes)
    try:
      result = self._converter.convert_stream(
        stream,
        file_extension=extension,
      )
    except UnsupportedFormatException as error:
      raise BadRequestError(
        f"Định dạng file '{extension or 'không rõ'}' chưa được hỗ trợ"
      ) from error
    except Exception as error:
      raise BadRequestError(
        f"Không thể đọc nội dung file '{filename}'"
      ) from error

    return result.text_content or ""
