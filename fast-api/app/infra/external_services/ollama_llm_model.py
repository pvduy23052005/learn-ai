import logging
import re
from typing import Any
import httpx
from app.application.abstractions.llm_model import AbstractLLMModel

logger = logging.getLogger(__name__)

_THINK_BLOCK_PATTERN: re.Pattern[str] = re.compile(
  r"<think>.*?</think>",
  re.DOTALL | re.IGNORECASE,
)

class OllamaLLMModel(AbstractLLMModel):

  def __init__(
    self,
    base_url: str = "http://localhost:11434",
    model_name: str = "qwen3.5:latest",
    
    temperature: float = 0.2,
    timeout: float = 120.0,
    think: bool | None = None,
  ):
    if not base_url or not base_url.strip():
      raise ValueError("OLLAMA_BASE_URL chưa được cấu hình")
    if not model_name or not model_name.strip():
      raise ValueError("OLLAMA_CHAT_MODEL chưa được cấu hình")

    self._base_url: str = base_url.rstrip("/")
    self._model_name: str = model_name.strip()
    self._temperature: float = temperature
    self._think: bool | None = think
    self._client = httpx.Client(base_url=self._base_url, timeout=timeout)

  def generate_answer(
    self,
    system_instruction: str,
    prompt: str,
  ) -> str:
    payload: dict[str, Any] = {
      "model": self._model_name,
      "messages": [
        {"role": "system", "content": system_instruction},
        {"role": "user", "content": prompt},
      ],
      "stream": False,
      "options": {"temperature": self._temperature},
    }
    if self._think is not None:
      payload["think"] = self._think

    response: httpx.Response = self._client.post("/api/chat", json=payload)
    if (
      response.status_code == 400
      and "think" in payload
      and "does not support thinking" in response.text.lower()
    ):
      payload.pop("think")
      response = self._client.post("/api/chat", json=payload)

    if response.is_error:
      logger.error(
        "Ollama request failed (model=%s, status=%s, body=%s)",
        self._model_name,
        response.status_code,
        response.text,
      )
    response.raise_for_status()
    data: dict[str, Any] = response.json()
    message: dict[str, Any] = data.get("message") or {}
    raw_text: str = str(message.get("content") or "")
    text: str = self._strip_thinking(raw_text)

    if not text:
      logger.warning(
        "Ollama returned empty text (model=%s, done_reason=%s)",
        self._model_name,
        data.get("done_reason"),
      )
    return text

  def _strip_thinking(self, text: str) -> str:
    cleaned: str = _THINK_BLOCK_PATTERN.sub("", text)
    if "</think>" in cleaned:
      cleaned = cleaned.split("</think>", maxsplit=1)[1]
    return cleaned.strip()
