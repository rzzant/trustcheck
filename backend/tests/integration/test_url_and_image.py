import io

import pytest
from app.analyzers.ocr.tesseract import TesseractOCRProvider, validate_and_sanitize_image
from app.core.config import Settings
from httpx import AsyncClient
from PIL import Image, ImageDraw
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

pytestmark = pytest.mark.integration


def _make_scam_screenshot_png() -> bytes:
    img = Image.new("RGB", (900, 220), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text(
        (24, 50),
        "Dear SBI Customer, your YONO account will be blocked today.",
        fill=(0, 0, 0),
    )
    draw.text(
        (24, 105),
        "Update KYC immediately at https://sbi-kyc-alert.xyz",
        fill=(0, 0, 0),
    )
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_url_endpoint_flags_lookalike_and_allows_delete(
    api_client: AsyncClient, test_settings: Settings
) -> None:
    guest = (await api_client.post("/v1/auth/guest", json={})).json()
    token = guest["access_token"]
    user_id = guest["user"]["id"]

    res = await api_client.post(
        "/v1/checks/url",
        headers={"Authorization": f"Bearer {token}"},
        json={"url": "https://hdfc-kyc-verify.xyz/update", "language": "en"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["verdict"] == "HIGH_RISK"
    assert any("hdfc" in f["indicator"] for f in data["findings"])

    # Invalid scheme rejected cleanly with 422
    bad = await api_client.post(
        "/v1/checks/url",
        headers={"Authorization": f"Bearer {token}"},
        json={"url": "javascript:alert(1)", "language": "en"},
    )
    assert bad.status_code == 422

    # Delete individual check -> subsequent GET returns 404
    del_res = await api_client.delete(
        f"/v1/checks/{data['id']}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert del_res.status_code == 204
    get_after = await api_client.get(
        f"/v1/checks/{data['id']}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert get_after.status_code == 404

    # Delete account hard-deletes user
    del_me = await api_client.delete(
        "/v1/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert del_me.status_code == 204

    engine = create_async_engine(test_settings.database_url)
    async with AsyncSession(engine) as session:
        count = (
            await session.execute(
                text("SELECT count(*) FROM users WHERE id = :uid"), {"uid": user_id}
            )
        ).scalar_one()
        assert count == 0
    await engine.dispose()


@pytest.mark.asyncio
async def test_image_upload_validation_and_tesseract_ocr(
    api_client: AsyncClient, test_settings: Settings
) -> None:
    guest = (await api_client.post("/v1/auth/guest", json={})).json()
    token = guest["access_token"]
    user_id = guest["user"]["id"]

    # Fake .png extension with non-image bytes -> 415 UNSUPPORTED_MEDIA_TYPE
    bad_upload = await api_client.post(
        "/v1/checks/image",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("fake.png", b"not-a-real-image", "image/png")},
    )
    assert bad_upload.status_code == 415

    # Valid PNG queues async job -> 202 Accepted
    png_bytes = _make_scam_screenshot_png()
    clean_png = validate_and_sanitize_image(png_bytes)
    ocr_result = await TesseractOCRProvider(languages="eng+hin").extract_text(clean_png)
    assert "SBI" in ocr_result.text
    assert "KYC" in ocr_result.text
    assert ocr_result.confidence > 0.7

    from app.analyzers.rules.engine import RuleEngineAnalyzer
    from app.domain.normalizer import normalize_and_extract

    ocr_findings = await RuleEngineAnalyzer().analyze(normalize_and_extract(ocr_result.text))
    assert any(f.indicator == "fake_kyc_bank_block_en" for f in ocr_findings)

    queued = await api_client.post(
        "/v1/checks/image",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("scam.png", png_bytes, "image/png")},
        data={"language": "en"},
    )
    assert queued.status_code == 202
    queued_data = queued.json()
    assert queued_data["status"] == "queued"
    assert queued_data["poll_after_ms"] > 0

    engine = create_async_engine(test_settings.database_url)
    async with AsyncSession(engine) as session:
        await session.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": user_id})
        await session.commit()
    await engine.dispose()
