import json
import unittest
from collections.abc import Callable

import httpx

from app.infra.external_services.ollama_llm_model import OllamaLLMModel


def _ndjson(*items: dict) -> bytes:
  return ("\n".join(json.dumps(item) for item in items) + "\n").encode("utf-8")


def _stream_with_mock(
  handler: Callable[[httpx.Request], httpx.Response],
  *,
  model_name: str = "qwen3.5:latest",
  think: bool | None = False,
) -> list[str]:
  model = OllamaLLMModel(model_name=model_name, think=think)
  model._client = httpx.Client(
    base_url="http://localhost:11434",
    transport=httpx.MockTransport(handler),
  )
  return list(model.stream_answer("SYS", "PROMPT"))


class TestOllamaLLMModel(unittest.TestCase):
  def test_stream_answer_sends_chat_payload_and_yields_chunks(self) -> None:
    captured_payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
      captured_payloads.append(json.loads(request.content.decode("utf-8")))
      return httpx.Response(
        200,
        content=_ndjson(
          {"message": {"role": "assistant", "content": "Câu "}},
          {"message": {"content": "trả lời."}, "done": True},
        ),
      )

    tokens = _stream_with_mock(handler, model_name="qwen3.5:latest", think=False)

    self.assertEqual(tokens, ["Câu ", "trả lời."])
    self.assertEqual(len(captured_payloads), 1)
    self.assertEqual(captured_payloads[0]["model"], "qwen3.5:latest")
    self.assertTrue(captured_payloads[0]["stream"])
    self.assertEqual(captured_payloads[0]["think"], False)

  def test_stream_answer_strips_split_think_and_orphan_close_tags(self) -> None:
    tokens = _stream_with_mock(
      lambda _: httpx.Response(
        200,
        content=_ndjson(
          {"message": {"content": "<thi"}},
          {"message": {"content": "nk>secret</th"}},
          {"message": {"content": "ink>\n\nXin "}},
          {"message": {"content": "chào!"}, "done": True},
        ),
      )
    )
    self.assertEqual(tokens, ["Xin ", "chào!"])

    orphan_single = _stream_with_mock(
      lambda _: httpx.Response(
        200,
        content=_ndjson(
          {
            "message": {
              "content": "Okay, let's think.\n</think>\n\nĐây là câu trả lời."
            }
          }
        ),
      ),
      model_name="qwen3:4b",
      think=None,
    )
    self.assertEqual("".join(orphan_single), "Đây là câu trả lời.")

    orphan_split = _stream_with_mock(
      lambda _: httpx.Response(
        200,
        content=_ndjson(
          {"message": {"content": "Hi </th"}},
          {"message": {"content": "ink>\n\nĐây là câu trả lời."}},
        ),
      )
    )
    self.assertEqual("".join(orphan_split), "Hi Đây là câu trả lời.")

    trailing_angle = _stream_with_mock(
      lambda _: httpx.Response(200, content=_ndjson({"message": {"content": "x <"}}))
    )
    self.assertEqual("".join(trailing_angle), "x <")

  def test_stream_answer_retries_without_think_when_model_rejects_it(
    self,
  ) -> None:
    captured_payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
      payload = json.loads(request.content.decode("utf-8"))
      captured_payloads.append(payload)
      if "think" in payload:
        return httpx.Response(
          400, json={"error": '"qwen2.5:3b" does not support thinking'}
        )
      return httpx.Response(
        200,
        content=_ndjson(
          {"message": {"content": "OK "}},
          {"message": {"content": "stream"}, "done": True},
        ),
      )

    tokens = _stream_with_mock(handler, model_name="qwen2.5:3b", think=False)

    self.assertEqual("".join(tokens), "OK stream")
    self.assertEqual(len(captured_payloads), 2)
    self.assertIn("think", captured_payloads[0])
    self.assertNotIn("think", captured_payloads[1])

  def test_stream_answer_raises_on_stream_error_or_http_failure(self) -> None:
    with self.assertRaises(RuntimeError):
      _stream_with_mock(
        lambda _: httpx.Response(200, content=_ndjson({"error": "model crashed"}))
      )

    with self.assertRaises(httpx.HTTPStatusError):
      _stream_with_mock(lambda _: httpx.Response(500, text="server error"))


if __name__ == "__main__":
  unittest.main()
