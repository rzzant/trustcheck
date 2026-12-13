import ipaddress

import httpx
import pytest
from app.analyzers.url.analyzer import URLIntelligenceAnalyzer
from app.analyzers.url.ssrf import (
    SSRFBlockedError,
    UnsafeURLError,
    resolve_and_validate_host,
    safe_unroll_redirects,
    validate_and_normalize_url,
)

pytestmark = pytest.mark.security


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://127.0.0.1/admin",
        "http://10.0.0.5/internal",
        "http://172.16.0.1/secret",
        "http://192.168.1.1/router",
        "http://169.254.169.254/latest/meta-data/",
        "http://2130706433/",  # decimal 127.0.0.1
        "http://0x7f000001/",  # hex 127.0.0.1
        "http://0177.0.0.1/",  # octal 127.0.0.1
        "http://[::1]/",
        "http://[fe80::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://localhost/health",
    ],
)
def test_ssrf_blocks_private_loopback_and_obfuscated_ips(bad_url: str) -> None:
    with pytest.raises(SSRFBlockedError):
        validate_and_normalize_url(bad_url)


@pytest.mark.parametrize(
    "bad_scheme_or_port",
    [
        "file:///etc/passwd",
        "javascript:alert(1)",
        "ftp://example.com/file",
        "https://example.com:8443/login",
    ],
)
def test_rejects_unsafe_schemes_and_ports(bad_scheme_or_port: str) -> None:
    with pytest.raises(UnsafeURLError):
        validate_and_normalize_url(bad_scheme_or_port)


@pytest.mark.asyncio
async def test_dns_rebinding_and_redirect_to_internal_are_blocked() -> None:
    async def rebinding_resolver(_host: str, _port: int) -> list[ipaddress.IPv4Address]:
        return [ipaddress.ip_address("10.20.30.40")]  # type: ignore[list-item]

    with pytest.raises(SSRFBlockedError):
        await resolve_and_validate_host("evil.example", 443, resolver=rebinding_resolver)

    async def public_resolver(host: str, _port: int) -> list[ipaddress.IPv4Address]:
        if host == "redirector.example":
            return [ipaddress.ip_address("93.184.216.34")]  # type: ignore[list-item]
        return [ipaddress.ip_address("127.0.0.1")]  # type: ignore[list-item]

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "http://127.0.0.1/metadata"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        trace = await safe_unroll_redirects(
            "https://redirector.example/go",
            resolver=public_resolver,
            http_client=client,
        )

    assert trace.blocked_reason is not None
    assert "127.0.0.1" in trace.final_url


@pytest.mark.asyncio
async def test_url_analyzer_flags_lookalike_indian_bank_domain() -> None:
    analyzer = URLIntelligenceAnalyzer(enable_network_probe=False)
    findings, rep_checked = await analyzer.analyze_single_url("https://sbi-kyc-update.xyz/login")
    assert rep_checked is False
    indicators = {f.indicator for f in findings}
    assert "url_brand_impersonation_sbi" in indicators
    assert "url_suspicious_tld_xyz" in indicators

    for official_url in (
        "https://www.onlinesbi.sbi/",
        "https://onlinesbi.sbi.bank.in/",
        "https://hdfcbank.bank.in/",
        "https://www.taxis.com/",
        "https://apis.com/docs",
        "https://newsbit.com/",
    ):
        official_findings, _ = await analyzer.analyze_single_url(official_url)
        assert official_findings == []

    www_typosquat, _ = await analyzer.analyze_single_url("https://www.0nlinesbi.xyz/login")
    assert any(f.indicator == "url_brand_impersonation_sbi" for f in www_typosquat)
