from uuid import uuid4

import pytest
from app.core.config import Settings
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_guest_upgrade_preserves_same_user_id_and_history(
    api_client: AsyncClient, test_settings: Settings
) -> None:
    guest_res = await api_client.post("/v1/auth/guest", json={"language": "en"})
    assert guest_res.status_code == 201
    guest_data = guest_res.json()
    guest_id = guest_data["user"]["id"]
    guest_token = guest_data["access_token"]
    assert guest_data["user"]["is_guest"] is True

    # Run a text check as guest
    check_res = await api_client.post(
        "/v1/checks/text",
        headers={"Authorization": f"Bearer {guest_token}"},
        json={
            "text": "Dear SBI customer your KYC expired and account will be blocked. Click https://sbi-kyc-help.xyz",
            "language": "en",
        },
    )
    assert check_res.status_code == 200
    check_id = check_res.json()["id"]

    # Upgrade the same guest row to a registered account
    email = f"phase1_{uuid4().hex[:10]}@example.com"
    reg_res = await api_client.post(
        "/v1/auth/register",
        headers={"Authorization": f"Bearer {guest_token}"},
        json={"email": email, "password": "StrongPass123", "language": "hinglish"},
    )
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert reg_data["user"]["id"] == guest_id
    assert reg_data["user"]["is_guest"] is False
    assert reg_data["user"]["email"] == email

    # History is immediately preserved without copying rows
    hist_res = await api_client.get(
        "/v1/checks/history",
        headers={"Authorization": f"Bearer {reg_data['access_token']}"},
    )
    assert hist_res.status_code == 200
    items = hist_res.json()["items"]
    assert any(item["id"] == check_id for item in items)

    # Duplicate email returns 409
    dup_res = await api_client.post(
        "/v1/auth/register",
        json={"email": email, "password": "StrongPass123"},
    )
    assert dup_res.status_code == 409

    # Cleanup
    engine = create_async_engine(test_settings.database_url)
    async with AsyncSession(engine) as session:
        await session.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": guest_id})
        await session.commit()
    await engine.dispose()


@pytest.mark.asyncio
async def test_refresh_rotation_and_reuse_revokes_token_family(
    api_client: AsyncClient, test_settings: Settings
) -> None:
    email = f"rot_{uuid4().hex[:10]}@example.com"
    reg = await api_client.post(
        "/v1/auth/register",
        json={"email": email, "password": "Password123"},
    )
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]
    refresh_1 = reg.json()["refresh_token"]

    # Normal rotation succeeds
    rot_1 = await api_client.post("/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert rot_1.status_code == 200
    refresh_2 = rot_1.json()["refresh_token"]
    assert refresh_2 != refresh_1

    # Reusing already-rotated refresh_1 triggers reuse detection and revokes refresh_2 too
    reuse = await api_client.post("/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "REFRESH_TOKEN_REUSED"

    subsequent = await api_client.post("/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert subsequent.status_code == 401

    engine = create_async_engine(test_settings.database_url)
    async with AsyncSession(engine) as session:
        await session.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": user_id})
        await session.commit()
    await engine.dispose()
