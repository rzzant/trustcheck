import asyncio
import io
import os
from uuid import uuid4

import pytest
from app.core.config import Settings
from app.main import create_app
from httpx import ASGITransport, AsyncClient
from PIL import Image
from redis.asyncio import Redis

pytestmark = pytest.mark.integration


def _tiny_png_bytes() -> bytes:
    img = Image.new("RGB", (120, 40), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _tight_limit_settings(*, window_seconds: int = 60, redis_url: str | None = None) -> Settings:
    return Settings(
        environment="test",
        database_url=os.environ.get(
            "DATABASE_URL",
            "postgresql+asyncpg://trustcheck:trustcheck_dev_pw@postgres:5432/trustcheck",
        ),
        redis_url=redis_url or os.environ.get("REDIS_URL", "redis://redis:6379/0"),
        jwt_secret_key="test-secret-key-minimum-32-bytes-long-value",
        indicator_pepper="test-pepper-minimum-16-bytes",
        metrics_token="test-metrics-token",
        rate_limit_guest_max=2,
        rate_limit_guest_window_seconds=window_seconds,
        rate_limit_login_max=2,
        rate_limit_login_window_seconds=window_seconds,
        rate_limit_check_guest_max=2,
        rate_limit_check_user_max=3,
        rate_limit_check_window_seconds=window_seconds,
        rate_limit_image_guest_max=1,
        rate_limit_image_user_max=2,
        rate_limit_image_window_seconds=window_seconds,
    )


async def _flush_rl_keys(redis: Redis) -> None:
    keys = [k async for k in redis.scan_iter("trustcheck:rl:*")]
    if keys:
        await redis.delete(*keys)


@pytest.mark.asyncio
async def test_rate_limit_normal_exceeded_and_window_reset() -> None:
    settings = _tight_limit_settings(window_seconds=2)
    app = create_app(settings_override=settings)
    async with app.router.lifespan_context(app):
        await _flush_rl_keys(app.state.redis)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            # 1. Guest creation normal + limit exceeded (max 2)
            g1 = await client.post("/v1/auth/guest", json={"language": "en"})
            assert g1.status_code == 201
            assert g1.headers["X-RateLimit-Limit"] == "2"
            assert g1.headers["X-RateLimit-Remaining"] == "1"
            token = g1.json()["access_token"]

            g2 = await client.post("/v1/auth/guest", json={"language": "en"})
            assert g2.status_code == 201
            assert g2.headers["X-RateLimit-Remaining"] == "0"

            g3 = await client.post("/v1/auth/guest", json={"language": "en"})
            assert g3.status_code == 429
            assert g3.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
            assert int(g3.headers["Retry-After"]) >= 1

            # Changing forged leftmost X-Forwarded-For does NOT reset the rate limit
            forged_blocked = await client.post(
                "/v1/auth/guest",
                headers={"X-Forwarded-For": "9.9.9.9, 127.0.0.1", "X-Real-IP": "8.8.8.8"},
                json={"language": "en"},
            )
            assert forged_blocked.status_code == 429

            # Different true client IP appended by proxy gets its own rate-limit bucket
            g_other_ip = await client.post(
                "/v1/auth/guest",
                headers={"X-Forwarded-For": "1.2.3.4, 203.0.113.99"},
                json={"language": "en"},
            )
            assert g_other_ip.status_code == 201
            assert g_other_ip.headers["X-RateLimit-Remaining"] == "1"

            # 2. Login rate limit (max 2)
            email = f"rl_{uuid4().hex[:8]}@example.com"
            for _ in range(2):
                login_try = await client.post(
                    "/v1/auth/login",
                    json={"email": email, "password": "WrongPassword123"},
                )
                assert login_try.status_code == 401
            login_blocked = await client.post(
                "/v1/auth/login",
                json={"email": email, "password": "WrongPassword123"},
            )
            assert login_blocked.status_code == 429
            assert login_blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"

            # 3. URL checks rate limit (guest max 2)
            auth_headers = {"Authorization": f"Bearer {token}"}
            u1 = await client.post(
                "/v1/checks/url",
                headers=auth_headers,
                json={"url": "https://sbi-kyc-update.xyz/login", "language": "en"},
            )
            assert u1.status_code == 200
            assert u1.headers["X-RateLimit-Remaining"] == "1"

            u2 = await client.post(
                "/v1/checks/url",
                headers=auth_headers,
                json={"url": "https://sbi-kyc-update.xyz/login", "language": "en"},
            )
            assert u2.status_code == 200
            assert u2.headers["X-RateLimit-Remaining"] == "0"

            u3 = await client.post(
                "/v1/checks/url",
                headers=auth_headers,
                json={"url": "https://sbi-kyc-update.xyz/login", "language": "en"},
            )
            assert u3.status_code == 429

            # 4. Image upload rate limit (guest max 1)
            png = _tiny_png_bytes()
            i1 = await client.post(
                "/v1/checks/image",
                headers=auth_headers,
                files={"file": ("shot.png", png, "image/png")},
            )
            assert i1.status_code == 202
            assert i1.headers["X-RateLimit-Remaining"] == "0"

            i2 = await client.post(
                "/v1/checks/image",
                headers=auth_headers,
                files={"file": ("shot.png", png, "image/png")},
            )
            assert i2.status_code == 429

            # 5. Window reset after 2 seconds -> guest creation & URL check succeed again
            await asyncio.sleep(2.2)
            g_after_reset = await client.post("/v1/auth/guest", json={"language": "en"})
            assert g_after_reset.status_code == 201
            assert g_after_reset.headers["X-RateLimit-Remaining"] == "1"

            u_after_reset = await client.post(
                "/v1/checks/url",
                headers=auth_headers,
                json={"url": "https://sbi-kyc-update.xyz/login", "language": "en"},
            )
            assert u_after_reset.status_code == 200

            # Cleanup test user
            await client.delete("/v1/me", headers=auth_headers)
            await client.delete(
                "/v1/me",
                headers={"Authorization": f"Bearer {g2.json()['access_token']}"},
            )
            await client.delete(
                "/v1/me",
                headers={"Authorization": f"Bearer {g_after_reset.json()['access_token']}"},
            )
            await client.delete(
                "/v1/me",
                headers={"Authorization": f"Bearer {g_other_ip.json()['access_token']}"},
            )

        await _flush_rl_keys(app.state.redis)


@pytest.mark.asyncio
async def test_rate_limiter_fails_closed_when_redis_is_unavailable() -> None:
    settings = _tight_limit_settings(window_seconds=60)
    app = create_app(settings_override=settings)
    async with app.router.lifespan_context(app):
        await _flush_rl_keys(app.state.redis)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            # Create one valid guest while Redis is healthy so we can test authed check endpoints
            guest = await client.post("/v1/auth/guest", json={"language": "en"})
            assert guest.status_code == 201
            token = guest.json()["access_token"]
            auth_headers = {"Authorization": f"Bearer {token}"}

            # Replace Redis pool with a client pointing at an unreachable port to simulate outage
            broken_redis = Redis.from_url(
                "redis://127.0.0.1:1/0",
                decode_responses=True,
                socket_connect_timeout=0.2,
                socket_timeout=0.2,
            )
            original_redis = app.state.redis
            original_limiter_redis = app.state.rate_limiter._redis
            app.state.redis = broken_redis
            app.state.rate_limiter._redis = broken_redis
            try:
                # /health remains accessible; /ready reports degraded 503
                health = await client.get("/health")
                assert health.status_code == 200
                ready = await client.get("/ready")
                assert ready.status_code == 503

                # Abuse-sensitive endpoints MUST fail closed with 503 RATE_LIMIT_UNAVAILABLE
                res_guest = await client.post("/v1/auth/guest", json={"language": "en"})
                assert res_guest.status_code == 503
                assert res_guest.json()["error"]["code"] == "RATE_LIMIT_UNAVAILABLE"

                res_login = await client.post(
                    "/v1/auth/login",
                    json={"email": "nobody@example.com", "password": "Password123"},
                )
                assert res_login.status_code == 503
                assert res_login.json()["error"]["code"] == "RATE_LIMIT_UNAVAILABLE"

                res_url = await client.post(
                    "/v1/checks/url",
                    headers=auth_headers,
                    json={"url": "https://sbi-kyc-update.xyz/login", "language": "en"},
                )
                assert res_url.status_code == 503
                assert res_url.json()["error"]["code"] == "RATE_LIMIT_UNAVAILABLE"

                res_img = await client.post(
                    "/v1/checks/image",
                    headers=auth_headers,
                    files={"file": ("shot.png", _tiny_png_bytes(), "image/png")},
                )
                assert res_img.status_code == 503
                assert res_img.json()["error"]["code"] == "RATE_LIMIT_UNAVAILABLE"
            finally:
                app.state.redis = original_redis
                app.state.rate_limiter._redis = original_limiter_redis
                await broken_redis.aclose()

            await client.delete("/v1/me", headers=auth_headers)
        await _flush_rl_keys(app.state.redis)
