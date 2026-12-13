import json
import logging
from collections.abc import Iterator
from typing import Any

import httpx

from app.application.abstractions.llm_model import AbstractLLMModel

logger = logging.getLogger(__name__)

_OPEN_THINK_TAG = "<think>"
_CLOSE_THINK_TAG = "</think>"


class _StreamingThinkFilter:

  def __init__(self) -> None:
    self._in_think = False
    self._emitted = False
    self._lstrip_next = False
    self._buf = ""

  def feed(self, chunk: str) -> str:
    if not chunk:
      return ""
    self._buf += chunk
    out: list[str] = []

    while self._buf:
      low = self._buf.lower()
      if self._in_think:
        idx = low.find(_CLOSE_THINK_TAG)
        if idx == -1:
          keep = len(_CLOSE_THINK_TAG) - 1
          if len(self._buf) > keep:
            self._buf = self._buf[-keep:]
          break
        self._buf = self._buf[idx + len(_CLOSE_THINK_TAG) :]
        self._in_think = False
        self._lstrip_next = True
        continue

      open_idx = low.find(_OPEN_THINK_TAG)
      close_idx = low.find(_CLOSE_THINK_TAG)
      if open_idx != -1 and (close_idx == -1 or open_idx < close_idx):
        if text := self._clean(self._buf[:open_idx]):
          out.append(text)
        self._buf = self._buf[open_idx + len(_OPEN_THINK_TAG) :]
        self._in_think = True
        continue
      if close_idx != -1:
        if self._emitted and (text := self._clean(self._buf[:close_idx])):
          out.append(text)
        self._buf = self._buf[close_idx + len(_CLOSE_THINK_TAG) :]
        self._lstrip_next = True
        continue

      keep = max(
        (
          n
          for tag in (_OPEN_THINK_TAG, _CLOSE_THINK_TAG)
          for n in range(min(len(low), len(tag) - 1), 0, -1)
          if tag.startswith(low[-n:])
        ),
        default=0,
      )
      cut = len(self._buf) - keep
      if cut > 0:
        if text := self._clean(self._buf[:cut]):
          out.append(text)
        self._buf = self._buf[cut:]
      break

    return "".join(out)

  def flush(self) -> str:
    rem = "" if self._in_think else self._clean(self._buf)
    self._buf = ""
    return rem

  def _clean(self, text: str) -> str:
    if self._lstrip_next:
      text = text.lstrip()
      if not text:
        return ""
      self._lstrip_next = False
    if text:
      self._emitted = True
    return text


class OllamaLLMModel(AbstractLLMModel):

  def __init__(
    self,
    base_url: str = "http://localhost:11434",
    model_name: str = "qwen3.5:latest",
    temperature: float = 0.2,
    timeout: float = 120.0,
    think: bool | None = False,
  ):
    if not base_url or not base_url.strip():
      raise ValueError("OLLAMA_BASE_URL chưa được cấu hình")
    if not model_name or not model_name.strip():
      raise ValueError("OLLAMA_CHAT_MODEL chưa được cấu hình")

    self._model_name = model_name.strip()
    self._temperature = temperature
    self._think = think
    self._client = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)

  def stream_answer(
    self,
    system_instruction: str,
    prompt: str,
  ) -> Iterator[str]:
    payload: dict[str, Any] = {
      "model": self._model_name,
      "messages": [
        {"role": "system", "content": system_instruction},
        {"role": "user", "content": prompt},
      ],
      "stream": True,
      "options": {"temperature": self._temperature},
    }
    if self._think is not None:
      payload["think"] = self._think

    for _ in range(2):
      with self._client.stream("POST", "/api/chat", json=payload) as response:
        if response.is_error:
          response.read()
          if (
            response.status_code == 400
            and "think" in payload
            and "does not support thinking" in response.text.lower()
          ):
            payload.pop("think")
            continue
          logger.error(
            "Ollama request failed (model=%s, status=%s, body=%s)",
            self._model_name,
            response.status_code,
            response.text,
          )
          response.raise_for_status()

        think_filter = _StreamingThinkFilter()
        for line in response.iter_lines():
          if not line:
            continue
          data: dict[str, Any] = json.loads(line)
          if error := data.get("error"):
            raise RuntimeError(f"Ollama stream error: {error}")
          if data.get("done") and data.get("done_reason") not in (None, "stop"):
            logger.warning(
              "Ollama stream ended abnormally (model=%s, done_reason=%s)",
              self._model_name,
              data.get("done_reason"),
            )
          raw_text = str((data.get("message") or {}).get("content") or "")
          if visible := think_filter.feed(raw_text):
            yield visible

        if trailing := think_filter.flush():
          yield trailing
        return
