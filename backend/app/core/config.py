from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_JWT_SECRET = "dev-only-change-me-32-bytes-minimum-secret"  # noqa: S105
_DEV_INDICATOR_PEPPER = "dev-only-hmac-pepper-change-in-production"
_DEV_METRICS_TOKEN = "dev-metrics-token"  # noqa: S105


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
    jwt_secret_key: str = Field(default=_DEV_JWT_SECRET, min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 30
    indicator_pepper: str = Field(default=_DEV_INDICATOR_PEPPER, min_length=16)
    metrics_token: str = _DEV_METRICS_TOKEN

    # CORS & Reverse Proxy
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:8081",
            "http://localhost:19006",
            "http://localhost:3000",
            "http://localhost:3001",
        ]
    )
    trust_proxy_headers: bool = True
    trusted_proxy_hops: int = Field(default=1, ge=1, le=5)

    # Worker & Queue Tuning
    run_embedded_worker: bool = False
    arq_max_jobs: int = Field(default=1, ge=1, le=20)
    arq_poll_delay_seconds: float = Field(default=0.5, ge=0.1, le=60.0)
    arq_heartbeat_interval_seconds: int = Field(default=30, ge=5, le=300)

    # Redis Sliding-Window Rate Limits
    rate_limit_guest_max: int = Field(default=10, ge=1)
    rate_limit_guest_window_seconds: int = Field(default=3600, ge=1)
    rate_limit_login_max: int = Field(default=10, ge=1)
    rate_limit_login_window_seconds: int = Field(default=900, ge=1)
    rate_limit_check_guest_max: int = Field(default=20, ge=1)
    rate_limit_check_user_max: int = Field(default=60, ge=1)
    rate_limit_check_window_seconds: int = Field(default=3600, ge=1)
    rate_limit_image_guest_max: int = Field(default=10, ge=1)
    rate_limit_image_user_max: int = Field(default=30, ge=1)
    rate_limit_image_window_seconds: int = Field(default=3600, ge=1)

    # Detection budgets & aggregator thresholds (config-driven, not hardcoded in logic)
    analyzer_timeout_seconds: float = 2.5
    sync_check_budget_seconds: float = 7.5
    check_retention_days: int = 90
    min_normalized_text_length: int = 6
    min_ocr_confidence: float = 0.60
    high_risk_confidence_threshold: float = 0.80
    suspicious_medium_weight_threshold: float = 0.75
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

    @model_validator(mode="after")
    def _enforce_production_security(self) -> Self:
        if self.environment != "production":
            return self

        if self.jwt_secret_key == _DEV_JWT_SECRET:
            raise ValueError("JWT_SECRET_KEY must not use the development default in production")
        if self.indicator_pepper == _DEV_INDICATOR_PEPPER:
            raise ValueError("INDICATOR_PEPPER must not use the development default in production")
        if not self.metrics_token.strip() or self.metrics_token == _DEV_METRICS_TOKEN:
            raise ValueError("METRICS_TOKEN must be a strong non-default secret in production")
        if not self.cors_origins:
            raise ValueError("CORS_ORIGINS must define at least one allowed origin in production")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
