from dataclasses import dataclass, field

from app.application.abstractions.agent_runner import (
  AbstractAgentRunner,
  AgentStepLog,
)
from app.application.abstractions.conversation_repository import (
  AbstractConversationRepository,
)
from app.domain.exceptions import BadRequestError, NotFoundError

_MIN_STEPS: int = 1
_MAX_STEPS: int = 10
_DEFAULT_HISTORY_LIMIT: int = 6


@dataclass(frozen=True)
class AgentAskInput:
  question: str
  conversation_id: str | None = None
  max_steps: int = 5


@dataclass(frozen=True)
class AgentAskOutput:
  conversation_id: str
  answer: str
  steps: list[AgentStepLog] = field(default_factory=list)


class AgentAskUseCase:
  def __init__(
    self,
    agent_runner: AbstractAgentRunner,
    conversation_repository: AbstractConversationRepository,
    history_limit: int = _DEFAULT_HISTORY_LIMIT,
  ):
    self.agent_runner = agent_runner
    self.conversation_repository = conversation_repository
    self.history_limit = history_limit

  def execute(self, agent_input: AgentAskInput) -> AgentAskOutput:
    question = agent_input.question.strip()
    if not question:
      raise BadRequestError("Câu hỏi không được để trống")
    if not (_MIN_STEPS <= agent_input.max_steps <= _MAX_STEPS):
      raise BadRequestError(
        f"max_steps phải nằm trong khoảng {_MIN_STEPS} đến {_MAX_STEPS}"
      )

    conversation_id = self._resolve_conversation_id(
      agent_input.conversation_id, question
    )
    history = self.conversation_repository.get_recent_messages(
      conversation_id=conversation_id,
      limit=self.history_limit,
    )

    run_result = self.agent_runner.run(
      history=history,
      question=question,
      max_steps=agent_input.max_steps,
    )

    try:
      self.conversation_repository.add_message(
        conversation_id=conversation_id,
        role="user",
        content=question,
      )
      self.conversation_repository.add_message(
        conversation_id=conversation_id,
        role="assistant",
        content=run_result.answer,
      )
      self.conversation_repository.commit()
    except Exception:
      self.conversation_repository.rollback()
      raise

    return AgentAskOutput(
      conversation_id=conversation_id,
      answer=run_result.answer,
      steps=run_result.steps,
    )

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
