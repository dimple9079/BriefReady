"""Centralised, environment-based configuration."""

from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "BriefReady API"
    environment: str = Field(default="development", description="development | test | production")
    api_version: str = "1.0.0"

    # Database. SQLite for local development, PostgreSQL in production.
    database_url: str = f"sqlite+aiosqlite:///{BACKEND_DIR / 'briefready.db'}"
    db_auto_create: bool = True  # dev convenience; production runs `alembic upgrade head`
    db_echo: bool = False

    # Security
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 24
    password_hash_iterations: int = 310_000
    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    max_request_bytes: int = 2 * 1024 * 1024  # a full analysis snapshot at maximum input size fits comfortably
    demo_access_enabled: bool = True

    # Input limits (documented in docs/API_CONTRACT.md)
    max_messages: int = 200
    max_message_chars: int = 5_000
    max_conversation_chars: int = 50_000
    max_findings: int = 500

    # Optional LLM (OpenAI-compatible). Disabled unless all are set.
    llm_api_key: str | None = None
    llm_base_url: str | None = None
    llm_model: str | None = None
    llm_timeout_seconds: float = 20.0
    llm_max_retries: int = 1

    # Webhooks
    webhook_timeout_seconds: float = 5.0
    webhook_max_attempts: int = 3
    webhook_allow_private_targets: bool = False

    share_link_default_days: int = 30
    lexicon_dir: Path = BACKEND_DIR / "app" / "engines" / "lexicons"

    @field_validator("database_url")
    @classmethod
    def _normalise_db_url(cls, v: str) -> str:
        # Hosting providers often expose postgres:// URLs; use the async driver.
        if v.startswith("postgres://"):
            v = "postgresql://" + v[len("postgres://"):]
        if v.startswith("postgresql://"):
            v = "postgresql+asyncpg://" + v[len("postgresql://"):]
        if v.startswith("sqlite:///"):
            v = "sqlite+aiosqlite:///" + v[len("sqlite:///"):]
        return v

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def llm_partially_configured(self) -> bool:
        return bool(self.llm_base_url or self.llm_model or self.llm_api_key)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def resolved_jwt_secret(self) -> str:
        if self.jwt_secret:
            return self.jwt_secret
        if self.is_production:
            raise RuntimeError("JWT_SECRET must be set in production.")
        return _DEV_SECRET


_DEV_SECRET = secrets.token_urlsafe(48)


@lru_cache
def get_settings() -> Settings:
    return Settings()
