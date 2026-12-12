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

_EMPTY_CONTEXT_ANSWER: str = (
  "Không tìm thấy thông tin liên quan trong tài liệu đã lưu để trả lời câu hỏi này."
)


@dataclass(frozen=True)
class AskDocumentsInput:
  question: str
  limit: int = 5
  doc_id: int | None = None
  min_score: float | None = None


@dataclass(frozen=True)
class AskDocumentsOutput:
  question: str
  answer: str
  sources: list[VectorSearchResult]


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

  def execute(self, ask_input: AskDocumentsInput) -> AskDocumentsOutput:
    cleaned_question: str = ask_input.question.strip()
    if not cleaned_question:
      raise BadRequestError("Câu hỏi không được để trống")

    search_output: SearchDocumentsOutput = self.search_use_case.execute(
      SearchDocumentsInput(
        query=cleaned_question,
        limit=ask_input.limit,
        doc_id=ask_input.doc_id,
        min_score=ask_input.min_score,
      )
    )

    if not search_output.results:
      return AskDocumentsOutput(
        question=cleaned_question,
        answer=_EMPTY_CONTEXT_ANSWER,
        sources=[],
      )

    built_prompt: BuiltAskPrompt = self.prompt_builder.build(
      question=cleaned_question,
      sources=search_output.results,
    )
    answer: str = self.llm_model.generate_answer(
      system_instruction=built_prompt.system_instruction,
      prompt=built_prompt.user_prompt,
    ).strip()

    if not answer:
      raise ValueError("LLM không trả về nội dung câu trả lời")

    return AskDocumentsOutput(
      question=cleaned_question,
      answer=answer,
      sources=search_output.results,
    )
