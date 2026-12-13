import logging
import re
import sys
from contextvars import ContextVar
from typing import Any

import structlog

request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)

_PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+?91[\s\-]?)?[6-9](?:\d{4}[\s\-]?\d{5}|\d{2}[\s\-]?\d{3}[\s\-]?\d{4}|\d{3}[\s\-]?\d{6}|\d{3}[\s\-]?\d{3}[\s\-]?\d{3})(?!\d)"
)
_UPI_PATTERN = re.compile(r"\b[a-zA-Z0-9.\-_]{2,}@[a-zA-Z0-9]{2,}\b")
_URL_PATTERN = re.compile(r"https?://[^\s]+", re.IGNORECASE)
_BEARER_PATTERN = re.compile(r"Bearer\s+[A-Za-z0-9\-_\.]+", re.IGNORECASE)

_SENSITIVE_KEYS = frozenset(
    {
        "text",
        "raw_text",
        "password",
        "password_hash",
        "refresh_token",
        "access_token",
        "authorization",
        "phone",
        "upi",
        "url",
        "email",
    }
)


def scrub_pii_string(value: str) -> str:
    """Redact accidental PII patterns before anything reaches log sinks."""
    scrubbed = _BEARER_PATTERN.sub("Bearer [REDACTED]", value)
    scrubbed = _URL_PATTERN.sub("[URL_REDACTED]", scrubbed)
    scrubbed = _UPI_PATTERN.sub("[UPI_REDACTED]", scrubbed)
    scrubbed = _PHONE_PATTERN.sub("[PHONE_REDACTED]", scrubbed)
    return scrubbed


def _scrub_value(value: Any) -> Any:
    if isinstance(value, str):
        return scrub_pii_string(value)
    if isinstance(value, dict):
        return _scrub_dict(value)
    if isinstance(value, list):
        return [_scrub_value(item) for item in value]
    return value


def _scrub_dict(data: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for key, val in data.items():
        if key.lower() in _SENSITIVE_KEYS:
            cleaned[key] = "[REDACTED]"
        else:
            cleaned[key] = _scrub_value(val)
    return cleaned


def _add_request_context(
    _logger: Any, _method_name: str, event_dict: structlog.types.EventDict
) -> structlog.types.EventDict:
    req_id = request_id_ctx.get()
    if req_id and "request_id" not in event_dict:
        event_dict["request_id"] = req_id
    return _scrub_dict(dict(event_dict))


def configure_logging(log_level: str = "INFO") -> None:
    """Configure structured JSON logging with automatic PII scrubbing."""
    level = getattr(logging, log_level.upper(), logging.INFO)
    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        _add_request_context,
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(),
    ]

    structlog.configure(
        processors=shared_processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)

    # Suppress verbose SQL/HTTP logs that could echo request payloads
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a bound structlog logger."""
    return structlog.get_logger(name)  # type: ignore[no-any-return]
