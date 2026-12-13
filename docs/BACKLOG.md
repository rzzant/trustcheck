# TrustCheck Backlog (`docs/BACKLOG.md`)

Items intentionally deferred so every shipped feature is genuinely functional with zero fake stubs:

## Phase 2 — Mobile Polish & Distribution
- Expand `/mobile` (Expo React Native) beyond the Phase 1 text-check slice to full parity (URL & screenshot flows, tokenized theme, onboarding, swipe-to-delete history)

## Future Detection & Abuse Controls
- Redis sliding-window rate limiting (`X-RateLimit-*`, `Retry-After`) & 24h `Idempotency-Key` request-hash conflict enforcement (`422`)
- Full 60+ benign / 80+ scam regression fixture sets and optional external reputation provider adapter (Google Safe Browsing / PhishTank API key integration; currently reports `not_checked` honestly)
- RDAP domain-age lookup (cached)
- ML TF-IDF + Logistic Regression classifier + `docs/EVALUATION.md`
- Provider-agnostic LLM explanation adapter with post-validation (layered over `TemplateExplanationProvider`)

## Future Platform & Operations
- 64-bit SimHash + 4x16-bit band campaign clustering (`campaigns`, `campaign_members`)
- `POST /v1/checks/{id}/feedback` & `POST /v1/reports`
- Scheduled 90-day retention purge cron job
- GitHub Actions CI workflow & Locust/k6 load-test benchmarks
