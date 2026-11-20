"""Settings, read from the environment or a .env file."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://clearance:clearance@localhost:5432/clearance"
    jwt_secret: str = "dev-only-change-me"
    anthropic_api_key: str | None = None
    voyage_api_key: str | None = None
    claude_model: str = "claude-haiku-5-5"
    max_tool_calls: int = 8


settings = Settings()
