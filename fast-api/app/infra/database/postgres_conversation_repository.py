from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.abstractions.conversation_repository import (
  AbstractConversationRepository,
)
from app.domain.conversation import ChatMessage, Conversation
from app.infra.database.models.conversation_model import (
  ConversationModel,
  MessageModel,
)


def _to_conversation(row: ConversationModel) -> Conversation:
  return Conversation(
    id=row.id,
    title=row.title,
    created_at=row.created_at,
    updated_at=row.updated_at,
  )


def _to_message(row: MessageModel) -> ChatMessage:
  return ChatMessage(
    id=row.id,
    conversation_id=row.conversation_id,
    role=row.role,
    content=row.content,
    created_at=row.created_at,
  )


class PostgresConversationRepository(AbstractConversationRepository):
  def __init__(self, session: Session):
    self.session = session

  def create(self, title: str) -> Conversation:
    row = ConversationModel(title=title[:255] or "Cuộc trò chuyện mới")
    self.session.add(row)
    self.session.flush()
    self.session.refresh(row)
    return _to_conversation(row)

  def get_by_id(self, conversation_id: str) -> Conversation | None:
    row = self.session.get(ConversationModel, conversation_id)
    return _to_conversation(row) if row is not None else None

  def list_conversations(
    self,
    limit: int = 20,
    offset: int = 0,
  ) -> list[Conversation]:
    stmt = (
      select(ConversationModel)
      .order_by(ConversationModel.updated_at.desc())
      .offset(offset)
      .limit(limit)
    )
    rows = self.session.scalars(stmt).all()
    return [_to_conversation(row) for row in rows]

  def get_recent_messages(
    self,
    conversation_id: str,
    limit: int = 6,
  ) -> list[ChatMessage]:
    stmt = (
      select(MessageModel)
      .where(MessageModel.conversation_id == conversation_id)
      .order_by(MessageModel.id.desc())
      .limit(limit)
    )
    rows = list(reversed(self.session.scalars(stmt).all()))
    return [_to_message(row) for row in rows]

  def add_message(
    self,
    conversation_id: str,
    role: str,
    content: str,
  ) -> ChatMessage:
    row = MessageModel(
      conversation_id=conversation_id,
      role=role,
      content=content,
    )
    self.session.add(row)
    self.session.flush()
    self.session.refresh(row)
    return _to_message(row)

  def commit(self) -> None:
    self.session.commit()

  def rollback(self) -> None:
    self.session.rollback()
