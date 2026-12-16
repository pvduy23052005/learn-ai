from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infra.configs.postgres import Base


class ConversationModel(Base):
  __tablename__ = "conversations"

  id: Mapped[str] = mapped_column(
    String(36),
    primary_key=True,
    default=lambda: str(uuid4()),
  )
  title: Mapped[str] = mapped_column(String(255), default="Cuộc trò chuyện mới")
  created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    server_default=func.now(),
  )
  updated_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    server_default=func.now(),
    onupdate=func.now(),
  )

  messages: Mapped[list["MessageModel"]] = relationship(
    back_populates="conversation",
    cascade="all, delete-orphan",
    order_by="MessageModel.id",
  )


class MessageModel(Base):
  __tablename__ = "messages"

  id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
  conversation_id: Mapped[str] = mapped_column(
    String(36),
    ForeignKey("conversations.id", ondelete="CASCADE"),
    index=True,
  )
  role: Mapped[str] = mapped_column(String(32))
  content: Mapped[str] = mapped_column(Text)
  created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    server_default=func.now(),
  )

  conversation: Mapped[ConversationModel] = relationship(back_populates="messages")
