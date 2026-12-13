import base64
from typing import Any
from uuid import UUID

from arq.connections import RedisSettings
from arq.cron import CronJob, cron

from app.analyzers.ocr.tesseract import TesseractOCRProvider
from app.analyzers.rules.engine import RuleEngineAnalyzer
from app.analyzers.url.analyzer import URLIntelligenceAnalyzer
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.infra.db.session import DatabaseManager
from app.infra.llm.template_provider import TemplateExplanationProvider
from app.infra.redis.client import WORKER_HEARTBEAT_KEY, create_redis_client
from app.services.check_service import OCR_TMP_KEY_PREFIX, CheckService

logger = get_logger(__name__)


def build_heartbeat_cron(interval_seconds: int) -> CronJob:
    """Create a periodic arq cron job matching the configured heartbeat interval."""
    if interval_seconds < 60:
        seconds = set(range(0, 60, max(5, interval_seconds)))
        return cron(emit_heartbeat, second=seconds, run_at_startup=True, keep_result=0)

    minute_step = max(1, interval_seconds // 60)
    if minute_step == 1:
        return cron(emit_heartbeat, second={0}, run_at_startup=True, keep_result=0)

    minutes = set(range(0, 60, min(30, minute_step)))
    return cron(emit_heartbeat, minute=minutes, second={0}, run_at_startup=True, keep_result=0)


async def emit_heartbeat(ctx: dict[str, Any]) -> None:
    """Publish worker liveness heartbeat in Redis for /ready inspection."""
    redis = ctx["redis"]
    ttl_seconds = int(ctx.get("heartbeat_ttl_seconds", 150))
    await redis.set(WORKER_HEARTBEAT_KEY, "alive", ex=ttl_seconds)


async def process_image_check(ctx: dict[str, Any], check_id_str: str) -> None:
    """Run OCR on sanitized image bytes, execute analyzers, and delete image bytes immediately."""
    tmp_key = f"{OCR_TMP_KEY_PREFIX}{check_id_str}"
    app_redis = ctx["app_redis"]
    db: DatabaseManager = ctx["db"]
    ocr: TesseractOCRProvider = ctx["ocr"]
    check_service: CheckService = ctx["check_service"]

    encoded = await app_redis.get(tmp_key)
    try:
        if not encoded:
            logger.warning("ocr_image_missing", check_id=check_id_str)
            async with db.session_factory() as session:
                await check_service.mark_image_check_failed(session, check_id=UUID(check_id_str))
            return
        png_bytes = base64.b64decode(encoded)
        ocr_result = await ocr.extract_text(png_bytes)
        async with db.session_factory() as session:
            await check_service.finalize_image_check(
                session,
                check_id=UUID(check_id_str),
                ocr_result=ocr_result,
            )
    except Exception as exc:
        logger.error("ocr_job_failed", check_id=check_id_str, exc_type=type(exc).__name__)
        try:
            async with db.session_factory() as session:
                await check_service.mark_image_check_failed(session, check_id=UUID(check_id_str))
        except Exception as mark_exc:  # noqa: BLE001
            logger.error(
                "ocr_mark_failed_error",
                check_id=check_id_str,
                exc_type=type(mark_exc).__name__,
            )
        raise
    finally:
        # Delete image bytes immediately once OCR completes or fails
        await app_redis.delete(tmp_key)


async def startup(ctx: dict[str, Any]) -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    db = DatabaseManager(settings)
    app_redis = create_redis_client(settings)
    url_analyzer = URLIntelligenceAnalyzer(
        redis=app_redis,
        pepper=settings.indicator_pepper,
    )
    rule_analyzer = RuleEngineAnalyzer()
    ctx["db"] = db
    ctx["app_redis"] = app_redis
    ctx["ocr"] = TesseractOCRProvider(languages="eng+hin")
    ctx["heartbeat_ttl_seconds"] = max(90, settings.arq_heartbeat_interval_seconds * 2 + 30)
    ctx["check_service"] = CheckService(
        settings=settings,
        analyzers=[rule_analyzer, url_analyzer],
        url_analyzer=url_analyzer,
        explainer=TemplateExplanationProvider(),
    )
    await emit_heartbeat(ctx)
    logger.info(
        "worker_started",
        poll_delay_seconds=settings.arq_poll_delay_seconds,
        heartbeat_interval_seconds=settings.arq_heartbeat_interval_seconds,
    )


async def shutdown(ctx: dict[str, Any]) -> None:
    if "app_redis" in ctx:
        await ctx["app_redis"].aclose()
    if "db" in ctx:
        await ctx["db"].close()
    logger.info("worker_stopped")


_boot_settings = get_settings()


class WorkerSettings:
    """arq worker configuration handling async OCR checks and liveness heartbeat."""

    redis_settings = RedisSettings.from_dsn(_boot_settings.redis_url)
    max_jobs = _boot_settings.arq_max_jobs
    poll_delay = _boot_settings.arq_poll_delay_seconds
    functions = [process_image_check]
    on_startup = startup
    on_shutdown = shutdown
    cron_jobs = [build_heartbeat_cron(_boot_settings.arq_heartbeat_interval_seconds)]
