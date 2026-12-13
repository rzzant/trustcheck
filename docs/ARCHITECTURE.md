# TrustCheck Architecture (`docs/ARCHITECTURE.md`)

## System Overview

TrustCheck is a **modular monolith** built for low-latency consumer scam verification across India, prioritizing deterministic evidence over opaque AI scores and privacy-first storage over raw message retention.

```text
+--------------------------+        HTTPS / JSON        +-------------------------------+
|  Next.js Web App (/web)  | -------------------------> | FastAPI Modular Monolith      |
|  - Landing & Live Demo   |                            | (/v1/auth, /v1/checks)        |
|  - Text / URL / OCR UI   | <------------------------- +-------------------------------+
|  - History & Profile     |   200 Sync / 202 Poll        |              |              |
+--------------------------+                              v              v              v
                                                  +------------+  +------------+  +------------+
                                                  | PostgreSQL |  |  Redis 7   |  | arq Worker |
                                                  | 16 (Async) |  | Cache/Pool |  | OCR + Cron |
                                                  +------------+  +------------+  +------------+
```

## Detection Pipeline

1. **Normalization (`app/domain/normalizer.py`)**: Pure Python NFKC normalization, zero-width/bidi stripping, `hxxp`/`[.]` de-obfuscation, and typed extraction for URLs, Indian mobile numbers, UPI handles, INR amounts, brands, and urgency phrases.
2. **Concurrent Analyzers (`app/analyzers/`)**:
   - `RuleEngineAnalyzer`: Schema-validated YAML rules (`scam_rules.yaml`) covering Indian KYC, UPI collect/PIN, QR deception, digital arrest, courier/customs, fake job fees, electricity disconnection, and APK/remote-access traps across English, Hindi, and Hinglish, with benign-context dampening.
   - `URLIntelligenceAnalyzer`: IDNA/punycode normalization, brand typosquatting/confusable checks, shortener/TLD heuristics, Redis probe cache, and SSRF-hardened redirect unroller (`ssrf.py`) that validates DNS and rejects private/loopback/link-local/IPv6-internal/cloud-metadata IPs on every hop.
   - `TesseractOCRProvider`: Validates uploaded images strictly via magic bytes, enforces a 5 MB streaming cap and decompression-bomb limit, strips EXIF/metadata, runs `eng+hin` OCR asynchronously via `arq`, and immediately deletes image bytes.
3. **Deterministic Aggregator (`app/domain/aggregator.py`)**: Pure function mapping findings into `HIGH_RISK`, `LOOKS_SUSPICIOUS`, `NO_OBVIOUS_RED_FLAGS`, or `UNABLE_TO_DETERMINE` using config-driven thresholds.
4. **Explanation Layer (`app/infra/llm/template_provider.py`)**: Renders plain-language headlines, per-finding explanations ("why this matters"), and safe next steps in English, Hindi, or Hinglish strictly from structured findings.

## Privacy & Security Boundaries

- **No raw message storage by default**: `checks.text_hash` and `indicators.value_hash` store peppered HMAC-SHA256 digests (`INDICATOR_PEPPER`), never plain hashes.
- **Masked persistence**: Phone numbers (`+91******3210`), UPI IDs (`sc***@okaxis`), and URLs are masked before DB storage and scrubbed from `structlog` JSON logs.
- **In-place guest upgrade**: `POST /v1/auth/register` with a guest Bearer token updates the existing `users` row so check history carries forward with zero row copying.
- **Honest limitations**: Unconfigured external reputation providers report `not_checked`, and `NO_OBVIOUS_RED_FLAGS` always includes a non-guarantee disclaimer.
