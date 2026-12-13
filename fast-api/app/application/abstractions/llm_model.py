from abc import ABC, abstractmethod
from collections.abc import Iterator


class AbstractLLMModel(ABC):
  @abstractmethod
  def stream_answer(
    self,
    system_instruction: str,
    prompt: str,
  ) -> Iterator[str]:
    pass
