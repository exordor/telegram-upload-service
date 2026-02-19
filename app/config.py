"""Configuration settings for Telegram Upload Service."""

import json
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "telegram-upload-service"
    DEBUG: bool = False

    # File handling
    ALLOWED_FILE_DIRS: list[str] = Field(
        default_factory=lambda: ["/data/downloads", "/tmp/uploads"],
        description="List of directories allowed for local file access"
    )

    # Database
    DATABASE_URL: str = "sqlite:///data/app.db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Celery
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "db+sqlite:///data/celery_results.db"

    # Telegram Bot API Server
    TELEGRAM_API_URL: str = "http://localhost:8081"

    # Retry Settings
    MAX_RETRIES: int = 3
    RETRY_DELAY: int = 60  # seconds
    RETRY_BACKOFF: float = 2.0  # exponential backoff multiplier

    # File limits
    MAX_FILE_SIZE: int = 2 * 1024 * 1024 * 1024  # 2GB in bytes
    MAX_ALBUM_SIZE: int = 10  # Maximum files in an album

    @classmethod
    def parse_allowed_dirs(cls, v: str | list[str]) -> list[str]:
        """Parse ALLOWED_FILE_DIRS from string or list."""
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return [d.strip() for d in v.split(",") if d.strip()]
        return v


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
