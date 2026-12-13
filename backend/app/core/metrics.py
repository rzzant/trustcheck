from prometheus_client import Counter, Histogram

HTTP_REQUESTS_TOTAL = Counter(
    "trustcheck_http_requests_total",
    "Total HTTP requests handled by TrustCheck API",
    ["method", "path", "status_code"],
)

CHECKS_TOTAL = Counter(
    "trustcheck_checks_total",
    "Total checks completed by input type and verdict",
    ["input_type", "verdict"],
)

ANALYZER_DURATION_SECONDS = Histogram(
    "trustcheck_analyzer_duration_seconds",
    "Execution duration of individual analyzers",
    ["analyzer", "status"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

RATE_LIMIT_REJECTIONS_TOTAL = Counter(
    "trustcheck_rate_limit_rejections_total",
    "Total requests rejected by sliding-window rate limiter or Redis outage fail-closed guard",
    ["scope", "reason"],
)
