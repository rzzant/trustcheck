# TrustCheck

**"Think before you trust."**

TrustCheck is an India-first consumer cybersecurity web application and modular-monolith backend built to answer *"Is this legit?"* for suspicious SMS/WhatsApp messages, website links, job offers, and payment/KYC screenshots—returning concrete, evidence-backed verdicts in **English**, **Hindi (हिन्दी)**, and **Hinglish**.

> **Live Web App:** https://web-seven-olive-61.vercel.app  
> **Live API:** https://trustcheck-mghr.onrender.com ([`/health`](https://trustcheck-mghr.onrender.com/health) · [`/ready`](https://trustcheck-mghr.onrender.com/ready))  
> **Repository:** https://github.com/rzzant/trustcheck

---

## 1. Overview & Problem Statement

Digital payment adoption in India (UPI, QR codes, netbanking) has driven a surge in social-engineering fraud—fake bank KYC suspension alerts, UPI collect/PIN cashback traps, "digital arrest" intimidation calls impersonating police/CBI/TRAI, courier/customs extortion, fake work-from-home task fees, electricity disconnection threats, and malicious `.apk`/AnyDesk screen-sharing scams.

Most generic checkers fail Indian consumers in three ways:
1. **Opaque scores:** Returning `"84% risky"` gives a non-technical user (such as a parent deciding whether to click a link) zero actionable reasoning.
2. **English-only assumptions:** Real Indian scam forwards mix English, Devanagari Hindi (`हिन्दी`), Devanagari numerals (`०-९`), and transliterated Hinglish (`khaata`, `bijali`, `turant`).
3. **Privacy trade-offs:** Storing raw SMS/WhatsApp text or uploaded screenshots creates unnecessary PII exposure.

**TrustCheck's approach:**
- **Evidence over opaque scores:** Every verdict returns structured, masked findings with plain-language explanations and safe next steps.
- **Deterministic verdict engine:** A pure, side-effect-free aggregator computes the verdict from rules, lexical/URL intelligence, and OCR text—never a black-box LLM.
- **Privacy by default:** Raw messages are processed in memory and discarded; only peppered HMAC-SHA256 digests (`text_hash`, `value_hash`) and masked indicators (`+91******3210`, `fr***@ybl`) are stored.
- **Honest limitations:** Unconfigured external checks (`url_reputation`, `ml_classifier`, `simhash_campaign`) are explicitly reported under `checks_not_performed`, and `NO_OBVIOUS_RED_FLAGS` always includes a non-guarantee disclaimer.

---

## 2. Key Features & Supported Indian Scam Categories

### Core Product Capabilities
- **Multi-Modal Verification (`/app`):**
  - **Text Inspection (`POST /v1/checks/text`):** Instant normalization and multilingual rule + URL analysis across English, Hindi, and Hinglish.
  - **URL Inspection (`POST /v1/checks/url`):** IDNA/punycode normalization, Indian bank/UPI/government brand impersonation detection, suspicious TLD/shortener/userinfo checks, and SSRF-hardened redirect unrolling.
  - **Screenshot OCR (`POST /v1/checks/image`):** Magic-byte validation, EXIF stripping, image preprocessing, and async Tesseract OCR (`eng+hin`) via `arq` worker, followed by immediate deletion of image bytes.
- **Guest-First Session + In-Place Account Upgrade:** Users can verify immediately with a guest JWT session, then register (`POST /v1/auth/register`) to upgrade the same `user_id` in place and keep their check history without row copying.
- **Privacy & Deletion Controls (`/history`, `/profile`):** Per-check deletion (`DELETE /v1/checks/{id}`), full account hard-deletion (`DELETE /v1/me`), and a one-click **"Copy safe summary for family"** action containing only masked evidence.

