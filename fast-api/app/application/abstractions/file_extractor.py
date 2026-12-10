from abc import ABC, abstractmethod


class AbstractFileExtractor(ABC):
  @abstractmethod
  def extract(self, filename: str, raw_bytes: bytes) -> str:
    pass
