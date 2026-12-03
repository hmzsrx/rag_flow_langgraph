"""Application settings loaded from environment variables and ``.env``.

All configuration lives here. Modules must not call ``os.getenv`` directly.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.exceptions import ConfigurationError

STANDARD_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


class Settings(BaseSettings):
    """Typed application configuration.

    Environment variable names match the field names case-insensitively,
    for example ``GROQ_API_KEY`` or ``CHROMA_DIR``.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "AI Job Assistant"
    app_version: str = "0.2.0"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False

    # Provider credentials
    groq_api_key: SecretStr | None = None
    google_api_key: SecretStr | None = None
    exa_api_key: SecretStr | None = None

    # Models
    groq_model: str = "openai/gpt-oss-120b"
    embedding_model: str = "gemini-embedding-001"
    groq_timeout_seconds: float = 60.0
    groq_max_retries: int = 1

    # Storage (relative paths resolve against ``DATA_DIR``)
    data_dir: Path = Path(".")
    chroma_dir: Path = Path("chroma_db")
    chroma_collection: str = "website_rag"
    thread_db_path: Path = Path("app_state.sqlite")
    checkpoint_db_path: Path = Path("checkpoints.sqlite")

    # Retrieval and ingestion
    chunk_size: int = 1000
    chunk_overlap: int = 150
    retrieval_top_k: int = 3
    embedding_max_texts_per_minute: int = 90
    embedding_batch_size: int = 90
    embedding_max_retries: int = 6

    # Request limits
    max_pdf_bytes: int = 10 * 1024 * 1024
    scrape_timeout_seconds: float = 20.0
    scrape_max_bytes: int = 5 * 1024 * 1024
    allow_private_urls: bool = False

    # Logging
    log_level: str = "INFO"
    log_json: bool = False
    log_file: Path | None = None
    stream_console: bool = True

    # Security
    cors_origins: list[str] = Field(default_factory=list)
    api_token: SecretStr | None = None

    @field_validator(
        "groq_api_key",
        "google_api_key",
        "exa_api_key",
        "api_token",
        mode="before",
    )
    @classmethod
    def _empty_secret_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("log_file", mode="before")
    @classmethod
    def _empty_path_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("log_level")
    @classmethod
    def _normalize_log_level(cls, value: str) -> str:
        level = value.upper()
        if level not in STANDARD_LOG_LEVELS:
            raise ValueError(f"log_level must be one of {sorted(STANDARD_LOG_LEVELS)}.")
        return level

    @model_validator(mode="after")
    def _validate_ranges(self) -> Settings:
        if self.chunk_size <= 0:
            raise ValueError("chunk_size must be greater than zero.")
        if not 0 <= self.chunk_overlap < self.chunk_size:
            raise ValueError("chunk_overlap must be >= 0 and < chunk_size.")
        if self.retrieval_top_k <= 0:
            raise ValueError("retrieval_top_k must be greater than zero.")
        if self.embedding_max_texts_per_minute <= 0:
            raise ValueError(
                "embedding_max_texts_per_minute must be greater than zero."
            )
        if self.embedding_batch_size <= 0:
            raise ValueError("embedding_batch_size must be greater than zero.")
        if self.max_pdf_bytes <= 0:
            raise ValueError("max_pdf_bytes must be greater than zero.")
        if self.scrape_timeout_seconds <= 0:
            raise ValueError("scrape_timeout_seconds must be greater than zero.")
        if self.scrape_max_bytes <= 0:
            raise ValueError("scrape_max_bytes must be greater than zero.")
        if self.groq_timeout_seconds <= 0:
            raise ValueError("groq_timeout_seconds must be greater than zero.")
        return self

    @property
    def resolved_data_dir(self) -> Path:
        return self.data_dir.expanduser().resolve()

    def _resolve(self, path: Path) -> Path:
        if path.is_absolute():
            return path
        return (self.resolved_data_dir / path).resolve()

    @property
    def chroma_path(self) -> Path:
        return self._resolve(self.chroma_dir)

    @property
    def thread_db(self) -> Path:
        return self._resolve(self.thread_db_path)

    @property
    def checkpoint_db(self) -> Path:
        return self._resolve(self.checkpoint_db_path)

    @property
    def resolved_log_file(self) -> Path | None:
        if self.log_file is None:
            return None
        return self._resolve(self.log_file)

    def require_secret(
        self, field_name: Literal["groq_api_key", "google_api_key"]
    ) -> str:
        """Return a required secret or fail with a clear configuration error."""
        value = getattr(self, field_name)
        if value is None:
            env_name = field_name.upper()
            raise ConfigurationError(
                f"{env_name} is not configured. "
                "Add it to your environment or .env file."
            )
        return value.get_secret_value()

    def optional_secret(self, field_name: Literal["exa_api_key"]) -> str | None:
        value = getattr(self, field_name)
        return value.get_secret_value() if value is not None else None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Process-wide settings singleton."""
    return Settings()
