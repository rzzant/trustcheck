from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.analyzers.ocr.tesseract import (
    MAX_IMAGE_BYTES,
    InvalidImageError,
    validate_and_sanitize_image,
)
from app.api.deps import get_check_service, get_current_user, get_db_session
from app.core.errors import AppError
from app.models.user import User
from app.schemas.check import (
    AsyncCheckAcceptedResponse,
    CheckHistoryResponse,
    CheckResultResponse,
    TextCheckRequest,
    URLCheckRequest,
)
from app.schemas.common import LanguageCode
from app.services.check_service import CheckService

router = APIRouter(prefix="/v1/checks", tags=["checks"])


@router.post("/text", response_model=CheckResultResponse)
async def check_text(
    body: TextCheckRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    check_service: CheckService = Depends(get_check_service),
) -> CheckResultResponse:
    return await check_service.check_text(
        session,
        user=current_user,
        raw_text=body.text,
        language=body.language,
        contribute=body.contribute,
        idempotency_key=idempotency_key,
    )


@router.post("/url", response_model=CheckResultResponse)
async def check_url(
    body: URLCheckRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    check_service: CheckService = Depends(get_check_service),
) -> CheckResultResponse:
    return await check_service.check_url(
        session,
        user=current_user,
        raw_url=body.url,
        language=body.language,
        idempotency_key=idempotency_key,
    )


@router.post(
    "/image",
    response_model=AsyncCheckAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def check_image(
    request: Request,
    file: UploadFile = File(...),
    language: LanguageCode = Form(default="en"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    check_service: CheckService = Depends(get_check_service),
) -> AsyncCheckAcceptedResponse:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(64 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_IMAGE_BYTES:
            raise AppError(
                code="PAYLOAD_TOO_LARGE",
                message="Screenshot exceeds 5 MB maximum upload size",
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            )
        chunks.append(chunk)
    await file.close()

    try:
        clean_png = validate_and_sanitize_image(b"".join(chunks))
    except InvalidImageError as exc:
        raise AppError(
            code="UNSUPPORTED_MEDIA_TYPE",
            message=str(exc),
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        ) from exc

    return await check_service.enqueue_image_check(
        session,
        redis=request.app.state.redis,
        arq_pool=request.app.state.arq_pool,
        user=current_user,
        clean_png_bytes=clean_png,
        language=language,
        idempotency_key=idempotency_key,
    )


# Registered before /{check_id} so 'history' is not parsed as a UUID
@router.get("/history", response_model=CheckHistoryResponse)
async def list_check_history(
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    check_service: CheckService = Depends(get_check_service),
) -> CheckHistoryResponse:
    return await check_service.get_history(
        session,
        user=current_user,
        cursor=cursor,
        limit=limit,
    )


@router.get("/{check_id}", response_model=CheckResultResponse)
async def get_check_detail(
    check_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    check_service: CheckService = Depends(get_check_service),
) -> CheckResultResponse:
    return await check_service.get_check(
        session,
        check_id=check_id,
        user=current_user,
    )


@router.delete("/{check_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_check(
    check_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    check_service: CheckService = Depends(get_check_service),
) -> Response:
    await check_service.delete_check(session, check_id=check_id, user=current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
