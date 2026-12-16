from abc import ABC, abstractmethod

from app.domain.conversation import ChatMessage, Conversation


class AbstractConversationRepository(ABC):
  @abstractmethod
  def create(self, title: str) -> Conversation:
    pass

  @abstractmethod
  def get_by_id(self, conversation_id: str) -> Conversation | None:
    pass

  @abstractmethod
  def list_conversations(
    self,
    limit: int = 20,
    offset: int = 0,
  ) -> list[Conversation]:
    pass

  @abstractmethod
  def get_recent_messages(
    self,
    conversation_id: str,
    limit: int = 6,
  ) -> list[ChatMessage]:
    pass

  @abstractmethod
  def add_message(
    self,
    conversation_id: str,
    role: str,
    content: str,
  ) -> ChatMessage:
    pass

  @abstractmethod
  def commit(self) -> None:
    pass

  @abstractmethod
  def rollback(self) -> None:
    pass
