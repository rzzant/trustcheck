# TrustCheck

**"Think before you trust."**

TrustCheck is an India-first consumer cybersecurity web application and modular-monolith backend that answers *"Is this legit?"* for suspicious SMS/WhatsApp messages, website links, job offers, and payment/KYC screenshots—returning concrete, evidence-backed verdicts in English, Hindi (हिन्दी), and Hinglish.

> **Web-First Delivery**: The Next.js web application (`/web`) is the primary product experience. The Expo mobile client (`/mobile`) remains in the repository and is deferred to Phase 2.

---

## Product Screenshots

### Landing & Live FastAPI Inspection (`/` — Desktop)
![TrustCheck Landing Page](docs/screenshots/landing-desktop.png)

### Check Workspace & Evidence-Backed Verdict (`/app` — Desktop)
![TrustCheck Workspace High Risk Verdict](docs/screenshots/workspace-high-risk-desktop.png)

### Async Screenshot OCR Verdict (`/app` — Worker Pipeline)
![TrustCheck OCR High Risk Verdict](docs/screenshots/ocr-high-risk-desktop.png)

### Responsive Layouts (Tablet `768px` & Mobile `390px`)
| Tablet (`768x1024`) | Mobile (`390x844`) |
| :---: | :---: |
| ![TrustCheck Tablet Layout](docs/screenshots/workspace-tablet.png) | ![TrustCheck Mobile Layout](docs/screenshots/workspace-mobile.png) |

---

## Core Principles

- **Evidence over scores**: Every verdict returns concrete, masked findings with plain-language reasons and next steps—never an unexplained percentage.
- **Honest verdicts**: Only `HIGH_RISK`, `LOOKS_SUSPICIOUS`, `NO_OBVIOUS_RED_FLAGS`, or `UNABLE_TO_DETERMINE`. `NO_OBVIOUS_RED_FLAGS` always includes a disclaimer that no known threat was detected and that it is not a guarantee of safety.
- **Privacy first**: Raw messages are processed in memory and discarded by default. Uploaded screenshots are validated by magic bytes, stripped of EXIF metadata, and deleted immediately after OCR completes. `text_hash` and `indicators.value_hash` use peppered HMAC-SHA256 (`INDICATOR_PEPPER`).
- **SSRF & upload defense**: URL redirect unrolling pre-resolves DNS and blocks private, loopback, link-local, IPv6 internal, and cloud-metadata IPs at every hop. Image uploads enforce a 5 MB streaming limit and guard against decompression bombs.

---

## Current Architecture

```text
Next.js 16 Web App (/web)
  │  /, /app, /history, /profile, /how-it-works, /resources, /privacy, /about, /contact
  ▼  HTTPS/JSON + JWT Bearer + Guest Upgrade Auth
FastAPI Modular Monolith (backend/app/)
  ├─ api/       ──▶ Validation envelope, auth/guest routes, checks routes, /health, /ready, /metrics
  ├─ services/  ──▶ AuthService (Argon2id + JWT rotation), CheckService (sync text/URL + async OCR)
  ├─ domain/    ──▶ Normalizer (NFKC, hxxp/[.] decode, entity mask) & Deterministic Aggregator
  ├─ analyzers/ ──▶ RuleEngineAnalyzer (YAML en/hi/hinglish) + URLIntelligenceAnalyzer (.bank.in & typosquats)
  ├─ infra/     ──▶ SQLAlchemy 2 Async (PostgreSQL 16), Redis 7 (cache + job store), Template Explanations
  └─ workers/   ──▶ arq Async Worker (EXIF-stripped Tesseract eng+hin OCR + 30s readiness heartbeat)
```

### Repository Layout

```text
trustcheck/
├── backend/         # FastAPI async API, arq worker, SQLAlchemy 2 + Alembic, detection engine
├── web/             # Next.js 16 + TypeScript (strict) + Tailwind CSS web application
├── mobile/          # Expo React Native client (Phase 2 — deferred)
├── docs/            # ARCHITECTURE.md, DECISIONS.md, BACKLOG.md, screenshots/
└── docker-compose.yml
```

---

## Quick Start (Full Stack Locally)

### 1. Start Backend + PostgreSQL 16 + Redis 7 + Worker

```bash
cp .env.example .env
docker-compose up -d --build
make migrate
```

Verify API & worker readiness:

```bash
curl -s http://localhost:8000/health
curl -s http://localhost:8000/ready
```

### 2. Start the Next.js Web Application

```bash
cd web
cp .env.example .env.local
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in Chrome (desktop, tablet, or mobile device toolbar).

---

## Verification Commands

### Backend (inside Python 3.12 container)

```bash
make lint          # ruff check & ruff format --check
make typecheck     # mypy --strict on app/
make test-all      # pytest unit + integration (Postgres/Redis) + security (SSRF & PII canary)
```

### Web Frontend

```bash
cd web
npm run typecheck  # tsc --noEmit
npm run lint       # eslint
npm run build      # next build production verification
```

---

## Known Limitations (Current Scope)

- **ML classifier & external reputation APIs**: `ml_classifier`, `url_reputation` (e.g., Safe Browsing/PhishTank), and `simhash_campaign` are not enabled yet in this release and are explicitly disclosed under `checks_not_performed` on every verdict rather than hidden or faked.
- **Detection is heuristic**: New or zero-day scams may not match existing rules or lexical URL heuristics. Never treat `NO_OBVIOUS_RED_FLAGS` as a safety guarantee.

---

## Production Deployment Notes

1. **Backend (`backend/`)**: Deploy `api` (`uvicorn app.main:app`) and `worker` (`arq app.workers.main.WorkerSettings`) against managed PostgreSQL 16 + Redis 7. Set strong `JWT_SECRET_KEY`, `INDICATOR_PEPPER`, `METRICS_TOKEN`, and `CORS_ORIGINS` (matching your deployed frontend origin). Run `alembic upgrade head` on release.
2. **Frontend (`web/`)**: Deploy on Vercel or Node (`npm run build && npm run start`) with `NEXT_PUBLIC_API_URL` pointing to your HTTPS FastAPI domain.

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — System architecture, detection pipeline, and security boundaries
- [docs/DECISIONS.md](docs/DECISIONS.md) — Architectural decision records & trade-offs
- [docs/BACKLOG.md](docs/BACKLOG.md) — Deferred scope & Phase 2 mobile roadmap
