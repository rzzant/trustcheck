import ssl
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings

_STRIPPED_LIBPQ_PARAMS = frozenset(
    {
        "sslmode",
        "channel_binding",
        "gssencmode",
        "sslrootcert",
        "sslcert",
        "sslkey",
        "target_session_attrs",
    }
)


def prepare_asyncpg_database_config(raw_url: str) -> tuple[str, dict[str, Any]]:
    """Normalize Postgres DSNs (including Neon/Render TLS links) for SQLAlchemy asyncpg."""
    normalized = raw_url.strip()
    if normalized.startswith("postgres://"):
        normalized = "postgresql+asyncpg://" + normalized[len("postgres://") :]
    elif normalized.startswith("postgresql://"):
        normalized = "postgresql+asyncpg://" + normalized[len("postgresql://") :]

    parts = urlsplit(normalized)
    raw_query = parse_qsl(parts.query, keep_blank_values=True)

    sslmode: str | None = None
    kept_query: list[tuple[str, str]] = []
    for key, val in raw_query:
        low_key = key.lower()
        if low_key == "sslmode":
            sslmode = val.lower()
        elif low_key in _STRIPPED_LIBPQ_PARAMS:
            continue
        else:
            kept_query.append((key, val))

    connect_args: dict[str, Any] = {}
    hostname = (parts.hostname or "").lower()

    if sslmode in ("verify-full", "verify-ca"):
        ctx = ssl.create_default_context()
        ctx.check_hostname = sslmode == "verify-full"
        ctx.verify_mode = ssl.CERT_REQUIRED
        connect_args["ssl"] = ctx
    elif sslmode in ("require", "prefer", "allow"):
        connect_args["ssl"] = "require"
    elif sslmode == "disable":
        connect_args["ssl"] = False
    elif hostname.endswith(".neon.tech"):
        connect_args["ssl"] = "require"

    # Neon pooled endpoints run PgBouncer in transaction mode; both asyncpg and
    # SQLAlchemy prepared statement caches must be disabled to avoid stmt collisions.
    is_pooled = "-pooler." in hostname or parts.port == 6543
    if is_pooled:
        connect_args["statement_cache_size"] = 0
        connect_args["prepared_statement_cache_size"] = 0

    cleaned_url = urlunsplit(
        (
            parts.scheme,
            parts.netloc,
            parts.path,
            urlencode(kept_query),
            parts.fragment,
        )
    )
    return cleaned_url, connect_args


class DatabaseManager:
    """Owns the SQLAlchemy async engine and session factory."""

    def __init__(self, settings: Settings) -> None:
        cleaned_url, connect_args = prepare_asyncpg_database_config(settings.database_url)
        self.engine: AsyncEngine = create_async_engine(
            cleaned_url,
            connect_args=connect_args,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=10,
        )
        self.session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )

    async def ping(self) -> bool:
        """Verify database connectivity for readiness checks."""
        async with self.engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True

    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self.session_factory() as session:
            yield session

    async def close(self) -> None:
        await self.engine.dispose()
