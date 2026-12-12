from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.application.abstractions.vector_store import VectorSearchResult


@dataclass(frozen=True)
class BuiltAskPrompt:
  system_instruction: str
  user_prompt: str


class AbstractAskPromptBuilder(ABC):
  @abstractmethod
  def build(
    self,
    question: str,
    sources: list[VectorSearchResult],
  ) -> BuiltAskPrompt:
    pass
