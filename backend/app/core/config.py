from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "TrustCheck"
    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    # Database & Redis
    database_url: str = "postgresql+asyncpg://trustcheck:trustcheck_dev_pw@postgres:5432/trustcheck"
    redis_url: str = "redis://redis:6379/0"

    # Security
    jwt_secret_key: str = Field(
        default="dev-only-change-me-32-bytes-minimum-secret",
        min_length=32,
    )
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 30
    indicator_pepper: str = Field(
        default="dev-only-hmac-pepper-change-in-production",
        min_length=16,
    )
    metrics_token: str = "dev-metrics-token"  # noqa: S105

    # CORS
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:8081",
            "http://localhost:19006",
            "http://localhost:3000",
            "http://localhost:3001",
        ]
    )

    # Detection budgets & aggregator thresholds (config-driven, not hardcoded in logic)
    analyzer_timeout_seconds: float = 2.5
    sync_check_budget_seconds: float = 7.5
    check_retention_days: int = 90
    min_normalized_text_length: int = 6
    min_ocr_confidence: float = 0.60
    high_risk_confidence_threshold: float = 0.80
    suspicious_medium_weight_threshold: float = 1.0
    medium_severity_weight: float = 0.6
    low_severity_weight: float = 0.2

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, v: object) -> object:
        if isinstance(v, str):
            stripped = v.strip()
            if stripped.startswith("["):
                import json

                return json.loads(stripped)
            return [item.strip() for item in stripped.split(",") if item.strip()]
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
