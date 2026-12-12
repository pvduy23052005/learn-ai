from abc import ABC, abstractmethod

class AbstractLLMModel(ABC):
  @abstractmethod
  def generate_answer(
    self,
    system_instruction: str,
    prompt: str,
  ) -> str:
    pass
