import asyncio
import json
import re
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlparse

from redis.asyncio import Redis

from app.analyzers.url.ssrf import (
    RedirectTrace,
    SSRFBlockedError,
    UnsafeURLError,
    safe_unroll_redirects,
    validate_and_normalize_url,
)
from app.core.logging import get_logger
from app.core.security import hmac_sha256_hex
from app.domain.entities import NormalizedInput
from app.domain.normalizer import mask_url
from app.domain.verdict import AnalyzerSource, Finding, Severity

logger = get_logger(__name__)

_SHORTENER_DOMAINS = frozenset(
    {
        "bit.ly",
        "tinyurl.com",
        "t.co",
        "rb.gy",
        "cutt.ly",
        "is.gd",
        "shorturl.at",
        "ow.ly",
        "tiny.cc",
        "goo.gl",
    }
)

_SUSPICIOUS_TLDS = frozenset(
    {
        "xyz",
        "top",
        "click",
        "tk",
        "ml",
        "ga",
        "cf",
        "gq",
        "shop",
        "vip",
        "online",
        "site",
        "club",
        "cfd",
        "icu",
        "buzz",
        "work",
    }
)

# Curated official Indian bank, UPI, government, and courier domains (including RBI .bank.in)
_OFFICIAL_BRAND_DOMAINS: dict[str, tuple[str, ...]] = {
    "sbi": ("sbi.co.in", "onlinesbi.sbi", "sbi.bank.in", "onlinesbi.sbi.bank.in", "sbicard.com"),
    "hdfc": ("hdfcbank.com", "hdfc.com", "hdfc.bank.in", "hdfcbank.bank.in"),
    "icici": ("icicibank.com", "icici.bank.in", "icicibank.bank.in"),
    "axis": ("axisbank.com", "axis.bank.in", "axisbank.bank.in"),
    "kotak": ("kotak.com", "kotakbank.com", "kotak.bank.in", "kotakbank.bank.in"),
    "pnb": ("pnbindia.in", "pnb.bank.in", "pnbindia.bank.in"),
    "paytm": ("paytm.com", "paytmbank.com", "paytmbank.bank.in"),
    "phonepe": ("phonepe.com",),
    "gpay": ("pay.google.com", "google.com"),
    "npci": ("npci.org.in", "bhimupi.org.in"),
    "uidai": ("uidai.gov.in", "myaadhaar.uidai.gov.in"),
    "incometax": ("incometax.gov.in", "incometaxindia.gov.in"),
    "indiapost": ("indiapost.gov.in",),
    "delhivery": ("delhivery.com",),
    "bluedart": ("bluedart.com",),
    "fedex": ("fedex.com",),
    "amazon": ("amazon.in", "amazon.com"),
    "flipkart": ("flipkart.com",),
    "irctc": ("irctc.co.in",),
    "epfo": ("epfindia.gov.in",),
    "bescom": ("bescom.karnataka.gov.in", "bescom.co.in"),
}

_BRAND_KEYWORDS = tuple(_OFFICIAL_BRAND_DOMAINS.keys())
_BRAND_LABEL_SPLIT_RE = re.compile(r"[.\-]+")
_PHISHING_BRAND_AFFIXES = (
    "kyc",
    "bank",
    "login",
    "verify",
    "update",
    "alert",
    "secure",
    "support",
    "care",
    "help",
    "pay",
    "card",
    "yono",
    "online",
    "netbanking",
    "refund",
    "reward",
    "claim",
    "customs",
    "parcel",
    "app",
    "upi",
    "my",
    "official",
)


@dataclass(frozen=True, slots=True)
class ReputationCheckResult:
    status: str  # "not_checked" | "flagged" | "clean"
    provider: str
    detail: str | None = None


class ReputationProvider(Protocol):
    """Interface for external URL reputation lookups (Safe Browsing, PhishTank)."""

    async def check_url(self, url: str) -> ReputationCheckResult: ...


