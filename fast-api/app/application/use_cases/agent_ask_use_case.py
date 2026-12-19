from collections.abc import Iterator
from dataclasses import dataclass

from app.application.abstractions.agent_runner import (
  DEFAULT_AGENT_MAX_STEPS,
  DEFAULT_HISTORY_LIMIT,
  MAX_AGENT_STEPS,
  MIN_AGENT_STEPS,
  AbstractAgentRunner,
  AgentStreamEvent,
  AgentTokenEvent,
)
from app.application.abstractions.conversation_repository import (
  AbstractConversationRepository,
)
from app.domain.conversation import ChatMessage
from app.domain.exceptions import BadRequestError, NotFoundError


@dataclass(frozen=True)
class AgentAskInput:
  question: str
  conversation_id: str | None = None
  max_steps: int = DEFAULT_AGENT_MAX_STEPS


@dataclass(frozen=True)
class AgentStreamSession:
  conversation_id: str
  events: Iterator[AgentStreamEvent]


class AgentAskUseCase:
  def __init__(
    self,
    agent_runner: AbstractAgentRunner,
    conversation_repository: AbstractConversationRepository,
    history_limit: int = DEFAULT_HISTORY_LIMIT,
  ):
    self.agent_runner = agent_runner
    self.conversation_repository = conversation_repository
    self.history_limit = history_limit

  def prepare_stream(self, agent_input: AgentAskInput) -> AgentStreamSession:
    question, conversation_id, history = self._prepare_context(agent_input)

    def _event_stream() -> Iterator[AgentStreamEvent]:
      tokens: list[str] = []
      try:
        for stream_event in self.agent_runner.stream(
          history=history,
          question=question,
          max_steps=agent_input.max_steps,
        ):
          if isinstance(stream_event, AgentTokenEvent):
            tokens.append(stream_event.text)
          yield stream_event

        final_answer = (
          "".join(tokens).strip() or "Xin lỗi, tôi chưa tạo được câu trả lời."
        )
        self._save_turn(conversation_id, question, final_answer)
      except Exception:
        self.conversation_repository.rollback()
        raise

    return AgentStreamSession(
      conversation_id=conversation_id,
      events=_event_stream(),
    )

  def _prepare_context(
    self,
    agent_input: AgentAskInput,
  ) -> tuple[str, str, list[ChatMessage]]:
    question = agent_input.question.strip()
    if not question:
      raise BadRequestError("Câu hỏi không được để trống")
    if not (MIN_AGENT_STEPS <= agent_input.max_steps <= MAX_AGENT_STEPS):
      raise BadRequestError(
        f"max_steps phải nằm trong khoảng {MIN_AGENT_STEPS} đến {MAX_AGENT_STEPS}"
      )

    conversation_id = self._resolve_conversation_id(
      agent_input.conversation_id, question
    )
    history = self.conversation_repository.get_recent_messages(
      conversation_id=conversation_id,
      limit=self.history_limit,
    )
    return question, conversation_id, history

  def _save_turn(
    self,
    conversation_id: str,
    question: str,
    answer: str,
  ) -> None:
    try:
      self.conversation_repository.add_message(
        conversation_id=conversation_id,
        role="user",
        content=question,
      )
      self.conversation_repository.add_message(
        conversation_id=conversation_id,
        role="assistant",
        content=answer,
      )
      self.conversation_repository.commit()
    except Exception:
      self.conversation_repository.rollback()
      raise

  def _resolve_conversation_id(
    self,
    conversation_id: str | None,
    question: str,
  ) -> str:
    if conversation_id and conversation_id.strip():
      existing = self.conversation_repository.get_by_id(conversation_id.strip())
      if existing is None:
        raise NotFoundError(
          f"Không tìm thấy conversation với id='{conversation_id}'"
        )
      return existing.id

    created = self.conversation_repository.create(title=question[:80])
    return created.id