### Covered Indian Scam Playbooks (`scam_rules.yaml`)
| Category | Rule Coverage | Example Indicators |
| :--- | :--- | :--- |
| **Fake KYC & Bank Block** | `en`, `hinglish`, `hi` | Fake SBI/HDFC/ICICI/Axis/Kotak/PNB/Paytm/YONO suspension threats (`kyc`, `pan`, `aadhaar`) |
| **UPI Collect & PIN Fraud** | `en`, `hinglish`, `hi` | Entering UPI PIN or approving collect requests to "receive" cashback or refunds |
| **QR Payment Deception** | `en`, `hinglish`, `hi` | Marketplace/OLX buyers asking sellers to scan QR codes to receive advance money |
| **Digital Arrest & Authority Coercion** | `en`, `hinglish`, `hi` | Impersonation of CBI, TRAI, NCB, ED, Cyber Crime, or Police demanding video-call compliance |
| **Courier & Customs Scams** | `en`, `hinglish`, `hi` | Fake FedEx/DHL/India Post/BlueDart/Delhivery parcel seizure and customs fee demands |
| **Fake Jobs & Task Scams** | `en`, `hinglish`, `hi` | Work-from-home, YouTube/Amazon/Telegram prepaid task scams requesting registration/security fees |
| **Electricity Disconnection** | `en`, `hinglish`, `hi` | Threats of tonight's power/meter disconnection asking victims to call personal numbers |
| **APK & Remote-Access Traps** | `en`, `hinglish`, `hi` | `.apk` sideloading links and AnyDesk/TeamViewer/QuickSupport screen-share requests |
| **Lottery / Prize & Impersonation** | `en`, `hinglish` | KBC/lucky draw processing fee scams and urgent relative/hospital emergency transfers |

---

## 3. Screenshots

