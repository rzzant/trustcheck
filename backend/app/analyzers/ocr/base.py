from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class OCRResult:
    """Extracted text and mean word confidence (0.0 - 1.0)."""

    text: str
    confidence: float
    languages: str


class OCRProvider(Protocol):
    """Interface for image OCR backends so Tesseract can be swapped or faked in tests."""

    async def extract_text(self, clean_png_bytes: bytes) -> OCRResult: ...
