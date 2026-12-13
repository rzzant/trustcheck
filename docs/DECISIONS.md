# TrustCheck Architecture & Engineering Decisions (`docs/DECISIONS.md`)

## ADR-001: Modular Monolith + `arq` Worker over Microservices / Raw Redis Streams
- **Context**: A single developer needs to ship a reliable backend with async OCR/image checks, fast sync text/URL checks, and clean domain boundaries.
- **Decision**: Build a modular monolith (`api` + `worker` sharing one Python 3.12 codebase under `backend/app/`) using `arq` over Redis 7 for background jobs.
- **Alternatives**: (a) Separate microservices per analyzer; (b) hand-rolled Redis Streams consumer groups (`XADD`/`XREADGROUP`).
- **Trade-offs**: Microservices add network hops and deployment overhead without team-scale benefits. `arq` eliminates consumer-group boilerplate for retries and cron heartbeats while remaining swappable later if stream replay semantics are needed.

## ADR-002: Peppered HMAC-SHA256 for `text_hash` & Indicators + In-Place Guest Upgrade
- **Context**: TrustCheck must cross-reference indicators without storing raw user messages or exposing PII to database leaks.
- **Decision**:
  1. Compute `checks.text_hash` and `indicators.value_hash` using HMAC-SHA256 keyed by `INDICATOR_PEPPER` (never plain SHA-256).
  2. Persist only masked indicator values (`+91******3210`, `sc***@okaxis`) and redacted evidence fragments.
  3. Upgrade guest accounts (`POST /v1/auth/register` with Bearer guest token) by updating the existing `users` row in place (`is_guest = False`) so history stays intact with zero row copying.
- **Trade-offs**: Rotating `INDICATOR_PEPPER` invalidates historical hash equality unless dual-keyed during rotation, which is an acceptable trade-off to prevent rainbow-table reversal of 10-digit Indian phone numbers.

## ADR-003: Deterministic Evidence Aggregator Isolated from Explanation Rendering
- **Context**: Consumer trust products must never hallucinate safety guarantees or produce opaque scores.
- **Decision**: Verdict computation (`aggregate_findings`) is pure, deterministic Python driven by config thresholds (`HIGH_RISK`, `LOOKS_SUSPICIOUS`, `NO_OBVIOUS_RED_FLAGS`, `UNABLE_TO_DETERMINE`). Human explanations render via `TemplateExplanationProvider` (`en`, `hi`, `hinglish`) behind an `ExplanationProvider` protocol.
- **Trade-offs**: Deterministic rules miss novel phrasing until ML classification is added, but every verdict is reproducible, fast, unit-tested per branch, and works with zero external API keys.

## ADR-004: Dependency Pinning & Partial Unique Idempotency Index
- **Context**: Reproducible builds inside `python:3.12-slim` and retry safety.
- **Decision**: Pinned verified PyPI releases at setup time (`fastapi==0.168.0`, `sqlalchemy==2.1.10`, `asyncpg==0.32.0`, `alembic==1.20.1`, `redis==5.3.1`, `arq==0.28.0`, `pyjwt==2.15.1`, `argon2-cffi==25.1.0`, `structlog==26.1.0`, `prometheus-client==0.26.0`, `httpx==0.29.0`, `pillow==13.0.0`, `pytesseract==0.3.13`, `python-multipart==0.0.34`, `ruff==0.17.7`, `mypy==2.4.1`). Note: `redis==5.3.1` is pinned instead of `8.2.0` because `arq==0.28.0` requires `redis>=4.2.0,<6`. Created partial unique index `uq_checks_user_idempotency_key` on `checks(user_id, idempotency_key) WHERE idempotency_key IS NOT NULL`.

## ADR-005: Web-First Product Priority + SSRF-Hardened URL & Async OCR Endpoints
- **Context**: Product direction shifted to launch a public, recruiter-ready Next.js 16 web application first while keeping `/mobile` deferred to Phase 2.
- **Decision**: Built `web/` (`next==16.5.1`, `react==19.3.1`, `tailwindcss==4.3.3`, `lucide-react==1.91.0`) with offline-safe system font tokens, and extended the FastAPI backend with real `POST /v1/checks/url` (SSRF-hardened DNS/IP/redirect validation + Redis probe cache), `POST /v1/checks/image` (magic-byte/5 MB/decompression-bomb validation + EXIF strip + `arq` Tesseract `eng+hin` OCR + immediate image deletion), `DELETE /v1/checks/{id}`, and `DELETE /v1/me`.
- **Alternatives**: Deferring URL and screenshot checks on the website or mocking them on the frontend.
- **Trade-offs**: Implementing real SSRF-hardened URL and Tesseract OCR pipelines upfront keeps 100% of the web workspace backed by real FastAPI intelligence with zero fake stubs.

