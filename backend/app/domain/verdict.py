from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class Verdict(StrEnum):
    HIGH_RISK = "HIGH_RISK"
    LOOKS_SUSPICIOUS = "LOOKS_SUSPICIOUS"
    NO_OBVIOUS_RED_FLAGS = "NO_OBVIOUS_RED_FLAGS"
    UNABLE_TO_DETERMINE = "UNABLE_TO_DETERMINE"


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AnalyzerSource(StrEnum):
    RULES = "rules"
    ML = "ml"
    URL = "url"
    FINGERPRINT = "fingerprint"
    OCR = "ocr"


class AnalyzerStatus(StrEnum):
    COMPLETED = "completed"
    ANALYZER_UNAVAILABLE = "analyzer_unavailable"
    NOT_CHECKED = "not_checked"


@dataclass(frozen=True, slots=True)
class Finding:
    """Single concrete piece of evidence produced by an analyzer."""

    indicator: str
    category: str
    evidence: str
    severity: Severity
    confidence: float
    explanation_key: str
    recommended_action_key: str
    source: AnalyzerSource
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AnalyzerResult:
    """Outcome of running one analyzer with timeout/failure isolation."""

    name: str
    source: AnalyzerSource
    status: AnalyzerStatus
    findings: tuple[Finding, ...] = ()
    duration_ms: int = 0
    error_reason: str | None = None
