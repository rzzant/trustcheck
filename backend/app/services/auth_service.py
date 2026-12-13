from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hmac_sha256_hex,
    is_strong_password,
    verify_password,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.auth import AuthResponse, UserOut

logger = get_logger(__name__)


class AuthService:
    """Handles guest sessions, registration (with in-place guest upgrade), login, and rotation."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _hash_refresh(self, raw_token: str) -> str:
        return hmac_sha256_hex(raw_token, self._settings.indicator_pepper)

    async def _issue_token_pair(
        self,
        session: AsyncSession,
        user: User,
        *,
        rotated_from: UUID | None = None,
    ) -> AuthResponse:
        access_token = create_access_token(
            user_id=user.id,
            is_guest=user.is_guest,
            settings=self._settings,
        )
        raw_refresh = generate_refresh_token()
        refresh_row = RefreshToken(
            user_id=user.id,
            token_hash=self._hash_refresh(raw_refresh),
            expires_at=datetime.now(UTC)
            + timedelta(days=self._settings.jwt_refresh_token_expire_days),
            rotated_from=rotated_from,
        )
        session.add(refresh_row)
        await session.flush()

        return AuthResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in_seconds=self._settings.jwt_access_token_expire_minutes * 60,
            user=UserOut.model_validate(user),
        )

    async def create_guest(
        self,
        session: AsyncSession,
        *,
        language: str = "en",
    ) -> AuthResponse:
        user = User(is_guest=True, preferred_language=language)
        session.add(user)
        await session.flush()
        result = await self._issue_token_pair(session, user)
        await session.commit()
        logger.info("guest_user_created", user_id=str(user.id))
        return result

    async def register(
        self,
        session: AsyncSession,
        *,
        email: str,
        password: str,
        language: str | None = None,
        guest_user: User | None = None,
    ) -> AuthResponse:
        if not is_strong_password(password):
            raise AppError(
                code="WEAK_PASSWORD",
                message=(
                    "Password must be 8-128 characters and include at least one letter "
                    "and one digit"
                ),
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

        normalized_email = email.strip().lower()
        existing = await session.scalar(
            select(User).where(User.email == normalized_email, User.deleted_at.is_(None))
        )
        if existing is not None:
            raise AppError(
                code="EMAIL_ALREADY_EXISTS",
                message="An account with this email already exists",
                status_code=status.HTTP_409_CONFLICT,
            )

        pw_hash = hash_password(password)
        if guest_user is not None:
            if not guest_user.is_guest:
                raise AppError(
                    code="ALREADY_REGISTERED",
                    message="Authenticated user is already registered",
                    status_code=status.HTTP_409_CONFLICT,
                )
            # In-place upgrade preserves user_id and all existing checks with zero row copying
            guest_user.email = normalized_email
            guest_user.password_hash = pw_hash
            guest_user.is_guest = False
            if language is not None:
                guest_user.preferred_language = language
            user = guest_user
            await session.flush()
            logger.info("guest_upgraded_to_registered", user_id=str(user.id))
        else:
            user = User(
                email=normalized_email,
                password_hash=pw_hash,
                is_guest=False,
                preferred_language=language or "en",
            )
            session.add(user)
            await session.flush()
            logger.info("user_registered", user_id=str(user.id))

        result = await self._issue_token_pair(session, user)
        await session.commit()
        return result

    async def login(
        self,
        session: AsyncSession,
        *,
        email: str,
        password: str,
    ) -> AuthResponse:
        normalized_email = email.strip().lower()
        user = await session.scalar(
            select(User).where(
                User.email == normalized_email,
                User.is_guest.is_(False),
                User.deleted_at.is_(None),
            )
        )
        if (
            user is None
            or user.password_hash is None
            or not verify_password(password, user.password_hash)
        ):
            raise AppError(
                code="INVALID_CREDENTIALS",
                message="Invalid email or password",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        result = await self._issue_token_pair(session, user)
        await session.commit()
        logger.info("user_logged_in", user_id=str(user.id))
        return result

    async def refresh(
        self,
        session: AsyncSession,
        *,
        refresh_token: str,
    ) -> AuthResponse:
        now = datetime.now(UTC)
        token_hash = self._hash_refresh(refresh_token)
        token_row = await session.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        if token_row is None:
            raise AppError(
                code="INVALID_REFRESH_TOKEN",
                message="Invalid or expired refresh token",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        if token_row.revoked_at is not None:
            # Reuse of a rotated refresh token signals potential theft; revoke entire family
            await session.execute(
                update(RefreshToken)
                .where(
                    RefreshToken.user_id == token_row.user_id,
                    RefreshToken.revoked_at.is_(None),
                )
                .values(revoked_at=now)
            )
            await session.commit()
            logger.warning("refresh_token_reuse_detected", user_id=str(token_row.user_id))
            raise AppError(
                code="REFRESH_TOKEN_REUSED",
                message="Refresh token has already been used; session revoked",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        if token_row.expires_at <= now:
            raise AppError(
                code="REFRESH_TOKEN_EXPIRED",
                message="Invalid or expired refresh token",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        user = await session.scalar(
            select(User).where(User.id == token_row.user_id, User.deleted_at.is_(None))
        )
        if user is None:
            raise AppError(
                code="USER_NOT_FOUND",
                message="Invalid or expired refresh token",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        token_row.revoked_at = now
        result = await self._issue_token_pair(session, user, rotated_from=token_row.id)
        await session.commit()
        return result

    async def delete_me(self, session: AsyncSession, *, user: User) -> None:
        """Hard-delete a user and all cascaded checks, findings, indicators, and tokens."""
        uid = str(user.id)
        await session.delete(user)
        await session.commit()
        logger.info("user_deleted", user_id=uid)
