"""Generator agent: produces raw text only. It never decides whether output is accepted."""
from collections.abc import Iterator

from app.services.llm import LLMProvider


class GeneratorAgent:
    def __init__(self, provider: LLMProvider, temperature: float):
        self.provider, self.temperature = provider, temperature

    @property
    def metadata(self) -> dict:
        return {"provider": self.provider.name, "model": self.provider.model, "temperature": self.temperature}

    def generate(self, messages: list[dict]) -> str:
        return self.provider.complete(messages, self.temperature)

    def stream(self, messages: list[dict]) -> Iterator[str]:
        yield from self.provider.stream(messages, self.temperature)
