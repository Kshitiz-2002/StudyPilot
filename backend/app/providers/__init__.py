"""Pick the AI provider named in the settings."""

from functools import lru_cache

from app.config import settings
from app.providers.base import LLMProvider
from app.providers.fake import FakeProvider
from app.providers.gemini import GeminiProvider


@lru_cache  # one shared provider, so its network connections are reused
def get_provider() -> LLMProvider:
    if settings.llm_provider == "fake":
        return FakeProvider()
    return GeminiProvider()
