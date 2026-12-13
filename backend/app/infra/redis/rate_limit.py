import ipaddress
import time
from collections.abc import Callable
from dataclasses import dataclass
from uuid import uuid4

from fastapi import Request, Response, status
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import Settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.core.metrics import RATE_LIMIT_REJECTIONS_TOTAL
from app.core.security import hmac_sha256_hex

logger = get_logger(__name__)

# Atomic Lua sliding-window counter over a Redis Sorted Set.
# Removes expired entries older than (now_ms - window_ms), counts remaining items,
# and either rejects with Retry-After or records the new request timestamp.
_SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now_ms = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, '-inf', now_ms - window_ms)
local current = tonumber(redis.call('ZCARD', key))

if current >= limit then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry_ms = window_ms
    if oldest[2] then
        retry_ms = tonumber(oldest[2]) + window_ms - now_ms
        if retry_ms < 1000 then
            retry_ms = 1000
        end
    end
    local retry_secs = math.ceil(retry_ms / 1000)
    return {0, 0, retry_secs, retry_secs}
end

redis.call('ZADD', key, now_ms, member)
redis.call('PEXPIRE', key, window_ms)
local remaining = limit - current - 1
return {1, remaining, math.ceil(window_ms / 1000), 0}
"""


@dataclass(frozen=True, slots=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    reset_seconds: int
    retry_after_seconds: int

    def to_headers(self) -> dict[str, str]:
        headers = {
            "X-RateLimit-Limit": str(self.limit),
            "X-RateLimit-Remaining": str(max(0, self.remaining)),
            "X-RateLimit-Reset": str(max(1, self.reset_seconds)),
        }
        if not self.allowed and self.retry_after_seconds > 0:
            headers["Retry-After"] = str(self.retry_after_seconds)
        return headers


def _parse_valid_ip(candidate: str) -> str | None:
    raw = candidate.strip()
    if not raw:
        return None
    if raw.startswith("[") and "]" in raw:
        raw = raw[1 : raw.index("]")]
    elif raw.count(":") == 1 and "." in raw:
        raw = raw.split(":", 1)[0]
    try:
        return str(ipaddress.ip_address(raw))
    except ValueError:
        return None


def extract_client_ip(request: Request, settings: Settings) -> str:
    """Resolve caller IP safely behind Render/Cloudflare edge proxies."""
    if settings.trust_proxy_headers:
        for edge_header in ("CF-Connecting-IP", "True-Client-IP"):
            val = _parse_valid_ip(request.headers.get(edge_header, ""))
            if val is not None:
                return val

        # Read from the right side of X-Forwarded-For using trusted_proxy_hops so a client
        # forging a leftmost X-Forwarded-For entry cannot bypass IP rate limits when proxies append.
        forwarded = request.headers.get("X-Forwarded-For", "").strip()
        if forwarded:
            valid_ips = [ip for part in forwarded.split(",") if (ip := _parse_valid_ip(part))]
            if valid_ips:
                idx = max(0, len(valid_ips) - settings.trusted_proxy_hops)
                return valid_ips[idx]

    if request.client and request.client.host:
        return request.client.host
    return "unknown"


class SlidingWindowRateLimiter:
    """Fail-closed Redis sliding-window rate limiter."""

    def __init__(
        self,
        redis: Redis,
        *,
        pepper: str,
        time_fn: Callable[[], float] = time.time,
    ) -> None:
        self._redis = redis
        self._pepper = pepper
        self._time_fn = time_fn

    def _bucket_key(self, scope: str, raw_subject: str) -> str:
        # Hash subject so raw IPs and emails are never persisted in Redis keys
        digest = hmac_sha256_hex(raw_subject, self._pepper)[:32]
        return f"trustcheck:rl:{scope}:{digest}"

    async def check_and_consume(
        self,
        *,
        scope: str,
        subject: str,
        limit: int,
        window_seconds: int,
    ) -> RateLimitResult:
        now_ms = int(self._time_fn() * 1000)
        window_ms = max(1000, window_seconds * 1000)
        key = self._bucket_key(scope, subject)
        member = f"{now_ms}:{uuid4().hex[:10]}"

        try:
            raw_res = await self._redis.eval(  # type: ignore[misc]
                _SLIDING_WINDOW_LUA,
                1,
                key,
                str(now_ms),
                str(window_ms),
                str(limit),
                member,
            )
            allowed = bool(int(raw_res[0]))
            remaining = int(raw_res[1])
            reset_seconds = int(raw_res[2])
            retry_after = int(raw_res[3])
        except (RedisError, OSError, TimeoutError, ValueError, IndexError, TypeError) as exc:
            RATE_LIMIT_REJECTIONS_TOTAL.labels(scope=scope, reason="unavailable").inc()
            logger.warning(
                "rate_limiter_redis_unavailable",
                scope=scope,
                exc_type=type(exc).__name__,
            )
            raise AppError(
                code="RATE_LIMIT_UNAVAILABLE",
                message="Service temporarily unavailable; rate limiting store could not be reached",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                headers={"Retry-After": "30"},
            ) from exc

        result = RateLimitResult(
            allowed=allowed,
            limit=limit,
            remaining=remaining,
            reset_seconds=reset_seconds,
            retry_after_seconds=retry_after,
        )
        if not allowed:
            RATE_LIMIT_REJECTIONS_TOTAL.labels(scope=scope, reason="exceeded").inc()
            logger.warning("rate_limit_exceeded", scope=scope, limit=limit)
            raise AppError(
                code="RATE_LIMIT_EXCEEDED",
                message="Too many requests. Please slow down and try again shortly.",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                headers=result.to_headers(),
            )
        return result


def apply_rate_limit_headers(response: Response, result: RateLimitResult) -> None:
    """Attach standard X-RateLimit-* headers to successful responses."""
    for name, value in result.to_headers().items():
        response.headers[name] = value
