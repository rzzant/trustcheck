import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.analyzers.rules.engine import RuleEngineAnalyzer
from app.analyzers.url.analyzer import URLIntelligenceAnalyzer
from app.api.routes import auth, checks, health
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, get_logger, request_id_ctx
from app.core.metrics import HTTP_REQUESTS_TOTAL
from app.infra.db.session import DatabaseManager
from app.infra.llm.template_provider import TemplateExplanationProvider
from app.infra.redis.client import create_redis_client
from app.infra.redis.rate_limit import SlidingWindowRateLimiter
from app.services.auth_service import AuthService
from app.services.check_service import CheckService

logger = get_logger(__name__)


def create_app(settings_override: Settings | None = None) -> FastAPI:
    """Build and configure the TrustCheck modular-monolith FastAPI application."""
    settings = settings_override or get_settings()
    configure_logging(settings.log_level)

    rule_analyzer = RuleEngineAnalyzer()
    explainer = TemplateExplanationProvider()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db = DatabaseManager(settings)
        redis = create_redis_client(settings)
        arq_pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
        url_analyzer = URLIntelligenceAnalyzer(
            redis=redis,
            pepper=settings.indicator_pepper,
        )

        app.state.settings = settings
        app.state.db = db
        app.state.redis = redis
        app.state.arq_pool = arq_pool
        app.state.rate_limiter = SlidingWindowRateLimiter(
            redis,
            pepper=settings.indicator_pepper,
        )
        app.state.auth_service = AuthService(settings)
        app.state.check_service = CheckService(
            settings=settings,
            analyzers=[rule_analyzer, url_analyzer],
            url_analyzer=url_analyzer,
            explainer=explainer,
        )
        logger.info("api_started", rule_count=rule_analyzer.rule_count)
        try:
            yield
        finally:
            await arq_pool.aclose()
            await redis.aclose()
            await db.close()
            logger.info("api_stopped")

    app = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context_and_security_headers(request: Request, call_next: object) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        token = request_id_ctx.set(req_id)
        try:
            response: Response = await call_next(request)  # type: ignore[operator]
        finally:
            request_id_ctx.reset(token)

        route = request.scope.get("route")
        route_path = getattr(route, "path", request.url.path)
        HTTP_REQUESTS_TOTAL.labels(
            method=request.method,
            path=route_path,
            status_code=str(response.status_code),
        ).inc()

        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(checks.router)

    return app


app = create_app()
