import io
import logging

import pytest
from app.core.config import Settings
from app.core.logging import configure_logging
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

pytestmark = pytest.mark.security


@pytest.mark.asyncio
async def test_pii_canary_never_appears_in_logs(
    api_client: AsyncClient, test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    log_stream = io.StringIO()
    monkeypatch.setattr("sys.stdout", log_stream)
    configure_logging("INFO")

    canary_phone = "+919876501234"
    canary_upi = "canarysecret99@okaxis"
    canary_phrase = "CANARY_SECRET_MESSAGE_TOKEN"

    guest = (await api_client.post("/v1/auth/guest", json={})).json()
    token = guest["access_token"]

    res = await api_client.post(
        "/v1/checks/text",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "text": (
                f"Dear SBI customer {canary_phrase}, KYC expired! Call {canary_phone} "
                f"or pay to {canary_upi} so account is not blocked."
            ),
            "language": "en",
        },
    )
    assert res.status_code == 200

    # Also trigger a validation error containing the canary to prove error logs do not leak it
    bad_res = await api_client.post(
        "/v1/checks/text",
        headers={"Authorization": f"Bearer {token}"},
        json={"text": f"bad\x00{canary_phone}{canary_upi}"},
    )
    assert bad_res.status_code == 422

    # Emit a direct logger call containing canary keys to test structlog PII scrubbing
    logging.getLogger("canary_probe").info("probe")
    from app.core.logging import get_logger

    get_logger("canary_test").info(
        "synthetic_leak_attempt",
        text=canary_phrase,
        phone=canary_phone,
        upi=canary_upi,
        nested={"msg": f"call {canary_phone} or {canary_upi}"},
    )

    logs = log_stream.getvalue()
    assert canary_phone not in logs
    assert "9876501234" not in logs
    assert canary_upi not in logs
    assert canary_phrase not in logs

    engine = create_async_engine(test_settings.database_url)
    async with AsyncSession(engine) as session:
        await session.execute(
            text("DELETE FROM users WHERE id = :uid"), {"uid": guest["user"]["id"]}
        )
        await session.commit()
    await engine.dispose()
