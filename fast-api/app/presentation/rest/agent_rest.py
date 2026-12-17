import json
import logging
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import StreamingResponse

from app.application.abstractions.agent_runner import (
  AgentDoneEvent,
  AgentErrorEvent,
  AgentTokenEvent,
)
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
  ChatMessageResponse,
  ConversationListResponse,
  ConversationMessagesResponse,
  ConversationSummaryResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Agent"])


def _to_sse(event_name: str, data: dict) -> str:
  return f"event: {event_name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/agent/ask/stream", status_code=200)
def agent_ask_stream(
  request: AgentAskRequest,
  use_case: Annotated[AgentAskUseCase, Depends(get_agent_ask_use_case)],
) -> StreamingResponse:
  session = use_case.prepare_stream(
    AgentAskInput(
      question=request.question,
      conversation_id=request.conversation_id,
      max_steps=request.max_steps,
    )
  )

  def event_stream() -> Iterator[str]:
    tokens: list[str] = []
    try:
      for stream_event in session.events:
        if isinstance(stream_event, AgentTokenEvent):
          tokens.append(stream_event.text)
        yield _to_sse(stream_event.event, stream_event.to_payload())

      done_event = AgentDoneEvent(
        conversation_id=session.conversation_id,
        answer="".join(tokens).strip(),
      )
      yield _to_sse(done_event.event, done_event.to_payload())
    except Exception:
      logger.exception("Error while streaming answer for /agent/ask/stream")
      error_event = AgentErrorEvent(
        error="InternalServerError",
        message="Lỗi khi xử lý Agent stream, vui lòng thử lại sau",
      )
      yield _to_sse(error_event.event, error_event.to_payload())

  return StreamingResponse(
    event_stream(),
    media_type="text/event-stream",
    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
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
