import logging
from collections.abc import Iterator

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

  def stream_answer(
    self,
    system_instruction: str,
    prompt: str,
  ) -> Iterator[str]:
    config = types.GenerateContentConfig(
      system_instruction=system_instruction,
      temperature=self._temperature,
    )
    has_text = False
    for chunk in self._client.models.generate_content_stream(
      model=self._model_name,
      contents=prompt,
      config=config,
    ):
      if text := (getattr(chunk, "text", None) or ""):
        has_text = True
        yield text
    if not has_text:
      logger.warning("Gemini stream returned no text (model=%s)", self._model_name)
