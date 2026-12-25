"""The only things the app needs from an AI provider."""

from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel


@dataclass
class Generation:
    text: str  # JSON when a schema was given
    prompt_tokens: int
    completion_tokens: int


@dataclass
class Usage:
    """Adds up the tokens of several calls."""

    prompt_tokens: int = 0
    completion_tokens: int = 0

    def add(self, reply: Generation) -> None:
        self.prompt_tokens += reply.prompt_tokens
        self.completion_tokens += reply.completion_tokens

    @property
    def total(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class ProviderError(Exception):
    """The provider failed: no key, no network, over quota, or an empty reply."""


class LLMProvider(Protocol):
    """Anything with these methods works. Classes don't need to inherit from this."""

    model: str

    def embed(self, texts: list[str], for_query: bool = False) -> list[list[float]]:
        """Turn each text into a vector. Questions and documents are embedded differently."""
        ...

    def generate(
        self, prompt: str, schema: type[BaseModel] | None = None, system: str = ""
    ) -> Generation:
        """Write text, or JSON that should match `schema`. `system` holds our own rules."""
        ...
