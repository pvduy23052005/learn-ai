from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class TextSplitPiece:
  content: str
  header: str = ""


class AbstractTextChunker(ABC):
  @abstractmethod
  def split(self, content: str) -> list[TextSplitPiece]:
    pass
