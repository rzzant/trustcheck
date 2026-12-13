# TrustCheck — Engineering Guide (`AGENTS.md`)

## Architecture & Layering
Modular monolith (`backend/app/`) with strict separation of concerns:
- `api/` — HTTP routers, dependencies, error envelope, request context (no business logic)
- `services/` — application use cases (`auth_service`, `check_service`)
- `domain/` — pure Python domain models, normalizer, deterministic evidence aggregator (zero I/O)
- `analyzers/` — pluggable detection modules behind `BaseAnalyzer` interface
- `infra/` — PostgreSQL (SQLAlchemy 2.0 async), Redis, LLM/template explanation adapters
- `models/` — SQLAlchemy ORM models
- `schemas/` — Pydantic v2 request/response contracts
- `workers/` — `arq` async job worker & heartbeat

## Non-Negotiable Principles
1. **Evidence over scores**: Return concrete, masked findings—never raw confidence percentages as standalone verdicts.
2. **Honest verdicts**: Only `HIGH_RISK`, `LOOKS_SUSPICIOUS`, `NO_OBVIOUS_RED_FLAGS`, `UNABLE_TO_DETERMINE`. Never guarantee safety.
3. **Privacy first**: Never persist or log raw user text, phone numbers, or UPI IDs by default. Use HMAC-SHA256 with server-side pepper (`INDICATOR_PEPPER`) for `text_hash` and `indicators.value_hash`.
4. **LLM never decides**: Deterministic aggregator determines the verdict; explanation layer renders human-readable text from structured findings only.
5. **Test & verify in Python 3.12 container**: `docker-compose` services are the source of truth for lint, mypy, and tests.
