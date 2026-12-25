"""App settings, read from environment variables or the project's .env file."""

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Each field is filled from the environment variable with the same name."""

    # Real environment variables win over .env, so production doesn't need the file.
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", env_ignore_empty=True)

    postgres_user: str
    postgres_password: SecretStr  # prints as ********** so it can't leak into logs
    postgres_db: str
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432

    # Signs login tokens. Anyone who knows it can log in as any user.
    jwt_secret: SecretStr = Field(min_length=32)
    jwt_minutes: int = 60

    # "fake" gives canned answers without network access. For tests and load tests only.
    llm_provider: Literal["gemini", "fake"] = "gemini"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"

    # The address users reach the app at. MCP requests for other hosts are refused.
    public_host: str = "localhost:8000"

    llm_requests_per_minute: int = 20  # per user

    # Limits for one agent run
    agent_max_steps: int = 8
    agent_max_tokens: int = 30_000
    agent_max_seconds: float = 60

    # Paid prices for gemini-3.5-flash-lite in US dollars. Change them together with the model.
    input_price_per_million: float = 0.30
    output_price_per_million: float = 2.50

    # Optional. Without both keys, tracing is off.
    langfuse_public_key: str | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_base_url: str = "https://cloud.langfuse.com"

    # Must match the size of the vector column in the database.
    embedding_dim: int = 768

    @property
    def database_url(self) -> URL:
        """Build the address SQLAlchemy connects to."""
        # URL.create escapes characters such as @ or / that would break a plain string.
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


# Created on import, so a missing variable stops the app at startup, not mid-request.
settings = Settings()
