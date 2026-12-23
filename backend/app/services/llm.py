"""LLM provider abstraction: real OpenAI, or a deterministic offline mock.

The mock is a SIMULATOR for tests and demos. It copies sentences out of the evidence and
deliberately injects faults and hallucinations at fixed, hash-based rates, so nothing it
produces is evidence about a real model's behaviour.
"""
import hashlib
import json
import logging
import math
import re
from collections.abc import Iterator
from functools import lru_cache
from typing import Protocol

from app.core.config import Settings, get_settings
from app.core.errors import ProviderError

from .text import sentences, tokens

log = logging.getLogger("app.llm")


class LLMProvider(Protocol):
    name: str
    model: str
    embedding_model: str

    def complete(self, messages: list[dict], temperature: float) -> str: ...
    def stream(self, messages: list[dict], temperature: float) -> Iterator[str]: ...
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class OpenAIProvider:
    name = "openai"

    def __init__(self, settings: Settings):
        from openai import OpenAI

        if not settings.openai_api_key:
            raise ProviderError("OPENAI_API_KEY is not configured")
        self._client = OpenAI(api_key=settings.openai_api_key.get_secret_value(), timeout=60, max_retries=2)
        self.model = settings.openai_model
        self.embedding_model = settings.embedding_model

    def _fail(self, exc: Exception) -> ProviderError:
        log.warning("openai call failed", extra={"data": {"error_type": type(exc).__name__}})
        return ProviderError(f"Model provider request failed ({type(exc).__name__})")

    def _create(self, messages: list[dict], temperature: float, **kwargs):
        return self._client.chat.completions.create(
            model=self.model, temperature=temperature, messages=messages,
            response_format={"type": "json_object"}, **kwargs)

    def complete(self, messages: list[dict], temperature: float) -> str:
        try:
            return self._create(messages, temperature).choices[0].message.content or ""
        except Exception as exc:
            raise self._fail(exc) from exc

    def stream(self, messages: list[dict], temperature: float) -> Iterator[str]:
        try:
            for part in self._create(messages, temperature, stream=True):
                if part.choices and part.choices[0].delta.content:
                    yield part.choices[0].delta.content
        except Exception as exc:
            raise self._fail(exc) from exc

    def embed(self, texts: list[str]) -> list[list[float]]:
        try:
            result = self._client.embeddings.create(model=self.embedding_model, input=texts)
        except Exception as exc:
            raise self._fail(exc) from exc
        return [d.embedding for d in result.data]


def _unit_hash(*parts: str) -> float:
    digest = hashlib.sha256("|".join(parts).encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64


class MockProvider:
    name = "mock"
    model = "mock-extractive-v1"
    embedding_model = "mock-hashed-bow-512"
    DIM = 512

    def __init__(self, faults: bool = True):
        self.faults = faults

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            vector = [0.0] * self.DIM
            for token in tokens(text):
                vector[int(_unit_hash(token) * self.DIM)] += 1.0
            norm = math.sqrt(sum(v * v for v in vector)) or 1.0
            vectors.append([v / norm for v in vector])
        return vectors

    def stream(self, messages: list[dict], temperature: float) -> Iterator[str]:
        text = self.complete(messages, temperature)
        for i in range(0, len(text), 12):
            yield text[i:i + 12]

    def complete(self, messages: list[dict], temperature: float) -> str:
        system, user = messages[0]["content"], messages[1]["content"]
        request = json.loads(re.search(r"REQUEST: (.*)", user).group(1))
        chunks = re.findall(r'<chunk id="([^"]+)">(.*?)</chunk>', user, re.S)
        attempt = 1 + sum(m["role"] == "assistant" for m in messages)
        note = self._compose(request, chunks)
        if not self.faults:
            return json.dumps(note)
        key = request["request"]
        if attempt == 1:
            self._hallucinate(note, key, strict="PROMPT_VARIANT: strict" in system)
        return self._break(note, _unit_hash("fault", key), attempt)

    def _compose(self, request: dict, chunks: list[tuple[str, str]]) -> dict:
        wanted = set(tokens(request["request"]))
        ranked = []  # (score, -chunk rank, sentence, id)
        for rank, (chunk_id, text) in enumerate(chunks):
            for sentence in sentences(text):
                if sentence[0].isupper() and sentence.endswith(".") and len(sentence) > 25:
                    score = len(wanted & set(tokens(sentence))) + (2 if rank == 0 else 0)
                    ranked.append((score, -rank, sentence, chunk_id))
        ranked.sort(key=lambda r: (r[0], r[1]), reverse=True)
        picked = ranked[:4]
        used = list(dict.fromkeys(r[3] for r in picked))
        summary = ""
        for _, _, sentence, _ in picked[:2]:
            if len(summary) + len(sentence) < 390:
                summary = f"{summary} {sentence}".strip()
        breaking = any(re.search(r"\bbreaking\b|\bremoved\b|no longer", r[2], re.I) for r in picked)
        return {"title": request["title"][:80], "audience": request["audience"], "summary": summary,
                "changes": [f"{r[2]} [{r[3]}]" for r in picked], "breaking": breaking, "citations": used}

    def _hallucinate(self, note: dict, key: str, strict: bool) -> None:
        """Simulated rates: baseline prompt hallucinates more often than the strict prompt."""
        if len(note["changes"]) < 2:
            return
        if _unit_hash("unsupported", key) < (0.12 if strict else 0.45):
            marker = note["changes"][-1].rsplit("[", 1)[1]
            note["changes"][-1] = f"Customers report noticeably faster onboarding across global teams. [{marker}"
        if _unit_hash("contradicted", key) < (0.08 if strict else 0.35):
            for i, change in enumerate(note["changes"][:-1]):
                body, sep, marker = change.partition(" [")
                altered = re.sub(r"\d+", lambda m: str(int(m.group()) * 3 + 1), body, count=1)
                if altered != body:
                    note["changes"][i] = altered + sep + marker
                    break

    def _break(self, note: dict, roll: float, attempt: int) -> str:
        """First attempt is faulty for ~40% of requests; a few need a third attempt."""
        if attempt >= 3 or (attempt == 2 and roll >= 0.08) or roll >= 0.40:
            return json.dumps(note)
        if roll < 0.12:
            note["title"] = (note["title"] + " - a comprehensive overview of everything new") * 2
        elif roll < 0.20:
            del note["breaking"]
        elif roll < 0.27:
            note["citations"].append("invented-source#9")
            note["changes"][0] += " [invented-source#9]"
        elif roll < 0.33:
            note["changes"] = note["changes"][:1]
        else:
            note["changes"].append(note["changes"][0])
        return json.dumps(note)


def build_provider(settings: Settings) -> LLMProvider:
    if settings.resolved_provider == "openai":
        return OpenAIProvider(settings)
    return MockProvider(faults=settings.mock_faults)


@lru_cache
def get_provider() -> LLMProvider:
    return build_provider(get_settings())
