from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ChatMessage:
  role: str
  content: str
  id: int | None = None
  conversation_id: str | None = None
  created_at: datetime | None = None


@dataclass(frozen=True)
class Conversation:
  id: str
  title: str
  created_at: datetime | None = None
  updated_at: datetime | None = None
