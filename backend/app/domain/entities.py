from dataclasses import dataclass
from typing import Literal

IndicatorType = Literal["url", "phone", "upi", "domain", "brand"]


@dataclass(frozen=True, slots=True)
class ExtractedIndicator:
    """Normalized entity ready for HMAC hashing and masked persistence."""

    type: IndicatorType
    raw_value: str
    masked_value: str


@dataclass(frozen=True, slots=True)
class NormalizedInput:
    """Pure normalized representation of user-submitted content."""

    raw_length: int
    normalized_text: str
    lowercased_text: str
    urls: tuple[str, ...]
    domains: tuple[str, ...]
    phones: tuple[str, ...]
    upi_ids: tuple[str, ...]
    amounts: tuple[str, ...]
    brands: tuple[str, ...]
    urgency_phrases: tuple[str, ...]
    indicators: tuple[ExtractedIndicator, ...]
