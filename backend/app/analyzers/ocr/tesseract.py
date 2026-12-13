import asyncio
import io

import pytesseract
from PIL import Image, ImageOps

from app.analyzers.ocr.base import OCRResult

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_OCR_DIMENSION = 2400  # Bound decoded pixel buffer so OCR peak RAM stays well under 512 MiB
Image.MAX_IMAGE_PIXELS = 25_000_000  # Decompression-bomb guard


class InvalidImageError(ValueError):
    """Raised when uploaded bytes are not a valid JPEG/PNG/WEBP image."""


def detect_image_magic(data: bytes) -> str | None:
    """Verify image type purely via magic bytes, never trusting extension or MIME header."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def validate_and_sanitize_image(raw_bytes: bytes) -> bytes:
    """Validate magic bytes, guard against decompression bombs, and strip EXIF/metadata."""
    if not raw_bytes:
        raise InvalidImageError("Empty image upload")
    if len(raw_bytes) > MAX_IMAGE_BYTES:
        raise InvalidImageError("Image exceeds 5 MB limit")
    if detect_image_magic(raw_bytes) is None:
        raise InvalidImageError("Unsupported file format; upload JPEG, PNG, or WEBP")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            normalized = ImageOps.exif_transpose(img).convert("RGB")
            if max(normalized.size) > MAX_OCR_DIMENSION:
                normalized.thumbnail(
                    (MAX_OCR_DIMENSION, MAX_OCR_DIMENSION),
                    Image.Resampling.LANCZOS,
                )
            out = io.BytesIO()
            # Re-encoding strips all EXIF, ICC, and embedded metadata chunks
            normalized.save(out, format="PNG", optimize=True)
            return out.getvalue()
    except Image.DecompressionBombError as exc:
        raise InvalidImageError("Image resolution exceeds safe limits") from exc
    except Exception as exc:
        raise InvalidImageError("Corrupted or unreadable image file") from exc


def _run_tesseract_sync(clean_png_bytes: bytes, languages: str) -> OCRResult:
    with Image.open(io.BytesIO(clean_png_bytes)) as img:
        prepared = ImageOps.autocontrast(img.convert("L"))
        width, height = prepared.size
        if max(width, height) < 1200:
            scale = min(2.0, MAX_OCR_DIMENSION / max(width, height))
            prepared = prepared.resize(
                (max(1, int(width * scale)), max(1, int(height * scale))),
                Image.Resampling.LANCZOS,
            )
        data = pytesseract.image_to_data(
            prepared,
            lang=languages,
            output_type=pytesseract.Output.DICT,
        )

    words: list[str] = []
    confidences: list[float] = []
    for raw_word, raw_conf in zip(data.get("text", []), data.get("conf", []), strict=False):
        word = str(raw_word).strip()
        if not word:
            continue
        words.append(word)
        try:
            conf_val = float(raw_conf)
        except (TypeError, ValueError):
            conf_val = -1.0
        if conf_val >= 0:
            confidences.append(conf_val / 100.0)

    mean_conf = round(sum(confidences) / len(confidences), 3) if confidences else 0.0
    return OCRResult(
        text=" ".join(words).strip(),
        confidence=mean_conf,
        languages=languages,
    )


class TesseractOCRProvider:
    """Tesseract OCR adapter supporting English and Hindi (Devanagari)."""

    def __init__(self, languages: str = "eng+hin") -> None:
        self._languages = languages

    async def extract_text(self, clean_png_bytes: bytes) -> OCRResult:
        return await asyncio.to_thread(_run_tesseract_sync, clean_png_bytes, self._languages)
