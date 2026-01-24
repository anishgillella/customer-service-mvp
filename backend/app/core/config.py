"""
Application configuration using Pydantic Settings.
All settings are loaded from environment variables.
"""

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App settings
    app_name: str = "Humoniq"
    app_version: str = "0.1.0"
    debug: bool = False
    environment: Literal["development", "staging", "production"] = "development"

    # API settings
    api_v1_prefix: str = "/api/v1"

    # Database (Supabase PostgreSQL)
    database_url: str

    @field_validator("database_url", mode="before")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        """Ensure async driver is used for SQLAlchemy."""
        if v.startswith("postgres://"):
            v = v.replace("postgres://", "postgresql+asyncpg://", 1)
        elif v.startswith("postgresql://") and "asyncpg" not in v:
            v = v.replace("postgresql://", "postgresql+asyncpg://", 1)
        return v

    # Redis (optional for now)
    redis_url: str = "redis://localhost:6379/0"

    # JWT settings
    jwt_secret_key: str = "change-me-in-production-use-a-strong-secret-key"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7

    # Password settings
    password_min_length: int = 8
    password_max_login_attempts: int = 5
    password_lockout_minutes: int = 15

    # CORS settings
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # External services (optional - will be used in later phases)
    openrouter_api_key: str = ""
    vapi_api_key: str = ""
    mem0_api_key: str = ""
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
