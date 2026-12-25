"""A stand-in for tests and load tests. It needs no network and always gives the same output."""

import re
from hashlib import sha256

from pydantic import BaseModel

from app.config import settings
from app.providers.base import Generation


class FakeProvider:
    model = "fake"

    def __init__(self, replies: list[str] | None = None) -> None:
        self.replies = list(replies or [])  # handed out in order, one per generate() call
        self.prompts: list[str] = []  # what we were asked, so tests can look
        self.systems: list[str] = []

    def embed(self, texts: list[str], for_query: bool = False) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> list[float]:
        # Each word switches on one position, so texts that share words get similar vectors.
        # Unlike a real model, it knows nothing about meaning.
        vector = [0.0] * settings.embedding_dim
        for word in re.findall(r"\w+", text.lower()):
            position = int(sha256(word.encode()).hexdigest(), 16) % settings.embedding_dim
            vector[position] += 1.0
        return vector if any(vector) else [1.0] * settings.embedding_dim

    def generate(
        self, prompt: str, schema: type[BaseModel] | None = None, system: str = ""
    ) -> Generation:
        self.prompts.append(prompt)
        self.systems.append(system)
        if self.replies:
            text = self.replies.pop(0)
        else:
            # Default for load tests: cite the first source in the prompt.
            label = re.search(r"\[[^\]]+, p\. \d+\]", prompt)
            text = f"This is a fake answer {label.group()}." if label else "NOT_IN_DOCUMENTS"
        return Generation(text, len(prompt.split()), len(text.split()))
