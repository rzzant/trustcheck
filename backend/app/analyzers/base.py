import asyncio
import time
from typing import Protocol

from app.core.logging import get_logger
from app.core.metrics import ANALYZER_DURATION_SECONDS
from app.domain.entities import NormalizedInput
from app.domain.verdict import AnalyzerResult, AnalyzerSource, AnalyzerStatus, Finding

logger = get_logger(__name__)


class BaseAnalyzer(Protocol):
    """Protocol implemented by all detection analyzers (rules, URL, ML, fingerprint)."""

    name: str
    source: AnalyzerSource

    async def analyze(self, normalized: NormalizedInput) -> list[Finding]:
        """Run detection against normalized input and return structured findings."""
        ...


async def _run_single_analyzer(
    analyzer: BaseAnalyzer,
    normalized: NormalizedInput,
    timeout_seconds: float,
) -> AnalyzerResult:
    started = time.perf_counter()
    try:
        findings = await asyncio.wait_for(
            analyzer.analyze(normalized),
            timeout=timeout_seconds,
        )
        elapsed = time.perf_counter() - started
        ANALYZER_DURATION_SECONDS.labels(
            analyzer=analyzer.name, status=AnalyzerStatus.COMPLETED.value
        ).observe(elapsed)
        return AnalyzerResult(
            name=analyzer.name,
            source=analyzer.source,
            status=AnalyzerStatus.COMPLETED,
            findings=tuple(findings),
            duration_ms=int(elapsed * 1000),
        )
    except TimeoutError:
        elapsed = time.perf_counter() - started
        ANALYZER_DURATION_SECONDS.labels(
            analyzer=analyzer.name, status=AnalyzerStatus.ANALYZER_UNAVAILABLE.value
        ).observe(elapsed)
        logger.warning("analyzer_timeout", analyzer=analyzer.name, timeout_seconds=timeout_seconds)
        return AnalyzerResult(
            name=analyzer.name,
            source=analyzer.source,
            status=AnalyzerStatus.ANALYZER_UNAVAILABLE,
            duration_ms=int(elapsed * 1000),
            error_reason="timeout",
        )
    except Exception as exc:  # noqa: BLE001
        elapsed = time.perf_counter() - started
        ANALYZER_DURATION_SECONDS.labels(
            analyzer=analyzer.name, status=AnalyzerStatus.ANALYZER_UNAVAILABLE.value
        ).observe(elapsed)
        logger.error(
            "analyzer_failed",
            analyzer=analyzer.name,
            exc_type=type(exc).__name__,
        )
        return AnalyzerResult(
            name=analyzer.name,
            source=analyzer.source,
            status=AnalyzerStatus.ANALYZER_UNAVAILABLE,
            duration_ms=int(elapsed * 1000),
            error_reason="execution_error",
        )


async def run_analyzers_concurrently(
    analyzers: list[BaseAnalyzer],
    normalized: NormalizedInput,
    timeout_seconds: float,
) -> list[AnalyzerResult]:
    """Execute all analyzers concurrently with independent timeout/failure isolation."""
    if not analyzers:
        return []
    tasks = [_run_single_analyzer(a, normalized, timeout_seconds) for a in analyzers]
    return list(await asyncio.gather(*tasks))
