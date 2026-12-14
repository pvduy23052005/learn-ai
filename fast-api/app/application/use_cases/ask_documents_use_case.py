import re
from collections.abc import Iterator
from dataclasses import dataclass

from app.application.abstractions.ask_prompt_builder import (
  AbstractAskPromptBuilder,
  BuiltAskPrompt,
)
from app.application.abstractions.llm_model import AbstractLLMModel
from app.application.abstractions.vector_store import VectorSearchResult
from app.application.use_cases.search_documents_use_case import (
  SearchDocumentsInput,
  SearchDocumentsOutput,
  SearchDocumentsUseCase,
)
from app.domain.exceptions import BadRequestError

DEFAULT_ASK_MIN_SCORE: float | None = None

_EMPTY_CONTEXT_ANSWER: str = (
  "Mình chưa tìm thấy thông tin phù hợp trong các tài liệu hiện có. "
  "Bạn thử đặt câu hỏi cụ thể hơn về nội dung tài liệu nhé."
)

_ASSISTANT_CAPABILITY_ANSWER: str = (
  "Xin chào! Mình là trợ lý hỏi đáp tài liệu. Bạn có thể tải tài liệu lên "
  "và đặt câu hỏi cụ thể về nội dung bên trong (tóm tắt đề tài, quy trình, "
  "thông số hoặc tra cứu chi tiết) để mình tìm và trả lời giúp bạn."
)

_GREETING_PATTERN: re.Pattern[str] = re.compile(
  r"^(?:xin\s+chào|chào(?:\s+bạn|\s+ai|\s+bot)?|hello|hi|hey)(?:[\s!?.~]*)$",
  re.IGNORECASE,
)

_CAPABILITY_PATTERN: re.Pattern[str] = re.compile(
  r"^(?:xin\s+chào[,!\s]*)?"
  r"(?:bạn|bot|ai|trợ\s+lý)\s+"
  r"(?:là\s+ai|(?:có\s+)+(?:thể\s+)?làm(?:\s+gì|\s+được\s+gì)?|làm\s+(?:được\s+)?gì|giúp\s+(?:được\s+)?gì)"
  r"(?:\s+(?:cho|giúp)\s+tôi)?(?:\s+(?:vậy|nhỉ|thế|không|ạ))?[\s?!.]*$",
  re.IGNORECASE,
)


@dataclass(frozen=True)
class AskDocumentsInput:
  question: str
  limit: int = 5
  doc_id: int | None = None
  min_score: float | None = DEFAULT_ASK_MIN_SCORE


@dataclass(frozen=True)
class AskStreamSession:
  question: str
  sources: list[VectorSearchResult]
  tokens: Iterator[str]


class AskDocumentsUseCase:
  def __init__(
    self,
    search_use_case: SearchDocumentsUseCase,
    llm_model: AbstractLLMModel,
    prompt_builder: AbstractAskPromptBuilder,
  ):
    self.search_use_case = search_use_case
    self.llm_model = llm_model
    self.prompt_builder = prompt_builder

  def prepare_stream(self, ask_input: AskDocumentsInput) -> AskStreamSession:
    cleaned_question: str = ask_input.question.strip()
    if not cleaned_question:
      raise BadRequestError("Câu hỏi không được để trống")

    if self._is_small_talk_or_capability_question(cleaned_question):
      return AskStreamSession(
        question=cleaned_question,
        sources=[],
        tokens=iter((_ASSISTANT_CAPABILITY_ANSWER,)),
      )

    search_output: SearchDocumentsOutput = self.search_use_case.execute(
      SearchDocumentsInput(
        query=cleaned_question,
        limit=ask_input.limit,
        doc_id=ask_input.doc_id,
        min_score=ask_input.min_score,
      )
    )

    if not search_output.results:
      return AskStreamSession(
        question=cleaned_question,
        sources=[],
        tokens=iter((_EMPTY_CONTEXT_ANSWER,)),
      )

    built_prompt: BuiltAskPrompt = self.prompt_builder.build(
      question=cleaned_question,
      sources=search_output.results,
    )
    return AskStreamSession(
      question=cleaned_question,
      sources=search_output.results,
      tokens=self._stream_llm(built_prompt),
    )

  def _stream_llm(self, built_prompt: BuiltAskPrompt) -> Iterator[str]:
    started: bool = False
    for token in self.llm_model.stream_answer(
      system_instruction=built_prompt.system_instruction,
      prompt=built_prompt.user_prompt,
    ):
      if not started:
        token = token.lstrip()
        if not token:
          continue
        started = True
      yield token

    if not started:
      raise ValueError("LLM không trả về nội dung câu trả lời")

  def _is_small_talk_or_capability_question(self, question: str) -> bool:
    normalized: str = " ".join(question.split())
    return bool(
      _GREETING_PATTERN.match(normalized) or _CAPABILITY_PATTERN.match(normalized)
    )
