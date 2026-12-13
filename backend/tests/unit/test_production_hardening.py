import ssl
import sys

import pytest
from app.core.config import Settings
from app.entrypoint import ProcessSpec, build_process_specs, run_supervisor
from app.infra.db.session import prepare_asyncpg_database_config
from app.infra.redis.rate_limit import extract_client_ip
from app.workers.main import WorkerSettings, build_heartbeat_cron
from fastapi import Request
from pydantic import ValidationError

pytestmark = pytest.mark.unit


def _prod_base_kwargs() -> dict[str, object]:
    return {
        "environment": "production",
        "jwt_secret_key": "prod-super-strong-jwt-secret-key-at-least-32-chars",
        "indicator_pepper": "prod-strong-hmac-pepper-at-least-16",
        "metrics_token": "prod-metrics-secret-token-value",
        "cors_origins": ["https://trustcheck.example"],
    }


def test_production_rejects_default_secrets_and_allows_strong_secrets() -> None:
    valid = Settings(**_prod_base_kwargs())  # type: ignore[arg-type]
    assert valid.environment == "production"

    for bad_field in ("jwt_secret_key", "indicator_pepper", "metrics_token"):
        kwargs = _prod_base_kwargs()
        kwargs.pop(bad_field)
        with pytest.raises(ValidationError):
            Settings(**kwargs)  # type: ignore[arg-type]

    empty_cors = _prod_base_kwargs()
    empty_cors["cors_origins"] = []
    with pytest.raises(ValidationError):
        Settings(**empty_cors)  # type: ignore[arg-type]


def test_neon_postgres_url_normalization_and_asyncpg_tls() -> None:
    neon_url = (
        "postgresql://neondb_owner:secret_pw@ep-cool-rain-123.us-east-2.aws.neon.tech/"
        "neondb?sslmode=require&channel_binding=require"
    )
    cleaned, connect_args = prepare_asyncpg_database_config(neon_url)
    assert cleaned == (
        "postgresql+asyncpg://neondb_owner:secret_pw@"
        "ep-cool-rain-123.us-east-2.aws.neon.tech/neondb"
    )
    assert connect_args == {"ssl": "require"}

    pooled_neon_url = (
        "postgresql://neondb_owner:secret_pw@ep-cool-rain-123-pooler.us-east-2.aws.neon.tech/"
        "neondb?sslmode=require&channel_binding=require"
    )
    cleaned_pooled, pooled_args = prepare_asyncpg_database_config(pooled_neon_url)
    assert cleaned_pooled == (
        "postgresql+asyncpg://neondb_owner:secret_pw@"
        "ep-cool-rain-123-pooler.us-east-2.aws.neon.tech/neondb"
    )
    assert pooled_args == {
        "ssl": "require",
        "statement_cache_size": 0,
        "prepared_statement_cache_size": 0,
    }

    verify_url = "postgres://u:p@ep-abc.aws.neon.tech/db?sslmode=verify-full&application_name=api"
    cleaned_verify, verify_args = prepare_asyncpg_database_config(verify_url)
    assert cleaned_verify == "postgresql+asyncpg://u:p@ep-abc.aws.neon.tech/db?application_name=api"
    assert isinstance(verify_args["ssl"], ssl.SSLContext)
    assert verify_args["ssl"].verify_mode == ssl.CERT_REQUIRED
    assert verify_args["ssl"].check_hostname is True

    local_url = "postgresql+asyncpg://trustcheck:pw@postgres:5432/trustcheck"
    cleaned_local, local_args = prepare_asyncpg_database_config(local_url)
    assert cleaned_local == local_url
    assert local_args == {}


def test_heartbeat_cron_respects_intervals() -> None:
    cron_30 = build_heartbeat_cron(30)
    assert cron_30.second == {0, 30}
    assert cron_30.run_at_startup is True

    cron_60 = build_heartbeat_cron(60)
    assert cron_60.second == {0}
    assert cron_60.run_at_startup is True
    assert WorkerSettings.max_jobs == 1


def test_render_proxy_client_ip_extraction() -> None:
    def _req(headers: list[tuple[bytes, bytes]], client_host: str = "10.0.0.5") -> Request:
        return Request(
            {
                "type": "http",
                "method": "POST",
                "path": "/v1/auth/guest",
                "headers": headers,
                "client": (client_host, 12345),
            }
        )

    trusted = Settings(trust_proxy_headers=True, trusted_proxy_hops=1)
    # Cloudflare CF-Connecting-IP overrides forged leftmost X-Forwarded-For and X-Real-IP
    req_cf = _req(
        [
            (b"x-forwarded-for", b"1.2.3.4, 203.0.113.42"),
            (b"x-real-ip", b"9.9.9.9"),
            (b"cf-connecting-ip", b"203.0.113.42"),
        ]
    )
    assert extract_client_ip(req_cf, trusted) == "203.0.113.42"

    # Ignore X-Real-IP and forged leftmost X-Forwarded-For; use proxy-appended hop
    req_xff = _req(
        [
            (b"x-real-ip", b"8.8.8.8"),
            (b"x-forwarded-for", b"1.2.3.4, invalid, 198.51.100.77"),
        ]
    )
    assert extract_client_ip(req_xff, trusted) == "198.51.100.77"

    # Two-hop proxy chain (<forged>, <real_client>, <internal_proxy>) with trusted_proxy_hops=2
    two_hop = Settings(trust_proxy_headers=True, trusted_proxy_hops=2)
    req_two = _req([(b"x-forwarded-for", b"1.2.3.4, 198.51.100.77, 10.0.0.2")])
    assert extract_client_ip(req_two, two_hop) == "198.51.100.77"

    # When proxy headers disabled, ignore headers and use direct socket host
    untrusted = Settings(trust_proxy_headers=False)
    assert extract_client_ip(req_cf, untrusted) == "10.0.0.5"


def test_embedded_worker_process_specs_and_failure_isolation() -> None:
    base = _prod_base_kwargs()
    standalone = build_process_specs(Settings(**base), port="10000")  # type: ignore[arg-type]
    assert [s.name for s in standalone] == ["api"]
    assert "10000" in standalone[0].cmd

    embedded = build_process_specs(
        Settings(**base, run_embedded_worker=True),  # type: ignore[arg-type]
        port="10000",
    )
    assert [s.name for s in embedded] == ["api", "worker"]

    # If one supervised child crashes, supervisor terminates its sibling and exits non-zero
    crash_specs = [
        ProcessSpec(name="api", cmd=(sys.executable, "-c", "import time; time.sleep(30)")),
        ProcessSpec(name="worker", cmd=(sys.executable, "-c", "import sys; sys.exit(2)")),
    ]
    exit_code = run_supervisor(crash_specs, poll_interval_seconds=0.05)
    assert exit_code == 2