## ADR-006: Ephemeral Redis Transfer Key for Uploaded Screenshot Bytes
- **Context**: `api` and `worker` run as separate containers without a shared local filesystem volume, and raw images must never be persisted long-term.
- **Decision**: After magic-byte validation, decompression-bomb checks, and EXIF-stripping re-encoding, `api` stores the sanitized PNG bytes in Redis under `trustcheck:ocr:tmp:{check_id}` with a 300s TTL and `worker` deletes the key in a `finally:` block immediately after OCR completes.
- **Trade-offs**: Caps image payload overhead cleanly at <=5 MB in Redis without requiring S3/MinIO object storage in the MVP, while guaranteeing automatic expiry even if a worker crashes mid-job.

## ADR-007: Production Hardening, Free-Tier Embedded Worker & 15s ARQ Polling Trade-off
- **Context**: Free container PaaS plans (e.g., Render Free Web Service, 512 MB RAM) do not provide a free standalone Background Worker container ($7/mo), and serverless Redis free tiers (Upstash Free) cap monthly commands at 500,000. Meanwhile, managed Postgres (Neon) uses `postgresql://...` with `sslmode=require` and `channel_binding=require`, which breaks un-normalized `asyncpg` connections.
- **Decision**:
  1. Reject default dev secrets (`JWT_SECRET_KEY`, `INDICATOR_PEPPER`, `METRICS_TOKEN`) at startup whenever `ENVIRONMENT=production`.
  2. Normalize Postgres DSNs (`prepare_asyncpg_database_config`) in both `DatabaseManager` and `alembic/env.py`, mapping `sslmode=require` / `verify-full` to `asyncpg` TLS `connect_args` and stripping unsupported `libpq` params.
  3. Add a supervised entrypoint (`app.entrypoint`) supporting dynamic `$PORT` and `RUN_EMBEDDED_WORKER=true` that monitors both `uvicorn` and `arq` child processes—if either exits unexpectedly, the sibling is terminated and the container exits non-zero so it never fails silently.
  4. Make `arq_poll_delay_seconds` and `arq_heartbeat_interval_seconds` env-configurable (`15.0`s polling recommended initially in free-tier production).
- **Trade-offs**: Setting `ARQ_POLL_DELAY_SECONDS=15.0` cuts idle Redis polling from millions of commands/month down to ~175k commands/month (fitting comfortably inside Upstash's 500k free monthly quota alongside rate limiting and URL caching), at the cost of **0–15 seconds** additional queue wait latency before an uploaded screenshot begins OCR. Once moved to a dedicated Redis/worker tier, lowering `ARQ_POLL_DELAY_SECONDS=0.5` restores sub-second dequeue latency with zero code changes.

## ADR-008: Fail-Closed Redis Sliding-Window Rate Limiting
- **Context**: Public unauthenticated guest creation (`POST /v1/auth/guest`), login (`POST /v1/auth/login`), URL unrolling (`POST /v1/checks/url`), and CPU-heavy image OCR (`POST /v1/checks/image`) must be protected against abuse once deployed publicly.
- **Decision**: Implemented an atomic Lua sliding-window sorted-set limiter (`SlidingWindowRateLimiter`) keyed by HMAC-SHA256 subject hashes (IP / IP+email / user_id) returning `X-RateLimit-*` and `Retry-After` headers. If Redis is unreachable, rate-limited endpoints **fail closed with HTTP `503 RATE_LIMIT_UNAVAILABLE`**, while `/health` remains `200` and `/ready` reports `503`.
- **Trade-offs**: A Redis outage temporarily blocks new guest/login/check mutations rather than leaving public OCR/URL endpoints unthrottled; this prioritizes cost, SSRF/DoS protection, and predictable failure behavior over silent bypass.
