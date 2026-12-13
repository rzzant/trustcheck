import base64
import time
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from arq.connections import ArqRedis
from fastapi import status
from redis.asyncio import Redis
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.analyzers.base import BaseAnalyzer, run_analyzers_concurrently
from app.analyzers.ocr.base import OCRResult
from app.analyzers.url.analyzer import URLIntelligenceAnalyzer
from app.analyzers.url.ssrf import UnsafeURLError, validate_and_normalize_url
from app.core.config import Settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.core.metrics import CHECKS_TOTAL
from app.core.security import hmac_sha256_hex
from app.domain.aggregator import AggregatorConfig, aggregate_findings
from app.domain.entities import NormalizedInput
from app.domain.normalizer import mask_url, normalize_and_extract
from app.domain.verdict import AnalyzerResult, AnalyzerStatus, Verdict
from app.infra.llm.base import ExplanationProvider
from app.models.check import Check
from app.models.finding import FindingRecord
from app.models.indicator import IndicatorRecord
from app.models.user import User
from app.schemas.check import (
    AsyncCheckAcceptedResponse,
    CheckHistoryResponse,
    CheckResultResponse,
    CheckSummaryOut,
    FindingOut,
)
from app.schemas.common import LanguageCode

logger = get_logger(__name__)

OCR_TMP_KEY_PREFIX = "trustcheck:ocr:tmp:"

_TEXT_NOT_PERFORMED: tuple[str, ...] = (
    "url_reputation (not_checked: no API key configured)",
    "ml_classifier (not_checked)",
    "simhash_campaign (not_checked)",
)
_URL_NOT_PERFORMED: tuple[str, ...] = (
    "url_reputation (not_checked: no API key configured)",
    "text_rules (not_applicable)",
    "ml_classifier (not_checked)",
)


def _encode_cursor(created_at: datetime, check_id: UUID) -> str:
    raw = f"{created_at.isoformat()}|{check_id}"
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")


def _decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        decoded = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        ts_str, id_str = decoded.split("|", 1)
        return datetime.fromisoformat(ts_str), UUID(id_str)
    except Exception as exc:
        raise AppError(
            code="INVALID_CURSOR",
            message="Invalid pagination cursor",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        ) from exc


def _coerce_lang(raw_lang: str) -> LanguageCode:
    if raw_lang == "hi":
        return "hi"
    if raw_lang == "hinglish":
        return "hinglish"
    return "en"


