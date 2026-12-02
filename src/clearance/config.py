"""Settings, read from the environment or a .env file."""

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Width of chunks.embedding (voyage-4-lite / voyage-4-nano). Fixed in the schema: changing it
# needs a migration, so it is a constant rather than an environment setting.
EMBEDDING_DIM = 1024


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://clearance:clearance@localhost:5432/clearance"
    # HS256 needs at least 32 bytes of key (RFC 7518, section 3.2).
    jwt_secret: str = Field(default="dev-only-change-me-32-bytes-or-more", min_length=32)
    anthropic_api_key: str | None = None
    voyage_api_key: str | None = None
    # Which embedder builds and queries the index. `fake` needs no key or model, so it is the
    # default for tests and CI; use `voyage` or `local` for real search quality.
    embedder: Literal["voyage", "local", "fake"] = "fake"
    claude_model: str = "claude-haiku-5-5"
    max_tool_calls: int = 8


settings = Settings()
