import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import LanguageCode

_DISALLOWED_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class TextCheckRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    language: LanguageCode = "en"
    contribute: bool = False

    @field_validator("text")
    @classmethod
    def _reject_control_chars(cls, value: str) -> str:
        if _DISALLOWED_CONTROL_RE.search(value):
            raise ValueError("Input contains unsupported control characters")
        stripped = value.strip()
        if not stripped:
            raise ValueError("Input text cannot be blank")
        return stripped


class URLCheckRequest(BaseModel):
    url: str = Field(min_length=4, max_length=2048)
    language: LanguageCode = "en"

    @field_validator("url")
    @classmethod
    def _validate_url_chars(cls, value: str) -> str:
        if _DISALLOWED_CONTROL_RE.search(value):
            raise ValueError("URL contains unsupported control characters")
        stripped = value.strip()
        if not stripped.lower().startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return stripped


class FindingOut(BaseModel):
    indicator: str
    category: str
    severity: Literal["low", "medium", "high", "critical"]
    confidence: float
    source: str
    evidence_masked: str
    explanation: str
    explanation_key: str
    action_key: str


class CheckResultResponse(BaseModel):
    id: UUID
    input_type: Literal["text", "url", "image"]
    status: Literal["queued", "processing", "completed", "failed"]
    verdict: (
        Literal[
            "HIGH_RISK",
            "LOOKS_SUSPICIOUS",
            "NO_OBVIOUS_RED_FLAGS",
            "UNABLE_TO_DETERMINE",
        ]
        | None
    ) = None
    language: LanguageCode
    headline: str | None = None
    explanation: str | None = None
    findings: list[FindingOut] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
    disclaimer: str | None = None
    checks_performed: list[str] = Field(default_factory=list)
    checks_not_performed: list[str] = Field(default_factory=list)
    ocr_confidence: float | None = None
    processing_ms: int | None = None
    created_at: datetime


class AsyncCheckAcceptedResponse(BaseModel):
    check_id: UUID
    status: Literal["queued", "processing"]
    poll_after_ms: int = 800


class CheckSummaryOut(BaseModel):
    id: UUID
    input_type: str
    status: str
    verdict: str | None
    language: str
    headline: str | None
    finding_count: int
    created_at: datetime


class CheckHistoryResponse(BaseModel):
    items: list[CheckSummaryOut]
    next_cursor: str | None = None
