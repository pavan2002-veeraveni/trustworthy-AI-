"""Exercises the real SDK request/response handling against a stubbed HTTP transport (no network)."""
import json

import httpx
import pytest
from openai import OpenAI

from app.core.config import Settings
from app.core.errors import ProviderError
from app.services.llm import OpenAIProvider

MESSAGES = [{"role": "system", "content": "Reply in JSON"}, {"role": "user", "content": "hi"}]


def provider(handler) -> OpenAIProvider:
    instance = OpenAIProvider(Settings(openai_api_key="test-key", llm_provider="openai"))
    instance._client = OpenAI(api_key="test-key", max_retries=0,
                              http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    return instance


def chunk(choice: dict) -> dict:
    return {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "m", "choices": [choice]}


def test_complete_requests_json_mode():
    seen = {}

    def handler(request):
        seen.update(json.loads(request.content))
        return httpx.Response(200, json={
            "id": "x", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "{}"}}]})

    assert provider(handler).complete(MESSAGES, 0.3) == "{}"
    assert seen["response_format"] == {"type": "json_object"} and seen["temperature"] == 0.3


def test_stream_joins_deltas():
    events = [chunk({"index": 0, "delta": {"content": part}}) for part in ('{"a":', "1}")]
    body = "".join(f"data: {json.dumps(e)}\n\n" for e in events) + "data: [DONE]\n\n"
    handler = lambda _: httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})  # noqa: E731
    assert "".join(provider(handler).stream(MESSAGES, 0.3)) == '{"a":1}'


def test_embeddings():
    handler = lambda _: httpx.Response(200, json={  # noqa: E731
        "object": "list", "model": "e", "usage": {"prompt_tokens": 1, "total_tokens": 1},
        "data": [{"object": "embedding", "index": 0, "embedding": [0.1, 0.2]}]})
    assert provider(handler).embed(["a"])[0] == pytest.approx([0.1, 0.2])


def test_provider_errors_do_not_leak_details():
    handler = lambda _: httpx.Response(401, json={"error": {"message": "bad key sk-secret123456"}})  # noqa: E731
    with pytest.raises(ProviderError) as error:
        provider(handler).complete(MESSAGES, 0)
    assert "secret" not in error.value.message