class CheckService:
    """Orchestrates normalization, concurrent analysis, aggregation, and persistence."""

    def __init__(
        self,
        *,
        settings: Settings,
        analyzers: list[BaseAnalyzer],
        url_analyzer: URLIntelligenceAnalyzer,
        explainer: ExplanationProvider,
    ) -> None:
        self._settings = settings
        self._analyzers = analyzers
        self._url_analyzer = url_analyzer
        self._explainer = explainer
        self._aggregator_config = AggregatorConfig(
            min_normalized_text_length=settings.min_normalized_text_length,
            min_ocr_confidence=settings.min_ocr_confidence,
            high_risk_confidence_threshold=settings.high_risk_confidence_threshold,
            suspicious_medium_weight_threshold=settings.suspicious_medium_weight_threshold,
            medium_severity_weight=settings.medium_severity_weight,
            low_severity_weight=settings.low_severity_weight,
        )

    async def _persist_completed_check(
        self,
        session: AsyncSession,
        *,
        check_row: Check,
        normalized: NormalizedInput,
        analyzer_results: list[AnalyzerResult],
        language: LanguageCode,
        started: float,
        ocr_confidence: float | None = None,
        planned_not_performed: tuple[str, ...] = _TEXT_NOT_PERFORMED,
    ) -> CheckResultResponse:
        outcome = aggregate_findings(
            normalized_text_length=len(normalized.normalized_text),
            analyzer_results=analyzer_results,
            config=self._aggregator_config,
            ocr_confidence=ocr_confidence,
            planned_not_performed=planned_not_performed,
        )

        rendered = await self._explainer.render(
            verdict=outcome.verdict,
            findings=outcome.findings,
            checks_performed=outcome.checks_performed,
            checks_not_performed=outcome.checks_not_performed,
            language=language,
        )

        processing_ms = int((time.perf_counter() - started) * 1000)
        check_row.status = "completed"
        check_row.verdict = outcome.verdict.value
        check_row.ocr_confidence = ocr_confidence
        check_row.headline = rendered.headline
        check_row.explanation = rendered.explanation
        check_row.next_steps = list(rendered.next_steps)
        check_row.checks_performed = list(outcome.checks_performed)
        check_row.checks_not_performed = list(outcome.checks_not_performed)
        check_row.processing_ms = processing_ms

        finding_outs: list[FindingOut] = []
        for finding in outcome.findings:
            exp_text = rendered.finding_explanations.get(
                finding.indicator,
                rendered.explanation,
            )
            session.add(
                FindingRecord(
                    check_id=check_row.id,
                    indicator=finding.indicator,
                    category=finding.category,
                    severity=finding.severity.value,
                    confidence=finding.confidence,
                    source=finding.source.value,
                    evidence_masked=finding.evidence,
                    explanation_key=finding.explanation_key,
                    action_key=finding.recommended_action_key,
                    metadata_json={**finding.metadata, "rendered_explanation": exp_text},
                )
            )
            finding_outs.append(
                FindingOut(
                    indicator=finding.indicator,
                    category=finding.category,
                    severity=finding.severity.value,
                    confidence=finding.confidence,
                    source=finding.source.value,
                    evidence_masked=finding.evidence,
                    explanation=exp_text,
                    explanation_key=finding.explanation_key,
                    action_key=finding.recommended_action_key,
                )
            )

        seen_indicator_keys: set[tuple[str, str]] = set()
        for ind in normalized.indicators:
            val_hash = hmac_sha256_hex(ind.raw_value, self._settings.indicator_pepper)
            dedup_key = (ind.type, val_hash)
            if dedup_key in seen_indicator_keys:
                continue
            seen_indicator_keys.add(dedup_key)
            session.add(
                IndicatorRecord(
                    check_id=check_row.id,
                    type=ind.type,
                    value_hash=val_hash,
                    value_masked=ind.masked_value,
                )
            )

        await session.commit()

        CHECKS_TOTAL.labels(
            input_type=check_row.input_type,
            verdict=outcome.verdict.value,
        ).inc()
        logger.info(
            "check_completed",
            check_id=str(check_row.id),
            user_id=str(check_row.user_id),
            input_type=check_row.input_type,
            verdict=outcome.verdict.value,
            finding_count=len(finding_outs),
            indicator_count=len(seen_indicator_keys),
            processing_ms=processing_ms,
        )

        return CheckResultResponse(
            id=check_row.id,
            input_type=check_row.input_type,
            status="completed",
            verdict=outcome.verdict.value,
            language=language,
            headline=rendered.headline,
            explanation=rendered.explanation,
            findings=finding_outs,
            next_steps=list(rendered.next_steps),
            disclaimer=rendered.disclaimer,
            checks_performed=list(outcome.checks_performed),
            checks_not_performed=list(outcome.checks_not_performed),
            ocr_confidence=ocr_confidence,
            processing_ms=processing_ms,
            created_at=check_row.created_at,
        )

    async def _find_by_idempotency_key(
        self,
        session: AsyncSession,
        *,
        user: User,
        idempotency_key: str | None,
    ) -> Check | None:
        if not idempotency_key:
            return None
        trimmed = idempotency_key[:128]
        return await session.scalar(
            select(Check).where(Check.user_id == user.id, Check.idempotency_key == trimmed)
        )

    async def check_text(
        self,
        session: AsyncSession,
        *,
        user: User,
        raw_text: str,
        language: LanguageCode,
        contribute: bool = False,
        idempotency_key: str | None = None,
    ) -> CheckResultResponse:
        existing = await self._find_by_idempotency_key(
            session, user=user, idempotency_key=idempotency_key
        )
        if existing is not None:
            return await self.get_check(session, check_id=existing.id, user=user)

        started = time.perf_counter()
        normalized = normalize_and_extract(raw_text)
        text_hash = hmac_sha256_hex(normalized.normalized_text, self._settings.indicator_pepper)

        analyzer_results = await run_analyzers_concurrently(
            self._analyzers,
            normalized,
            timeout_seconds=self._settings.analyzer_timeout_seconds,
        )

        expires_at = datetime.now(UTC) + timedelta(days=self._settings.check_retention_days)
        check_row = Check(
            user_id=user.id,
            input_type="text",
            status="processing",
            language=language,
            text_hash=text_hash,
            input_length=normalized.raw_length,
            expires_at=expires_at,
            idempotency_key=idempotency_key[:128] if idempotency_key else None,
            opted_in_contribution=contribute,
        )
        session.add(check_row)
        await session.flush()

        return await self._persist_completed_check(
            session,
            check_row=check_row,
            normalized=normalized,
            analyzer_results=analyzer_results,
            language=language,
            started=started,
            planned_not_performed=_TEXT_NOT_PERFORMED,
        )

    async def check_url(
        self,
        session: AsyncSession,
        *,
        user: User,
        raw_url: str,
        language: LanguageCode,
        idempotency_key: str | None = None,
    ) -> CheckResultResponse:
        existing = await self._find_by_idempotency_key(
            session, user=user, idempotency_key=idempotency_key
        )
        if existing is not None:
            return await self.get_check(session, check_id=existing.id, user=user)

        started = time.perf_counter()
        try:
            validated = validate_and_normalize_url(raw_url)
            target_url = validated.normalized_url
        except UnsafeURLError as exc:
            # Do not reject private/internal URLs silently—validate scheme errors as 422,
            # while private/SSRF URLs are explicitly analyzed & flagged as HIGH_RISK/HIGH
            if "http and https" in str(exc) or "control characters" in str(exc):
                raise AppError(
                    code="INVALID_URL",
                    message=str(exc),
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                ) from exc
            target_url = raw_url.strip()

        normalized = normalize_and_extract(target_url)
        url_hash = hmac_sha256_hex(target_url.lower(), self._settings.indicator_pepper)

        url_findings, rep_checked = await self._url_analyzer.analyze_single_url(target_url)
        analyzer_results = [
            AnalyzerResult(
                name=self._url_analyzer.name,
                source=self._url_analyzer.source,
                status=AnalyzerStatus.COMPLETED,
                findings=tuple(url_findings),
                duration_ms=int((time.perf_counter() - started) * 1000),
            )
        ]

        not_performed = (
            ("text_rules (not_applicable)", "ml_classifier (not_checked)")
            if rep_checked
            else _URL_NOT_PERFORMED
        )

        expires_at = datetime.now(UTC) + timedelta(days=self._settings.check_retention_days)
        check_row = Check(
            user_id=user.id,
            input_type="url",
            status="processing",
            language=language,
            text_hash=url_hash,
            input_length=len(raw_url),
            expires_at=expires_at,
            idempotency_key=idempotency_key[:128] if idempotency_key else None,
            opted_in_contribution=False,
        )
        session.add(check_row)
        await session.flush()

        # Ensure URL indicator is always recorded even if lexical extractor saw an IP/special host
        if not normalized.urls:
            from app.domain.entities import ExtractedIndicator

            normalized = NormalizedInput(
                raw_length=len(raw_url),
                normalized_text=target_url,
                lowercased_text=target_url.lower(),
                urls=(target_url,),
                domains=(),
                phones=(),
                upi_ids=(),
                amounts=(),
                brands=(),
                urgency_phrases=(),
                indicators=(
                    ExtractedIndicator(
                        type="url",
                        raw_value=target_url.lower(),
                        masked_value=mask_url(target_url),
                    ),
                ),
            )

        return await self._persist_completed_check(
            session,
            check_row=check_row,
            normalized=normalized,
            analyzer_results=analyzer_results,
            language=language,
            started=started,
            planned_not_performed=not_performed,
        )

    async def enqueue_image_check(
        self,
        session: AsyncSession,
        *,
        redis: Redis,
        arq_pool: ArqRedis,
        user: User,
        clean_png_bytes: bytes,
        language: LanguageCode,
        idempotency_key: str | None = None,
    ) -> AsyncCheckAcceptedResponse:
        poll_ms = max(800, min(3000, int(self._settings.arq_poll_delay_seconds * 200)))
        existing = await self._find_by_idempotency_key(
            session, user=user, idempotency_key=idempotency_key
        )
        if existing is not None:
            existing_status: Literal["queued", "processing"] = (
                "processing" if existing.status == "processing" else "queued"
            )
            return AsyncCheckAcceptedResponse(
                check_id=existing.id,
                status=existing_status,
                poll_after_ms=poll_ms,
            )

        expires_at = datetime.now(UTC) + timedelta(days=self._settings.check_retention_days)
        check_row = Check(
            user_id=user.id,
            input_type="image",
            status="queued",
            language=language,
            input_length=len(clean_png_bytes),
            expires_at=expires_at,
            idempotency_key=idempotency_key[:128] if idempotency_key else None,
            opted_in_contribution=False,
        )
        session.add(check_row)
        await session.commit()

        tmp_key = f"{OCR_TMP_KEY_PREFIX}{check_row.id}"
        await redis.set(tmp_key, base64.b64encode(clean_png_bytes).decode("ascii"), ex=300)
        await arq_pool.enqueue_job("process_image_check", str(check_row.id))

        logger.info("image_check_queued", check_id=str(check_row.id), user_id=str(user.id))
        return AsyncCheckAcceptedResponse(
            check_id=check_row.id,
            status="queued",
            poll_after_ms=poll_ms,
        )

    async def mark_image_check_failed(
        self,
        session: AsyncSession,
        *,
        check_id: UUID,
    ) -> None:
        check_row = await session.scalar(select(Check).where(Check.id == check_id))
        if check_row is None or check_row.status == "completed":
            return
        check_row.status = "failed"
        await session.commit()

    async def finalize_image_check(
        self,
        session: AsyncSession,
        *,
        check_id: UUID,
        ocr_result: OCRResult,
    ) -> None:
        started = time.perf_counter()
        check_row = await session.scalar(select(Check).where(Check.id == check_id))
        if check_row is None:
            return

        check_row.status = "processing"
        normalized = normalize_and_extract(ocr_result.text)
        check_row.text_hash = (
            hmac_sha256_hex(normalized.normalized_text, self._settings.indicator_pepper)
            if normalized.normalized_text
            else None
        )
        check_row.input_length = len(ocr_result.text)

        analyzer_results = await run_analyzers_concurrently(
            self._analyzers,
            normalized,
            timeout_seconds=self._settings.analyzer_timeout_seconds,
        )

        await self._persist_completed_check(
            session,
            check_row=check_row,
            normalized=normalized,
            analyzer_results=analyzer_results,
            language=_coerce_lang(check_row.language),
            started=started,
            ocr_confidence=ocr_result.confidence,
            planned_not_performed=("ml_classifier (not_checked)", "simhash_campaign (not_checked)"),
        )

    async def get_check(
        self,
        session: AsyncSession,
        *,
        check_id: UUID,
        user: User,
    ) -> CheckResultResponse:
        check_row = await session.scalar(
            select(Check)
            .options(selectinload(Check.findings))
            .where(Check.id == check_id, Check.user_id == user.id)
        )
        if check_row is None:
            raise AppError(
                code="CHECK_NOT_FOUND",
                message="Check not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        lang = _coerce_lang(check_row.language)
        if check_row.status in ("queued", "processing", "failed") and check_row.verdict is None:
            return CheckResultResponse(
                id=check_row.id,
                input_type=check_row.input_type,
                status=check_row.status,
                verdict=None,
                language=lang,
                headline=check_row.headline,
                explanation=check_row.explanation,
                findings=[],
                next_steps=[],
                disclaimer=None,
                checks_performed=[],
                checks_not_performed=[],
                ocr_confidence=check_row.ocr_confidence,
                processing_ms=check_row.processing_ms,
                created_at=check_row.created_at,
            )

        verdict = Verdict(check_row.verdict or Verdict.UNABLE_TO_DETERMINE.value)
        rendered = await self._explainer.render(
            verdict=verdict,
            findings=(),
            checks_performed=tuple(check_row.checks_performed),
            checks_not_performed=tuple(check_row.checks_not_performed),
            language=lang,
        )

        finding_outs = [
            FindingOut(
                indicator=f.indicator,
                category=f.category,
                severity=f.severity,
                confidence=f.confidence,
                source=f.source,
                evidence_masked=f.evidence_masked,
                explanation=str(
                    f.metadata_json.get("rendered_explanation", check_row.explanation or "")
                ),
                explanation_key=f.explanation_key,
                action_key=f.action_key,
            )
            for f in check_row.findings
        ]

        return CheckResultResponse(
            id=check_row.id,
            input_type=check_row.input_type,
            status=check_row.status,
            verdict=verdict.value,
            language=lang,
            headline=check_row.headline or rendered.headline,
            explanation=check_row.explanation or rendered.explanation,
            findings=finding_outs,
            next_steps=list(check_row.next_steps),
            disclaimer=rendered.disclaimer,
            checks_performed=list(check_row.checks_performed),
            checks_not_performed=list(check_row.checks_not_performed),
            ocr_confidence=check_row.ocr_confidence,
            processing_ms=check_row.processing_ms,
            created_at=check_row.created_at,
        )

    async def delete_check(
        self,
        session: AsyncSession,
        *,
        check_id: UUID,
        user: User,
    ) -> None:
        """Idempotently delete a check owned by the current user."""
        check_row = await session.scalar(
            select(Check).where(Check.id == check_id, Check.user_id == user.id)
        )
        if check_row is not None:
            await session.delete(check_row)
            await session.commit()

    async def get_history(
        self,
        session: AsyncSession,
        *,
        user: User,
        cursor: str | None = None,
        limit: int = 20,
    ) -> CheckHistoryResponse:
        finding_counts = (
            select(
                FindingRecord.check_id,
                func.count(FindingRecord.id).label("finding_count"),
            )
            .group_by(FindingRecord.check_id)
            .subquery()
        )

        stmt = (
            select(
                Check,
                func.coalesce(finding_counts.c.finding_count, 0).label("finding_count"),
            )
            .outerjoin(finding_counts, Check.id == finding_counts.c.check_id)
            .where(Check.user_id == user.id)
        )

        if cursor:
            cursor_ts, cursor_id = _decode_cursor(cursor)
            stmt = stmt.where(
                (Check.created_at < cursor_ts)
                | ((Check.created_at == cursor_ts) & (Check.id < cursor_id))
            )

        stmt = stmt.order_by(desc(Check.created_at), desc(Check.id)).limit(limit + 1)
        rows = (await session.execute(stmt)).all()

        has_more = len(rows) > limit
        page_rows = rows[:limit]

        items = [
            CheckSummaryOut(
                id=check.id,
                input_type=check.input_type,
                status=check.status,
                verdict=check.verdict,
                language=check.language,
                headline=check.headline,
                finding_count=int(f_count),
                created_at=check.created_at,
            )
            for check, f_count in page_rows
        ]
        next_cursor = (
            _encode_cursor(page_rows[-1][0].created_at, page_rows[-1][0].id)
            if has_more and page_rows
            else None
        )
        return CheckHistoryResponse(items=items, next_cursor=next_cursor)
