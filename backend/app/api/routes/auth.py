from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_auth_service, get_current_user, get_db_session, get_optional_user
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    GuestAuthRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(tags=["auth"])


@router.post("/v1/auth/guest", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def create_guest_session(
    body: GuestAuthRequest,
    session: AsyncSession = Depends(get_db_session),
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthResponse:
    return await auth_service.create_guest(session, language=body.language)


@router.post("/v1/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest,
    session: AsyncSession = Depends(get_db_session),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: User | None = Depends(get_optional_user),
) -> AuthResponse:
    return await auth_service.register(
        session,
        email=body.email,
        password=body.password,
        language=body.language,
        guest_user=current_user,
    )


@router.post("/v1/auth/login", response_model=AuthResponse)
async def login(
    body: LoginRequest,
    session: AsyncSession = Depends(get_db_session),
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthResponse:
    return await auth_service.login(
        session,
        email=body.email,
        password=body.password,
    )


@router.post("/v1/auth/refresh", response_model=AuthResponse)
async def refresh_tokens(
    body: RefreshRequest,
    session: AsyncSession = Depends(get_db_session),
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthResponse:
    return await auth_service.refresh(session, refresh_token=body.refresh_token)


@router.delete("/v1/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_current_user(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    auth_service: AuthService = Depends(get_auth_service),
) -> Response:
    await auth_service.delete_me(session, user=current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
