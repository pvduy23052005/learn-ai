import json
import unittest

import httpx

from app.infra.external_services.ollama_llm_model import OllamaLLMModel


class TestOllamaLLMModel(unittest.TestCase):
  def test_generate_answer_sends_chat_payload_and_strips_response(self) -> None:
    captured_payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
      captured_payloads.append(json.loads(request.content.decode("utf-8")))
      return httpx.Response(
        200,
        json={
          "message": {"role": "assistant", "content": "  Câu trả lời local.  "},
          "done_reason": "stop",
        },
      )

    model = OllamaLLMModel(model_name="qwen3.5:16k", think=False)
    model._client = httpx.Client(
      base_url="http://localhost:11434",
      transport=httpx.MockTransport(handler),
    )

    answer: str = model.generate_answer("SYS", "PROMPT")

    self.assertEqual(answer, "Câu trả lời local.")
    self.assertEqual(len(captured_payloads), 1)
    self.assertEqual(captured_payloads[0]["model"], "qwen3.5:16k")
    self.assertEqual(captured_payloads[0]["stream"], False)
    self.assertEqual(captured_payloads[0]["think"], False)

  def test_generate_answer_retries_without_think_when_model_rejects_it(
    self,
  ) -> None:
    captured_payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
      payload = json.loads(request.content.decode("utf-8"))
      captured_payloads.append(payload)
      if "think" in payload:
        return httpx.Response(
          400,
          json={"error": '"qwen2.5:3b" does not support thinking'},
        )
      return httpx.Response(
        200,
        json={"message": {"content": "OK without think"}},
      )

    model = OllamaLLMModel(model_name="qwen2.5:3b", think=False)
    model._client = httpx.Client(
      base_url="http://localhost:11434",
      transport=httpx.MockTransport(handler),
    )

    answer: str = model.generate_answer("SYS", "PROMPT")

    self.assertEqual(answer, "OK without think")
    self.assertEqual(len(captured_payloads), 2)
    self.assertIn("think", captured_payloads[0])
    self.assertNotIn("think", captured_payloads[1])

  def test_generate_answer_strips_think_blocks_and_orphan_closing_tag(
    self,
  ) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
      return httpx.Response(
        200,
        json={
          "message": {
            "content": "Okay, let's think in English.\n</think>\n\nĐây là câu trả lời tiếng Việt."
          }
        },
      )

    model = OllamaLLMModel(model_name="qwen3:4b")
    model._client = httpx.Client(
      base_url="http://localhost:11434",
      transport=httpx.MockTransport(handler),
    )

    answer: str = model.generate_answer("SYS", "PROMPT")
    self.assertEqual(answer, "Đây là câu trả lời tiếng Việt.")

  def test_generate_answer_strips_full_think_tag(self) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
      return httpx.Response(
        200,
        json={
          "message": {
            "content": "<think>Internal reasoning</think>\nKết quả cuối cùng."
          }
        },
      )

    model = OllamaLLMModel(model_name="qwen3:4b")
    model._client = httpx.Client(
      base_url="http://localhost:11434",
      transport=httpx.MockTransport(handler),
    )

    answer: str = model.generate_answer("SYS", "PROMPT")
    self.assertEqual(answer, "Kết quả cuối cùng.")


if __name__ == "__main__":
  unittest.main()
