import hashlib

import pytest
from app.core.config import Settings
from app.core.security import hmac_sha256_hex
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_kyc_scam_and_benign_text_checks_privacy_and_ownership(
    api_client: AsyncClient, test_settings: Settings
) -> None:
    guest1 = (await api_client.post("/v1/auth/guest", json={})).json()
    guest2 = (await api_client.post("/v1/auth/guest", json={})).json()
    token1 = guest1["access_token"]
    token2 = guest2["access_token"]

    scam_text = (
        "Dear SBI Customer, your YONO account will be blocked today because KYC expired. "
        "Update at https://sbi-kyc-alert.xyz or call +919876543210."
    )
    scam_res = await api_client.post(
        "/v1/checks/text",
        headers={"Authorization": f"Bearer {token1}", "Idempotency-Key": "idem-kyc-001"},
        json={"text": scam_text, "language": "en"},
    )
    assert scam_res.status_code == 200
    body = scam_res.json()
    assert body["verdict"] == "HIGH_RISK"
    assert len(body["findings"]) >= 1
    assert body["next_steps"]

    # Retrying with the same Idempotency-Key returns the same check without 500
    retry_res = await api_client.post(
        "/v1/checks/text",
        headers={"Authorization": f"Bearer {token1}", "Idempotency-Key": "idem-kyc-001"},
        json={"text": scam_text, "language": "en"},
    )
    assert retry_res.status_code == 200
    assert retry_res.json()["id"] == body["id"]

    # Check privacy guarantees directly in PostgreSQL
    engine = create_async_engine(test_settings.database_url)
    async with AsyncSession(engine) as session:
        row = (
            await session.execute(
                text("SELECT text_hash FROM checks WHERE id = :cid"),
                {"cid": body["id"]},
            )
        ).one()
        plain_sha = hashlib.sha256(scam_text.encode("utf-8")).hexdigest()
        expected_hmac = hmac_sha256_hex(scam_text, test_settings.indicator_pepper)
        assert row.text_hash != plain_sha
        assert row.text_hash == expected_hmac

        indicators = (
            await session.execute(
                text("SELECT type, value_masked FROM indicators WHERE check_id = :cid"),
                {"cid": body["id"]},
            )
        ).all()
        masked_values = {r.type: r.value_masked for r in indicators}
        assert masked_values["phone"] == "+91******3210"
        assert "9876543210" not in str(indicators)

    # Owner can fetch check; another user gets 404 (no existence leak)
    owner_get = await api_client.get(
        f"/v1/checks/{body['id']}",
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert owner_get.status_code == 200

    other_get = await api_client.get(
        f"/v1/checks/{body['id']}",
        headers={"Authorization": f"Bearer {token2}"},
    )
    assert other_get.status_code == 404

    # Benign bank alert returns NO_OBVIOUS_RED_FLAGS with disclaimer
    benign_res = await api_client.post(
        "/v1/checks/text",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "text": (
                "Rs 1,250.00 debited from A/c XX4321 on 13-12-26 via UPI. Avl Bal Rs 24,500.00."
            ),
            "language": "en",
        },
    )
    assert benign_res.status_code == 200
    benign_body = benign_res.json()
    assert benign_body["verdict"] == "NO_OBVIOUS_RED_FLAGS"
    assert "not a guarantee of safety" in benign_body["disclaimer"].lower()

    # Health, readiness, and metrics endpoints
    assert (await api_client.get("/health")).status_code == 200
    ready_res = await api_client.get("/ready")
    assert ready_res.status_code == 200
    assert ready_res.json()["database"] == "ok"
    assert ready_res.json()["redis"] == "ok"

    assert (await api_client.get("/metrics")).status_code == 403
    metrics_ok = await api_client.get(
        "/metrics", headers={"X-Metrics-Token": test_settings.metrics_token}
    )
    assert metrics_ok.status_code == 200
    assert "trustcheck_checks_total" in metrics_ok.text

    # Cleanup
    async with AsyncSession(engine) as session:
        await session.execute(
            text("DELETE FROM users WHERE id IN (:u1, :u2)"),
            {"u1": guest1["user"]["id"], "u2": guest2["user"]["id"]},
        )
        await session.commit()
    await engine.dispose()


@pytest.mark.asyncio
async def test_all_four_verdicts_end_to_end_via_api(
    api_client: AsyncClient, test_settings: Settings
) -> None:
    guest = (await api_client.post("/v1/auth/guest", json={})).json()
    token = guest["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    cases = [
        (
            "Dear SBI Customer, your YONO account will be blocked today because KYC expired. "
            "Update at https://sbi-kyc-alert.xyz or call +919876543210.",
            "HIGH_RISK",
        ),
        (
            "Final notice! Verify within 2 hours at https://bit.ly/verify-now",
            "LOOKS_SUSPICIOUS",
        ),
        (
            "Congratulations! Aapne KBC lucky draw mein 25 lakh lottery jeeta hai. "
            "Claim karne ke liye WhatsApp +919988776655 par processing fee bhejein.",
            "LOOKS_SUSPICIOUS",
        ),
        (
            "Dear Customer, Rs 1,250.00 is debited from A/c XX4321 on 13-12-26 via UPI.",
            "NO_OBVIOUS_RED_FLAGS",
        ),
        (
            "hi",
            "UNABLE_TO_DETERMINE",
        ),
    ]

    for input_text, expected_verdict in cases:
        res = await api_client.post(
            "/v1/checks/text",
            headers=headers,
            json={"text": input_text, "language": "en"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "completed"
        assert data["verdict"] == expected_verdict, (
            f"Expected {expected_verdict} for {input_text!r}, got {data['verdict']!r}"
        )
        assert data["headline"]
        assert data["explanation"]
        assert data["disclaimer"]
        assert data["next_steps"]

        fetched = await api_client.get(f"/v1/checks/{data['id']}", headers=headers)
        assert fetched.status_code == 200
        assert fetched.json()["verdict"] == expected_verdict

    engine = create_async_engine(test_settings.database_url)
    async with AsyncSession(engine) as session:
        await session.execute(
            text("DELETE FROM users WHERE id = :uid"),
            {"uid": guest["user"]["id"]},
        )
        await session.commit()
    await engine.dispose()
