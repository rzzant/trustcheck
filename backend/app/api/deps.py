from collections.abc import AsyncIterator
from uuid import UUID

import jwt
from fastapi import Depends, Header, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.infra.redis.rate_limit import SlidingWindowRateLimiter
from app.models.user import User
from app.services.auth_service import AuthService
from app.services.check_service import CheckService


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    async for session in request.app.state.db.session():
        yield session


def get_auth_service(request: Request) -> AuthService:
    return request.app.state.auth_service  # type: ignore[no-any-return]


def get_check_service(request: Request) -> CheckService:
    return request.app.state.check_service  # type: ignore[no-any-return]


def get_rate_limiter(request: Request) -> SlidingWindowRateLimiter:
    return request.app.state.rate_limiter  # type: ignore[no-any-return]


async def _resolve_user_from_bearer(
    authorization: str | None,
    session: AsyncSession,
    settings: Settings,
    *,
    required: bool,
) -> User | None:
    if not authorization:
        if required:
            raise AppError(
                code="AUTH_REQUIRED",
                message="Authentication required",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        return None

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AppError(
            code="INVALID_TOKEN",
            message="Invalid authorization header",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    try:
        payload = decode_access_token(token, settings)
        user_id = UUID(str(payload["sub"]))
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise AppError(
            code="INVALID_TOKEN",
            message="Invalid or expired token",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    user = await session.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    if user is None:
        raise AppError(
            code="INVALID_TOKEN",
            message="Invalid or expired token",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return user


async def get_current_user(
    authorization: str | None = Header(default=None),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> User:
    user = await _resolve_user_from_bearer(authorization, session, settings, required=True)
    assert user is not None
    return user


async def get_optional_user(
    authorization: str | None = Header(default=None),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> User | None:
    return await _resolve_user_from_bearer(authorization, session, settings, required=False)
