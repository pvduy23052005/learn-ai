from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class TextSplitPiece:
  content: str
  header: str = ""


class AbstractFileExtractor(ABC):
  @abstractmethod
  def extract(self, filename: str, raw_bytes: bytes) -> str:
    pass


class AbstractTextChunker(ABC):
  @abstractmethod
  def split(self, content: str) -> list[TextSplitPiece]:
    pass
