import os
from collections.abc import AsyncIterator

import pytest
from app.core.config import Settings
from app.main import create_app
from httpx import ASGITransport, AsyncClient


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        environment="test",
        database_url=os.environ.get(
            "DATABASE_URL",
            "postgresql+asyncpg://trustcheck:trustcheck_dev_pw@postgres:5432/trustcheck",
        ),
        redis_url=os.environ.get("REDIS_URL", "redis://redis:6379/0"),
        jwt_secret_key="test-secret-key-minimum-32-bytes-long-value",
        indicator_pepper="test-pepper-minimum-16-bytes",
        metrics_token="test-metrics-token",
    )


@pytest.fixture
async def api_client(test_settings: Settings) -> AsyncIterator[AsyncClient]:
    """Provide an AsyncClient wired to a real Postgres + Redis FastAPI lifespan."""
    app = create_app(settings_override=test_settings)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield client
