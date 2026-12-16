from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.application.abstractions.conversation_repository import (
  AbstractConversationRepository,
)
from app.application.use_cases.agent_ask_use_case import (
  AgentAskInput,
  AgentAskUseCase,
)
from app.domain.exceptions import NotFoundError
from app.infra.dependencies import (
  get_agent_ask_use_case,
  get_conversation_repository,
)
from app.presentation.agent_schema import (
  AgentAskRequest,
  AgentAskResponse,
  AgentStepResponse,
  ChatMessageResponse,
  ConversationListResponse,
  ConversationMessagesResponse,
  ConversationSummaryResponse,
)

router = APIRouter(tags=["Agent"])


@router.post("/agent/ask", response_model=AgentAskResponse)
def agent_ask(
  request: AgentAskRequest,
  use_case: Annotated[AgentAskUseCase, Depends(get_agent_ask_use_case)],
) -> AgentAskResponse:
  output = use_case.execute(
    AgentAskInput(
      question=request.question,
      conversation_id=request.conversation_id,
      max_steps=request.max_steps,
    )
  )
  return AgentAskResponse(
    conversation_id=output.conversation_id,
    answer=output.answer,
    steps=[
      AgentStepResponse(
        step=s.step,
        tool_name=s.tool_name,
        arguments=s.arguments,
        output_preview=s.output_preview,
      )
      for s in output.steps
    ],
  )


@router.get("/conversations", response_model=ConversationListResponse)
def list_conversations(
  repo: Annotated[
    AbstractConversationRepository, Depends(get_conversation_repository)
  ],
  limit: int = Query(default=20, ge=1, le=100),
  offset: int = Query(default=0, ge=0),
) -> ConversationListResponse:
  items = repo.list_conversations(limit=limit, offset=offset)
  return ConversationListResponse(
    conversations=[
      ConversationSummaryResponse(
        id=item.id,
        title=item.title,
        created_at=item.created_at,
        updated_at=item.updated_at,
      )
      for item in items
    ]
  )


@router.get(
  "/conversations/{conversation_id}/messages",
  response_model=ConversationMessagesResponse,
)
def get_conversation_messages(
  conversation_id: Annotated[str, Path(min_length=1)],
  repo: Annotated[
    AbstractConversationRepository, Depends(get_conversation_repository)
  ],
  limit: int = Query(default=50, ge=1, le=200),
) -> ConversationMessagesResponse:
  conversation = repo.get_by_id(conversation_id)
  if conversation is None:
    raise NotFoundError(f"Không tìm thấy conversation với id='{conversation_id}'")

  messages = repo.get_recent_messages(conversation_id=conversation_id, limit=limit)
  return ConversationMessagesResponse(
    conversation_id=conversation_id,
    messages=[
      ChatMessageResponse(
        id=m.id,
        role=m.role,
        content=m.content,
        created_at=m.created_at,
      )
      for m in messages
    ],
  )
