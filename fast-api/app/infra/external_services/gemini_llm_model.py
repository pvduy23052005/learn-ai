import logging

from google import genai
from google.genai import types

from app.application.abstractions.llm_model import AbstractLLMModel

logger = logging.getLogger(__name__)


class GeminiLLMModel(AbstractLLMModel):
  def __init__(
    self,
    api_key: str,
    model_name: str = "gemini-3.5-flash-lite",
    temperature: float = 0.2,
  ):
    if not api_key or not api_key.strip():
      raise ValueError("GEMINI_API_KEY chưa được cấu hình")
    if not model_name or not model_name.strip():
      raise ValueError("GEMINI_CHAT_MODEL chưa được cấu hình")
    self._client = genai.Client(api_key=api_key)
    self._model_name = model_name
    self._temperature = temperature

  def generate_answer(
    self,
    system_instruction: str,
    prompt: str,
  ) -> str:
    config = types.GenerateContentConfig(
      system_instruction=system_instruction,
      temperature=self._temperature,
    )
    response = self._client.models.generate_content(
      model=self._model_name,
      contents=prompt,
      config=config,
    )
    text: str = (response.text or "").strip()
    if not text:
      candidates = getattr(response, "candidates", None) or []
      finish_reason = getattr(candidates[0], "finish_reason", None) if candidates else None
      prompt_feedback = getattr(response, "prompt_feedback", None)
      logger.warning(
        "Gemini returned empty text (model=%s, finish_reason=%s, prompt_feedback=%s)",
        self._model_name,
        finish_reason,
        prompt_feedback,
      )
    return text
