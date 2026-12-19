from datetime import datetime

from pydantic import BaseModel, Field

from app.application.abstractions.agent_runner import (
  DEFAULT_AGENT_MAX_STEPS,
  MAX_AGENT_STEPS,
  MIN_AGENT_STEPS,
)


class AgentAskRequest(BaseModel):
  question: str = Field(..., min_length=1, description="Câu hỏi gửi cho Agent")
  conversation_id: str | None = Field(
    default=None,
    description="ID cuộc trò chuyện để nối tiếp lịch sử; để null nếu bắt đầu mới",
  )
  max_steps: int = Field(
    default=DEFAULT_AGENT_MAX_STEPS,
    ge=MIN_AGENT_STEPS,
    le=MAX_AGENT_STEPS,
    description="Số bước ReAct tối đa mỗi lượt",
  )


class ConversationSummaryResponse(BaseModel):
  id: str
  title: str
  created_at: datetime | None = None
  updated_at: datetime | None = None


class ConversationListResponse(BaseModel):
  conversations: list[ConversationSummaryResponse]


class ChatMessageResponse(BaseModel):
  id: int | None = None
  role: str
  content: str
  created_at: datetime | None = None


class ConversationMessagesResponse(BaseModel):
  conversation_id: str
  messages: list[ChatMessageResponse]