class NoopReputationProvider:
    """Honest fallback when no external reputation API key is configured."""

    async def check_url(self, url: str) -> ReputationCheckResult:  # noqa: ARG002
        return ReputationCheckResult(
            status="not_checked",
            provider="reputation_api",
            detail="No external URL reputation API key configured",
        )


def _deconfuse_domain_label(label: str) -> str:
    return (
        label.lower()
        .replace("0", "o")
        .replace("1", "l")
        .replace("3", "e")
        .replace("5", "s")
        .replace("rn", "m")
        .replace("vv", "w")
    )


def _damerau_levenshtein(a: str, b: str) -> int:
    len_a, len_b = len(a), len(b)
    dp = [[0] * (len_b + 1) for _ in range(len_a + 1)]
    for i in range(len_a + 1):
        dp[i][0] = i
    for j in range(len_b + 1):
        dp[0][j] = j
    for i in range(1, len_a + 1):
        for j in range(1, len_b + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                dp[i][j] = min(dp[i][j], dp[i - 2][j - 2] + cost)
    return dp[len_a][len_b]


def _is_official_domain(host: str, brand: str) -> bool:
    official_list = _OFFICIAL_BRAND_DOMAINS[brand]
    return any(host == dom or host.endswith(f".{dom}") for dom in official_list)


def _host_matches_brand_token(host: str, brand: str) -> bool:
    """Match brand on token boundaries or brand+affix compounds, avoiding words like 'taxis'."""
    tokens = [tok for tok in _BRAND_LABEL_SPLIT_RE.split(host) if tok]
    if brand in tokens:
        return True
    if len(brand) >= 5 and brand in host:
        return True
    for tok in tokens:
        if len(brand) < len(tok) and (tok.startswith(brand) or tok.endswith(brand)):
            remainder = tok[len(brand) :] if tok.startswith(brand) else tok[: -len(brand)]
            if any(affix in remainder for affix in _PHISHING_BRAND_AFFIXES):
                return True
    return False


def _detect_brand_impersonation(host: str) -> tuple[str, str] | None:
    """Return (brand, reason) if host impersonates a known Indian brand."""
    deconfused_host = _deconfuse_domain_label(host)
    host_labels = [part for part in deconfused_host.split(".")[:-1] if part and part != "www"]

    for brand, official_domains in _OFFICIAL_BRAND_DOMAINS.items():
        if _is_official_domain(host, brand):
            return None

        if _host_matches_brand_token(host, brand) or _host_matches_brand_token(
            deconfused_host, brand
        ):
            return brand, f"Uses '{brand}' outside official domains ({official_domains[0]})"

        for candidate_label in host_labels:
            for official in official_domains:
                official_sld = official.split(".")[0]
                if (
                    len(official_sld) >= 5
                    and _damerau_levenshtein(candidate_label, official_sld) <= 1
                ):
                    return brand, f"Closely mimics official domain '{official}'"
    return None


class URLIntelligenceAnalyzer:
    """Async URL analyzer with lexical/typosquat checks, SSRF-safe redirects, and Redis caching."""

    name = "url_intelligence"
    source = AnalyzerSource.URL

    def __init__(
        self,
        *,
        redis: Redis | None = None,
        pepper: str = "url-cache-default",
        reputation_provider: ReputationProvider | None = None,
        enable_network_probe: bool = True,
    ) -> None:
        self._redis = redis
        self._pepper = pepper
        self._reputation = reputation_provider or NoopReputationProvider()
        self._enable_network_probe = enable_network_probe

    async def _probe_with_cache(self, url: str) -> RedirectTrace | None:
        if not self._enable_network_probe:
            return None

        cache_key = f"trustcheck:url_probe:{hmac_sha256_hex(url, self._pepper)}"
        if self._redis is not None:
            try:
                cached = await self._redis.get(cache_key)
                if cached:
                    data = json.loads(cached)
                    return RedirectTrace(
                        initial_url=data["initial_url"],
                        final_url=data["final_url"],
                        hops=tuple(data["hops"]),
                        status_code=data["status_code"],
                        tls_ok=data["tls_ok"],
                        blocked_reason=data.get("blocked_reason"),
                        probe_error=data.get("probe_error"),
                    )
            except Exception as exc:  # noqa: BLE001
                logger.warning("url_cache_read_failed", exc_type=type(exc).__name__)

        try:
            trace = await asyncio.wait_for(
                safe_unroll_redirects(url, hop_timeout=1.0, total_timeout=1.5),
                timeout=1.8,
            )
        except TimeoutError:
            logger.warning("url_probe_timeout")
            return None
        if self._redis is not None:
            try:
                payload = {
                    "initial_url": trace.initial_url,
                    "final_url": trace.final_url,
                    "hops": list(trace.hops),
                    "status_code": trace.status_code,
                    "tls_ok": trace.tls_ok,
                    "blocked_reason": trace.blocked_reason,
                    "probe_error": trace.probe_error,
                }
                await self._redis.set(cache_key, json.dumps(payload), ex=3600)
            except Exception as exc:  # noqa: BLE001
                logger.warning("url_cache_read_failed", exc_type=type(exc).__name__)
        return trace

    def _lexical_findings(self, raw_url: str) -> tuple[list[Finding], str]:
        findings: list[Finding] = []
        validated = validate_and_normalize_url(raw_url)
        host = validated.ascii_host
        masked = mask_url(validated.normalized_url)

        if validated.has_userinfo:
            findings.append(
                Finding(
                    indicator="url_userinfo_trick",
                    category="url_deception",
                    evidence=masked,
                    severity=Severity.CRITICAL,
                    confidence=0.90,
                    explanation_key="exp.url_userinfo",
                    recommended_action_key="act.pause_and_verify",
                    source=self.source,
                )
            )

        if validated.is_ip_literal:
            findings.append(
                Finding(
                    indicator="url_ip_literal",
                    category="url_deception",
                    evidence=masked,
                    severity=Severity.HIGH,
                    confidence=0.80,
                    explanation_key="exp.url_ip_literal",
                    recommended_action_key="act.pause_and_verify",
                    source=self.source,
                )
            )

        if "xn--" in host:
            findings.append(
                Finding(
                    indicator="url_punycode_homoglyph",
                    category="typosquatting",
                    evidence=masked,
                    severity=Severity.HIGH,
                    confidence=0.85,
                    explanation_key="exp.url_punycode",
                    recommended_action_key="act.contact_bank_official",
                    source=self.source,
                )
            )

        impersonation = _detect_brand_impersonation(host)
        if impersonation is not None:
            brand, reason = impersonation
            findings.append(
                Finding(
                    indicator=f"url_brand_impersonation_{brand}",
                    category="typosquatting",
                    evidence=masked,
                    severity=Severity.CRITICAL,
                    confidence=0.92,
                    explanation_key="exp.url_brand_impersonation",
                    recommended_action_key="act.contact_bank_official",
                    source=self.source,
                    metadata={"impersonated_brand": brand, "reason": reason},
                )
            )

        if host in _SHORTENER_DOMAINS:
            findings.append(
                Finding(
                    indicator="url_shortener",
                    category="url_obfuscation",
                    evidence=masked,
                    severity=Severity.MEDIUM,
                    confidence=0.65,
                    explanation_key="exp.url_shortener",
                    recommended_action_key="act.pause_and_verify",
                    source=self.source,
                )
            )

        tld = host.rsplit(".", 1)[-1] if "." in host else ""
        if tld in _SUSPICIOUS_TLDS:
            findings.append(
                Finding(
                    indicator=f"url_suspicious_tld_{tld}",
                    category="suspicious_domain",
                    evidence=masked,
                    severity=Severity.MEDIUM,
                    confidence=0.65,
                    explanation_key="exp.url_suspicious_tld",
                    recommended_action_key="act.pause_and_verify",
                    source=self.source,
                )
            )

        if len(host.split(".")) >= 4 and not any(
            _is_official_domain(host, b) for b in _BRAND_KEYWORDS
        ):
            findings.append(
                Finding(
                    indicator="url_excessive_subdomains",
                    category="url_obfuscation",
                    evidence=masked,
                    severity=Severity.MEDIUM,
                    confidence=0.55,
                    explanation_key="exp.url_excessive_subdomains",
                    recommended_action_key="act.pause_and_verify",
                    source=self.source,
                )
            )

        if validated.scheme == "http":
            findings.append(
                Finding(
                    indicator="url_no_https",
                    category="transport_security",
                    evidence=masked,
                    severity=Severity.LOW,
                    confidence=0.70,
                    explanation_key="exp.url_no_https",
                    recommended_action_key="act.pause_and_verify",
                    source=self.source,
                )
            )

        return findings, validated.normalized_url

    async def analyze_single_url(self, raw_url: str) -> tuple[list[Finding], bool]:
        """Analyze one URL. Returns (findings, reputation_checked)."""
        try:
            findings, normalized_url = self._lexical_findings(raw_url)
        except SSRFBlockedError as exc:
            return [
                Finding(
                    indicator="url_ssrf_blocked_target",
                    category="unsafe_target",
                    evidence=mask_url(raw_url),
                    severity=Severity.HIGH,
                    confidence=0.90,
                    explanation_key="exp.url_internal_target",
                    recommended_action_key="act.pause_and_verify",
                    source=self.source,
                    metadata={"reason": str(exc)},
                )
            ], False
        except UnsafeURLError:
            return [], False

        trace = await self._probe_with_cache(normalized_url)
        if trace is not None:
            if trace.blocked_reason:
                findings.append(
                    Finding(
                        indicator="url_redirect_to_internal",
                        category="unsafe_target",
                        evidence=mask_url(trace.final_url),
                        severity=Severity.CRITICAL,
                        confidence=0.95,
                        explanation_key="exp.url_internal_target",
                        recommended_action_key="act.pause_and_verify",
                        source=self.source,
                        metadata={"reason": trace.blocked_reason},
                    )
                )
            if trace.tls_ok is False:
                findings.append(
                    Finding(
                        indicator="url_tls_error",
                        category="transport_security",
                        evidence=mask_url(trace.final_url),
                        severity=Severity.HIGH,
                        confidence=0.80,
                        explanation_key="exp.url_tls_error",
                        recommended_action_key="act.pause_and_verify",
                        source=self.source,
                    )
                )
            if len(trace.hops) > 1:
                final_host = urlparse(trace.final_url).hostname or ""
                if final_host:
                    imp = _detect_brand_impersonation(final_host)
                    if imp is not None:
                        brand, reason = imp
                        findings.append(
                            Finding(
                                indicator=f"url_redirect_brand_impersonation_{brand}",
                                category="typosquatting",
                                evidence=mask_url(trace.final_url),
                                severity=Severity.CRITICAL,
                                confidence=0.92,
                                explanation_key="exp.url_brand_impersonation",
                                recommended_action_key="act.contact_bank_official",
                                source=self.source,
                                metadata={"reason": reason, "hops": len(trace.hops)},
                            )
                        )

        rep = await self._reputation.check_url(normalized_url)
        reputation_checked = rep.status != "not_checked"
        if rep.status == "flagged":
            findings.append(
                Finding(
                    indicator="url_reputation_flagged",
                    category="known_phishing",
                    evidence=mask_url(normalized_url),
                    severity=Severity.CRITICAL,
                    confidence=0.95,
                    explanation_key="exp.url_reputation_flagged",
                    recommended_action_key="act.contact_bank_official",
                    source=self.source,
                )
            )
        return findings, reputation_checked

    async def analyze(self, normalized: NormalizedInput) -> list[Finding]:
        if not normalized.urls:
            return []
        all_findings: list[Finding] = []
        seen_indicators: set[tuple[str, str]] = set()
        for url in normalized.urls[:5]:
            candidate = url if "://" in url else f"https://{url}"
            url_findings, _ = await self.analyze_single_url(candidate)
            for f in url_findings:
                key = (f.indicator, f.evidence)
                if key not in seen_indicators:
                    seen_indicators.add(key)
                    all_findings.append(f)
        return all_findings
