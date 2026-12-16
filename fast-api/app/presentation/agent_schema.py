from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AgentAskRequest(BaseModel):
  question: str = Field(..., min_length=1, description="Câu hỏi gửi cho Agent")
  conversation_id: str | None = Field(
    default=None,
    description="ID cuộc trò chuyện để nối tiếp lịch sử; để null nếu bắt đầu mới",
  )
  max_steps: int = Field(
    default=5,
    ge=1,
    le=10,
    description="Số bước ReAct tối đa mỗi lượt",
  )


class AgentStepResponse(BaseModel):
  step: int
  tool_name: str
  arguments: dict[str, Any]
  output_preview: str


class AgentAskResponse(BaseModel):
  conversation_id: str
  answer: str
  steps: list[AgentStepResponse]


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
