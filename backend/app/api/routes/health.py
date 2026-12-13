from fastapi import APIRouter, Depends, Header, Request, Response, status
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.api.deps import get_app_settings
from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import constant_time_equals
from app.infra.redis.client import ping_redis, worker_is_alive
from app.schemas.common import HealthResponse, ReadinessResponse

router = APIRouter(tags=["operations"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/ready", response_model=ReadinessResponse)
async def ready(request: Request) -> JSONResponse:
    db_ok = False
    redis_ok = False
    worker_alive = False

    try:
        db_ok = await request.app.state.db.ping()
    except Exception:  # noqa: BLE001
        db_ok = False

    try:
        redis_ok = await ping_redis(request.app.state.redis)
        if redis_ok:
            worker_alive = await worker_is_alive(request.app.state.redis)
    except Exception:  # noqa: BLE001
        redis_ok = False

    is_ready = db_ok and redis_ok
    payload = ReadinessResponse(
        status="ready" if is_ready else "degraded",
        database="ok" if db_ok else "error",
        redis="ok" if redis_ok else "error",
        worker="alive" if worker_alive else "not_seen",
    )
    return JSONResponse(
        status_code=status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE,
        content=payload.model_dump(),
    )


@router.get("/metrics")
async def metrics(
    x_metrics_token: str | None = Header(default=None),
    settings: Settings = Depends(get_app_settings),
) -> Response:
    if settings.metrics_token and (
        not x_metrics_token or not constant_time_equals(x_metrics_token, settings.metrics_token)
    ):
        raise AppError(
            code="FORBIDDEN",
            message="Metrics endpoint requires valid internal token",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