Live captures from [`https://web-seven-olive-61.vercel.app/app`](https://web-seven-olive-61.vercel.app/app) and local full-stack runs are stored in [`docs/screenshots/`](docs/screenshots).

### Main Checking Interface (`/app` — Desktop)
![TrustCheck Main Checking Interface](docs/screenshots/workspace-main.png)

### Live Production Verdict Gallery (`/app` — All Four Verdicts)
| `HIGH_RISK` — SBI KYC Scam | `LOOKS_SUSPICIOUS` — Lottery Fee (Hinglish) |
| :---: | :---: |
| ![HIGH_RISK SBI KYC Verdict](docs/screenshots/verdict-high-risk.png) | ![LOOKS_SUSPICIOUS Lottery Fee Verdict](docs/screenshots/verdict-looks-suspicious.png) |

| `NO_OBVIOUS_RED_FLAGS` — Benign Bank SMS | `UNABLE_TO_DETERMINE` — Short Input (`"hi"`) |
| :---: | :---: |
| ![NO_OBVIOUS_RED_FLAGS Benign SMS Verdict](docs/screenshots/verdict-no-obvious-red-flags.png) | ![UNABLE_TO_DETERMINE Short Input Verdict](docs/screenshots/verdict-unable-to-determine.png) |

### Landing, Async Screenshot OCR & Responsive Layouts
| Landing Inspection (`/`) | Async Screenshot OCR (`/app`) |
| :---: | :---: |
| ![TrustCheck Landing Page](docs/screenshots/landing-desktop.png) | ![TrustCheck OCR High Risk Verdict](docs/screenshots/ocr-high-risk-desktop.png) |

| Tablet (`768x1024`) | Mobile (`390x844`) |
| :---: | :---: |
| ![TrustCheck Tablet Layout](docs/screenshots/workspace-tablet.png) | ![TrustCheck Mobile Layout](docs/screenshots/workspace-mobile.png) |

---

## 4. Architecture Diagram

```mermaid
flowchart LR
    Client["Next.js 16 Web App (/web)"] -->|"HTTPS JSON / JWT Bearer"| API["FastAPI Modular Monolith (api/)"]

    subgraph Backend["FastAPI Backend & Worker (backend/app/)"]
        API --> Auth["AuthService (Argon2id + JWT Rotation)"]
        API --> CheckSvc["CheckService (Sync Text/URL & Async OCR)"]
        CheckSvc --> Norm["Normalizer (NFKC, Hinglish, Entity Masking)"]
        Norm --> Rules["RuleEngineAnalyzer (YAML en/hi/hinglish)"]
        Norm --> URL["URLIntelligenceAnalyzer (IDNA, Typosquat, SSRF)"]
        Rules --> Agg["Deterministic Aggregator"]
        URL --> Agg
        Agg --> Exp["TemplateExplanationProvider (en/hi/hinglish)"]
        CheckSvc -->|"202 Accepted + PNG bytes (300s TTL)"| Redis[("Redis 7 (Rate Limit, URL Cache, arq Queue)")]
        Redis --> Worker["arq Worker (Tesseract eng+hin OCR + Heartbeat)"]
        Worker --> Norm
    end

    Auth --> PG[("PostgreSQL 16 (Users, Checks, Findings, HMAC Indicators)")]
    CheckSvc --> PG
    Worker --> PG
```

---

## 5. Tech Stack & Rationale

| Layer | Technology | Why It Is Used Here |
| :--- | :--- | :--- |
| **Web Frontend** | Next.js `16.5.1`, React `19.3.1`, TypeScript, Tailwind CSS `4.3.3`, `lucide-react` | App Router static prerendering (`12/12` routes) with responsive UI, strict TypeScript contracts matching Pydantic schemas, and clean multi-view workflows (`/`, `/app`, `/history`, `/profile`). |
| **API Framework** | FastAPI `0.168.0`, Pydantic `2.14.4`, `pydantic-settings 2.16.4`, Uvicorn `0.56.0` | Async request handling, strict schema validation, custom JSON error envelope stripping raw inputs from validation errors, and OpenAPI docs. |
| **Database & Migrations** | PostgreSQL 16, SQLAlchemy `2.1.10` (`asyncio`), `asyncpg 0.32.0`, Alembic `1.20.1` | Async relational storage for users, check summaries, findings, refresh-token rotation chains, and indexed HMAC indicators, with PgBouncer/Neon TLS normalization. |
| **Cache, Queue & Rate Limiting** | Redis 7 (`redis 5.3.1` Python client), `arq 0.28.0` | Atomic Lua sliding-window rate limiting, 1-hour URL probe caching, ephemeral 300s temporary storage for sanitized OCR PNGs, and async job execution with worker heartbeats. |
| **OCR & Image Hygiene** | Pillow `13.0.0`, `pytesseract 0.3.13`, Tesseract (`eng+hin`) | Strict magic-byte validation, decompression-bomb protection, EXIF-stripping PNG re-encoding, contrast/upscale preprocessing, and bilingual English + Devanagari Hindi extraction. |
| **Security & Observability** | `argon2-cffi 25.1.0`, `pyjwt 2.15.1`, `httpx 0.29.0`, `structlog 26.1.0`, `prometheus-client 0.26.0` | Argon2id password hashing, short-lived JWTs + refresh token reuse detection, custom DNS-validated SSRF HTTP probing, PII-scrubbed JSON logs, and `/metrics` counters/histograms. |
| **Quality & Containers** | Python 3.12, Docker Compose, `ruff 0.17.7`, `mypy 2.4.1` (`strict`), `pytest 9.2.0` | Reproducible containerized lint, strict static typing, unit/integration/security tests, and single-container supervised entrypoint (`app.entrypoint`) for free-tier PaaS hosting. |

*(Note: A Phase 1 Expo React Native client exists in [`mobile/`](mobile/) and is deferred to Phase 2 per [`docs/BACKLOG.md`](docs/BACKLOG.md).)*

---

## 6. System Architecture & Detection Pipeline

The backend is structured as a modular monolith under [`backend/app/`](backend/app/) with strict layer isolation:

```text
backend/app/
├── api/          # HTTP routers (/v1/auth, /v1/checks, /health, /ready, /metrics), auth deps, error envelope
├── services/     # Application use cases (AuthService, CheckService) & idempotency lookup
├── domain/       # Pure Python models, Normalizer, Deterministic Aggregator (zero I/O)
├── analyzers/    # RuleEngineAnalyzer (YAML), URLIntelligenceAnalyzer + SSRF unroller, Tesseract OCR
├── infra/        # Async SQLAlchemy + Neon TLS adapter, Redis sliding-window limiter, TemplateExplanationProvider
├── models/       # SQLAlchemy 2 ORM models (User, Check, FindingRecord, IndicatorRecord, RefreshToken)
├── schemas/      # Pydantic v2 request/response contracts
└── workers/      # arq OCR job worker & periodic Redis liveness heartbeat
```

### Step-by-Step Detection Pipeline
1. **Pure-Python Normalization & Entity Extraction (`app/domain/normalizer.py`):**
   - Applies Unicode `NFKC`, strips zero-width/bidi evasion characters (`\u200b`–`\u200f`, `\u202a`–`\u202e`, `\ufeff`, etc.), and de-obfuscates links (`hxxps://`, `https[:]//`, spaced `[.]` / `(.)` / `{dot}`).
   - Translates Devanagari digits (`०-९` → `0-9`) and applies in-place word-boundary Hinglish normalization (`khaata` → `khata`, `khatam` → `band`, `bijali` → `bijli`, `jaega` → `jayega`, `dalen` → `daalein`, etc.) while keeping `normalized_text` canonical for `text_hash`.
   - Extracts typed entities: URLs/shorteners (`bit.ly`, `rb.gy`, etc.), domains, Indian mobile numbers (`5-5`, `3-3-4`, `4-6`, `4-3-3` formats), UPI handles across Indian PSP suffixes, INR amounts, brand names, and urgency phrases.
2. **Concurrent Analyzers (`app/analyzers/base.py`):**
   - **`RuleEngineAnalyzer`:** Evaluates schema-validated YAML rules ([`scam_rules.yaml`](backend/app/analyzers/rules/scam_rules.yaml)) across English, Hindi, and Hinglish against both canonical and Hinglish-normalized text, applying `benign_context` dampening (e.g., official branch visits, cybercrime advisories) and urgency/contact reinforcement.
   - **`URLIntelligenceAnalyzer`:** Performs lexical checks (userinfo `@` deception, raw IP literals, IDNA/punycode homoglyphs, token-aware brand impersonation & Damerau-Levenshtein typosquatting against official Indian bank/UPI/gov domains including `.bank.in`, shorteners, suspicious TLDs, nested subdomains, plain HTTP) plus bounded (`1.5s` / `1.8s` timeout) SSRF-safe redirect unrolling and Redis caching so lexical findings are never lost if a domain stalls.
   - **`TesseractOCRProvider` (image path):** Validates magic bytes (`JPEG`/`PNG`/`WEBP`), enforces a 5 MB streaming upload cap and 25M pixel decompression-bomb limit, strips EXIF/ICC metadata via PNG re-encoding, applies grayscale autocontrast + 2x upscaling for small images, extracts `eng+hin` text, and feeds it into the same normalizer and analyzers.
3. **Deterministic Aggregator (`app/domain/aggregator.py`):**
   - Weighs completed analyzer findings against config-driven thresholds without LLM involvement.
4. **Explanation Rendering (`app/infra/llm/template_provider.py`):**
   - Maps structured findings, `checks_performed`, and `checks_not_performed` into plain-language `en`, `hi`, and `hinglish` headlines, per-finding `"Why this matters"` explanations, and up to 3 actionable next steps.

> **Deterministic vs. Optional External Intelligence:**  
> All currently active verdicts come strictly from deterministic rules, lexical/SSRF URL checks, and Tesseract OCR. Optional external reputation lookups (`url_reputation` such as Google Safe Browsing / PhishTank), `ml_classifier`, and `simhash_campaign` are **not** enabled and are explicitly disclosed in `checks_not_performed` on every response rather than hidden or simulated.

---

## 7. Verdict System & Thresholds

`aggregate_findings` evaluates inputs strictly in this order (`AggregatorConfig` defaults in [`config.py`](backend/app/core/config.py)):

1. **`UNABLE_TO_DETERMINE`**
   - **Condition:** `normalized_text_length < 6`, `ocr_confidence < 0.60`, or `completed_count == 0` (all analyzers unavailable/timed out).
   - **Example:** `"hi"` (too short to evaluate reliably) or a blurry, low-confidence screenshot.
2. **`HIGH_RISK`**
   - **Condition:** Any `CRITICAL` finding with `confidence >= 0.80`, **or** `>= 2` independent non-ML analyzer sources reporting `HIGH`/`CRITICAL` findings.
   - **Example:** `"Dear SBI Customer, your YONO account will be blocked today because KYC expired. Update at https://sbi-kyc-alert.xyz or call +919876543210."` (triggers `fake_kyc_bank_block_en` + `url_brand_impersonation_sbi`).
3. **`LOOKS_SUSPICIOUS`**
   - **Condition:** Any `HIGH` finding (e.g., single-source high-severity rule, SSRF target, TLS error, punycode), **or** weighted medium/low score `sum >= 0.75` (`medium_severity_weight = 0.6`, `low_severity_weight = 0.2`).
   - **Example (High Severity Rule):** `"Congratulations! Aapne KBC lucky draw mein 25 lakh lottery jeeta hai. Claim karne ke liye WhatsApp +919988776655 par processing fee bhejein."` (`lottery_prize_tax_fee_scam`, `high`, `0.85`).
   - **Example (Medium Combination):** `"Final notice! Verify within 2 hours at https://bit.ly/verify-now"` (`generic_urgency_with_payment_or_link` `0.70` + `url_shortener` `0.65` → weighted `0.81 >= 0.75`).
4. **`NO_OBVIOUS_RED_FLAGS`**
   - **Condition:** Analyzers completed and findings are empty or below `LOOKS_SUSPICIOUS` threshold (e.g., a single benign shortener/TLD or `medium + low` = `0.53 < 0.75`). Always accompanied by a non-guarantee disclaimer.
   - **Example:** `"Dear Customer, Rs 1,250.00 is debited from A/c XX4321 on 13-12-26 via UPI. Avl Bal Rs 24,500.00."`

---

## 8. Privacy & Security Architecture

- **Zero Raw Text Persistence by Default:** `checks` stores `text_hash` (peppered HMAC-SHA256 keyed by `INDICATOR_PEPPER`) and `input_length`, never the submitted text.
- **Masked Indicator & Evidence Storage:** Only masked values (`+91******3210`, `fr***@ybl`, `sbi-kyc-alert.xyz/path` without query strings) and redacted evidence snippets (`<= 180` chars) are stored in PostgreSQL.
- **Ephemeral Screenshot Handling:** Uploaded images are verified by magic bytes, capped at 5 MB, stripped of EXIF/ICC metadata, stored transiently in Redis (`trustcheck:ocr:tmp:{check_id}`, 300s TTL), and deleted in a `finally:` block immediately after OCR finishes or fails.
- **SSRF Defense (`app/analyzers/url/ssrf.py`):** Restricts schemes to `http`/`https` and ports to `80`/`443`, resolves DNS before every HTTP hop (`max_hops = 5`), rejects private/loopback/link-local/CGNAT/reserved/cloud-metadata (`169.254.169.254`)/IPv6-internal/obfuscated decimal-octal-hex IPs, and blocks DNS rebinding across redirects.
- **Fail-Closed Redis Sliding-Window Rate Limiting:** Atomic Lua sorted-set limiter keyed by HMAC-hashed caller identity (`CF-Connecting-IP` / `True-Client-IP` / right-side `X-Forwarded-For` behind trusted proxies). If Redis is unavailable, protected endpoints return `503 RATE_LIMIT_UNAVAILABLE` rather than failing open.
- **Auth & Log Hygiene:** Argon2id password hashing, 15-minute access JWTs, 30-day rotating refresh tokens with reuse-detection family revocation, production startup checks rejecting default dev secrets, and `structlog` scrubbing of Bearer tokens, phones, UPIs, URLs, and sensitive keys.

---

## 9. Local Setup Instructions

### Prerequisites
- Docker & Docker Compose (runs Python 3.12 API, `arq` worker with Tesseract `eng+hin`, PostgreSQL 16, and Redis 7)
- Node.js 20+ & npm (for the Next.js frontend)

### 1. Start Backend, PostgreSQL 16, Redis 7 & OCR Worker
```bash
git clone https://github.com/rzzant/trustcheck.git
cd trustcheck
cp .env.example .env
docker-compose up -d --build
make migrate
```

Verify health and readiness:
```bash
curl -s http://localhost:8000/health
curl -s http://localhost:8000/ready
```

### 2. Start the Next.js Web Frontend
```bash
cd web
cp .env.example .env.local
npm install
npm run dev
```

Open `http://localhost:3000` (and `/app` for text, URL, and screenshot checks).

---

## 10. API Documentation

Base URL (local): `http://localhost:8000`  
Standard error envelope on `4xx`/`5xx`: `{"error": {"code": "...", "message": "...", "request_id": "...", "details": [...]}}`

### Key Endpoints
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Public | Liveness check (`{"status": "ok"}`) |
| `GET` | `/ready` | Public | Readiness check (`database`, `redis`, `worker` heartbeat) |
| `GET` | `/metrics` | `X-Metrics-Token` | Prometheus metrics |
| `POST` | `/v1/auth/guest` | Public | Create guest session (`201`, returns JWT + refresh token) |
| `POST` | `/v1/auth/register` | Optional Guest Bearer | Register or upgrade guest account in place (`201`) |
| `POST` | `/v1/auth/login` | Public | Email/password login (`200`) |
| `POST` | `/v1/auth/refresh` | Public | Rotate refresh token (`200`, revokes family on reuse) |
| `DELETE` | `/v1/me` | Bearer | Hard-delete user and cascade all checks/tokens (`204`) |
| `POST` | `/v1/checks/text` | Bearer | Synchronous text check (`en` \| `hi` \| `hinglish`, supports `Idempotency-Key`) |
| `POST` | `/v1/checks/url` | Bearer | Synchronous URL inspection & SSRF-safe unrolling |
| `POST` | `/v1/checks/image` | Bearer | Multipart image upload (`<= 5 MB`), returns `202 Accepted` + `check_id` |
| `GET` | `/v1/checks/history` | Bearer | Cursor-paginated check summaries (`limit`, `cursor`) |
| `GET` | `/v1/checks/{check_id}` | Bearer | Poll or inspect completed check details (`404` if not owner) |
| `DELETE` | `/v1/checks/{check_id}` | Bearer | Delete individual check (`204`) |

### Example: Create Guest Session & Check Suspicious Text
**Request:**
```bash
TOKEN=$(curl -s -X POST http://localhost:8000/v1/auth/guest \
  -H "Content-Type: application/json" \
  -d '{"language":"en"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

curl -s -X POST http://localhost:8000/v1/checks/text \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Dear SBI Customer, your YONO account will be blocked today because KYC expired. Update at https://sbi-kyc-alert.xyz or call +919876543210.",
    "language": "en"
  }'
```

**Response (`200 OK`, observed output with `processing_ms` illustrative):**
```json
{
  "id": "8c7c3981-2b81-407c-95e5-e2beb62bf1d5",
  "input_type": "text",
  "status": "completed",
  "verdict": "HIGH_RISK",
  "language": "en",
  "headline": "High risk — strong signs of a known scam pattern",
  "explanation": "Threatens bank account or KYC suspension while pushing a link or phone number. Indian banks never ask you to update KYC via random SMS links.",
  "findings": [
    {
      "indicator": "fake_kyc_bank_block_en",
      "category": "fake_kyc",
      "severity": "critical",
      "confidence": 0.95,
      "source": "rules",
      "evidence_masked": "account will be blocked today because KYC expired",
      "explanation": "Threatens bank account or KYC suspension while pushing a link or phone number. Indian banks never ask you to update KYC via random SMS links.",
      "explanation_key": "exp.fake_kyc_block",
      "action_key": "act.contact_bank_official"
    },
    {
      "indicator": "url_brand_impersonation_sbi",
      "category": "typosquatting",
      "severity": "critical",
      "confidence": 0.92,
      "source": "url",
      "evidence_masked": "sbi-kyc-alert.xyz",
      "explanation": "Mimics a well-known Indian bank, UPI, courier, or government brand on an unofficial domain.",
      "explanation_key": "exp.url_brand_impersonation",
      "action_key": "act.contact_bank_official"
    },
    {
      "indicator": "url_suspicious_tld_xyz",
      "category": "suspicious_domain",
      "severity": "medium",
      "confidence": 0.65,
      "source": "url",
      "evidence_masked": "sbi-kyc-alert.xyz",
      "explanation": "Uses a low-cost domain extension frequently abused in phishing campaigns.",
      "explanation_key": "exp.url_suspicious_tld",
      "action_key": "act.pause_and_verify"
    }
  ],
  "next_steps": [
    "Do not click the link. Call your bank using the number on the back of your debit/credit card.",
    "Pause and verify through an official app or phone number you look up yourself."
  ],
  "disclaimer": "This assessment is based on automated pattern checks and is not legal or financial advice.",
  "checks_performed": ["text_rules", "url_intelligence"],
  "checks_not_performed": [
    "url_reputation (not_checked: no API key configured)",
    "ml_classifier (not_checked)",
    "simhash_campaign (not_checked)"
  ],
  "ocr_confidence": null,
  "processing_ms": 36,
  "created_at": "2026-12-13T13:28:32.505652Z"
}
```

### Example: Async Screenshot Check (`POST /v1/checks/image`)
```bash
curl -s -X POST http://localhost:8000/v1/checks/image \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@screenshot.png" \
  -F "language=en"
# Returns 202 Accepted: {"check_id":"...","status":"queued","poll_after_ms":800}
# Poll GET /v1/checks/{check_id} until status is "completed" or "failed"
```

---

## 11. Testing & Verification Results

All backend checks run inside the Python 3.12 Docker container against live PostgreSQL 16 and Redis 7 services (`Makefile` targets), and frontend checks run inside `web/`:

| Suite / Check | Command | Observed Result |
| :--- | :--- | :--- |
| **Backend Lint & Format** | `make lint` (`ruff check app tests` + `ruff format --check app tests`) | Passed (`68` files formatted) |
| **Backend Static Typing** | `make typecheck` (`mypy app` with `strict = true`) | Passed (`Success: no issues found in 56 source files`) |
| **Backend Test Suite** | `docker-compose exec -T api pytest -v` | **44 passed** (unit, live Postgres/Redis integration, rate limiting, SSRF, PII canary, all 4 verdicts end-to-end) |
| **Frontend Lint** | `cd web && npm run lint` | Passed |
| **Frontend Typecheck** | `cd web && npm run typecheck` (`tsc --noEmit`) | Passed |
| **Frontend Production Build** | `cd web && npm run build` | Passed (`12/12` static routes built) |

*(Note: `web/` currently verifies compilation and static correctness via ESLint, TypeScript, and `next build` without a separate browser/DOM test runner.)*

---

## 12. Production Deployment

- **Web Frontend (Vercel):** https://web-seven-olive-61.vercel.app
- **Backend API & Embedded OCR Worker (Render + Neon PostgreSQL + Upstash Redis):** https://trustcheck-mghr.onrender.com
  - Health endpoint: https://trustcheck-mghr.onrender.com/health (`{"status":"ok"}`)
  - Readiness endpoint: https://trustcheck-mghr.onrender.com/ready (`{"status":"ready","database":"ok","redis":"ok","worker":"alive"}`)
- **Production Configuration Notes:**
  - Single-container hosting runs `python -m app.entrypoint` (`RUN_EMBEDDED_WORKER=true`, `ARQ_MAX_JOBS=1`) so both `uvicorn` and `arq` are supervised together; if either exits unexpectedly, the container exits non-zero.
  - Ensure `CORS_ORIGINS` on Render explicitly includes `https://web-seven-olive-61.vercel.app` (without a trailing slash) for browser cross-origin calls.

---

## 13. Known Limitations & Future Improvements

### Known Limitations
- **Deterministic heuristics only:** Detection relies on curated YAML patterns, domain/URL heuristics, and Tesseract OCR. Novel social-engineering phrasing or zero-day phishing domains not matching existing rules or brand-impersonation checks may return `NO_OBVIOUS_RED_FLAGS`.
- **No active ML, LLM, or external threat feeds:** `url_reputation`, `ml_classifier`, and `simhash_campaign` are not enabled in this release and are always listed in `checks_not_performed`. There is no Gemini or external LLM integration.
- **No safety guarantee:** `NO_OBVIOUS_RED_FLAGS` indicates only that no known pattern matched the performed checks—never that a message or link is safe.
- **OCR clarity dependency:** Screenshot accuracy depends on image resolution and text contrast; low-confidence reads (`< 0.60`) return `UNABLE_TO_DETERMINE`.

### Planned Roadmap (`docs/BACKLOG.md`)
- Optional external URL reputation adapter (Google Safe Browsing / PhishTank) and cached RDAP domain-age lookup
- Lightweight calibrated ML text classifier (TF-IDF + Logistic Regression) with `docs/EVALUATION.md`
- 64-bit SimHash campaign clustering (`campaigns`, `campaign_members`) and user feedback/report endpoints
- Scheduled 90-day retention purge cron job and GitHub Actions CI pipeline
- Phase 2 parity for the Expo mobile client (`/mobile`)
