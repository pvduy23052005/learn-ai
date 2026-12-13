from enum import Enum
from typing import ClassVar

from pydantic import BaseModel

from app.presentation.document_schema import SearchResultItemResponse


class AskStreamEventName(str, Enum):
  SOURCES = "sources"
  TOKEN = "token"
  DONE = "done"
  ERROR = "error"


class _AskStreamEvent(BaseModel):
  event: ClassVar[AskStreamEventName]

  def to_sse(self) -> str:
    return f"event: {self.event.value}\ndata: {self.model_dump_json()}\n\n"


class AskStreamSourcesEvent(_AskStreamEvent):
  event: ClassVar[AskStreamEventName] = AskStreamEventName.SOURCES
  question: str
  sources: list[SearchResultItemResponse]


class AskStreamTokenEvent(_AskStreamEvent):
  event: ClassVar[AskStreamEventName] = AskStreamEventName.TOKEN
  text: str


class AskStreamDoneEvent(_AskStreamEvent):
  event: ClassVar[AskStreamEventName] = AskStreamEventName.DONE
  answer: str


class AskStreamErrorEvent(_AskStreamEvent):
  event: ClassVar[AskStreamEventName] = AskStreamEventName.ERROR
  error: str
  message: str
