import asyncio
import ipaddress
import socket
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse, urlunparse

import httpx

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address

_CGNAT_NET = ipaddress.IPv4Network("100.64.0.0/10")
_CLOUD_METADATA_V4 = ipaddress.IPv4Address("169.254.169.254")
_ALLOWED_PORTS = frozenset({80, 443})


class UnsafeURLError(ValueError):
    """Raised when a URL fails scheme, port, or syntax validation."""


class SSRFBlockedError(UnsafeURLError):
    """Raised when a URL resolves to or targets a private/internal/metadata IP."""


@dataclass(frozen=True, slots=True)
class ValidatedURL:
    normalized_url: str
    scheme: str
    ascii_host: str
    raw_host: str
    port: int
    has_userinfo: bool
    is_ip_literal: bool


@dataclass(frozen=True, slots=True)
class RedirectTrace:
    initial_url: str
    final_url: str
    hops: tuple[str, ...]
    status_code: int | None
    tls_ok: bool | None
    blocked_reason: str | None = None
    probe_error: str | None = None


def is_ip_blocked(ip: IPAddress) -> bool:
    """Return True if an IPv4/IPv6 address is non-public or cloud-metadata."""
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return is_ip_blocked(ip.ipv4_mapped)

    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        return True

    return isinstance(ip, ipaddress.IPv4Address) and (ip == _CLOUD_METADATA_V4 or ip in _CGNAT_NET)


def parse_ip_literal(host: str) -> IPAddress | None:
    """Parse standard, bracketed IPv6, decimal, octal, or hex IP literals."""
    candidate = host.strip("[]")
    try:
        return ipaddress.ip_address(candidate)
    except ValueError:
        pass

    # socket.inet_aton handles decimal (2130706433), hex (0x7f000001), octal (0177.0.0.1)
    try:
        packed = socket.inet_aton(candidate)
        return ipaddress.IPv4Address(packed)
    except OSError:
        return None


def validate_and_normalize_url(raw_url: str) -> ValidatedURL:
    """Validate scheme/port/host and normalize to IDNA punycode."""
    trimmed = raw_url.strip()
    if not trimmed or len(trimmed) > 2048:
        raise UnsafeURLError("URL must be between 1 and 2048 characters")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in trimmed):
        raise UnsafeURLError("URL contains invalid control characters")

    parsed = urlparse(trimmed)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise UnsafeURLError("Only http and https URLs are supported")

    if not parsed.netloc:
        raise UnsafeURLError("URL must include a hostname")

    has_userinfo = parsed.username is not None or parsed.password is not None
    raw_host = (parsed.hostname or "").strip().rstrip(".")
    if not raw_host:
        raise UnsafeURLError("URL must include a valid hostname")

    try:
        port = parsed.port if parsed.port is not None else (443 if scheme == "https" else 80)
    except ValueError as exc:
        raise UnsafeURLError("Invalid port in URL") from exc

    if port not in _ALLOWED_PORTS:
        raise UnsafeURLError("Only ports 80 and 443 are allowed")

    ip_literal = parse_ip_literal(raw_host)
    if ip_literal is not None:
        if is_ip_blocked(ip_literal):
            raise SSRFBlockedError("Direct private or internal IP addresses are blocked")
        ascii_host = str(ip_literal)
    else:
        try:
            ascii_host = raw_host.encode("idna").decode("ascii").lower()
        except UnicodeError as exc:
            raise UnsafeURLError("Invalid internationalized domain name") from exc

    if ascii_host in ("localhost", "localhost.localdomain") or ascii_host.endswith(".internal"):
        raise SSRFBlockedError("Internal hostnames are blocked")

    netloc = f"[{ascii_host}]" if ":" in ascii_host else ascii_host
    if (scheme == "http" and port != 80) or (scheme == "https" and port != 443):
        netloc = f"{netloc}:{port}"

    normalized = urlunparse((scheme, netloc, parsed.path or "/", "", parsed.query, ""))
    return ValidatedURL(
        normalized_url=normalized,
        scheme=scheme,
        ascii_host=ascii_host,
        raw_host=raw_host.lower(),
        port=port,
        has_userinfo=has_userinfo,
        is_ip_literal=ip_literal is not None,
    )


async def default_dns_resolver(host: str, port: int) -> list[IPAddress]:
    """Resolve DNS asynchronously and return parsed IP addresses."""
    ip_lit = parse_ip_literal(host)
    if ip_lit is not None:
        return [ip_lit]

    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    ips: list[IPAddress] = []
    for _family, _type, _proto, _canon, sockaddr in infos:
        ip_str = str(sockaddr[0]).split("%", 1)[0]
        ips.append(ipaddress.ip_address(ip_str))
    return ips


DNSResolver = Callable[[str, int], Awaitable[list[IPAddress]]]


async def resolve_and_validate_host(
    host: str,
    port: int,
    resolver: DNSResolver = default_dns_resolver,
) -> list[IPAddress]:
    """Ensure every resolved IP for host is public and non-metadata."""
    ips = await resolver(host, port)
    if not ips:
        raise SSRFBlockedError("Host did not resolve to any IP address")
    for ip in ips:
        if is_ip_blocked(ip):
            raise SSRFBlockedError(f"Blocked non-public IP resolution ({ip.version})")
    return ips


async def safe_unroll_redirects(
    raw_url: str,
    *,
    max_hops: int = 5,
    hop_timeout: float = 3.0,
    total_timeout: float = 8.0,
    resolver: DNSResolver = default_dns_resolver,
    http_client: httpx.AsyncClient | None = None,
) -> RedirectTrace:
    """Safely unroll redirects while re-validating DNS/IPs at every hop."""
    validated = validate_and_normalize_url(raw_url)
    current_url = validated.normalized_url
    hops: list[str] = [current_url]
    started = time.monotonic()
    last_status: int | None = None
    tls_ok: bool | None = validated.scheme == "https"

    owns_client = http_client is None
    client = http_client or httpx.AsyncClient(
        follow_redirects=False,
        trust_env=False,
        headers={"User-Agent": "TrustCheck-URLInspector/1.0"},
        max_redirects=0,
    )

    try:
        for _ in range(max_hops + 1):
            remaining = total_timeout - (time.monotonic() - started)
            if remaining <= 0:
                return RedirectTrace(
                    initial_url=validated.normalized_url,
                    final_url=current_url,
                    hops=tuple(hops),
                    status_code=last_status,
                    tls_ok=tls_ok,
                    probe_error="total_timeout",
                )

            target = validate_and_normalize_url(current_url)
            try:
                await asyncio.wait_for(
                    resolve_and_validate_host(target.ascii_host, target.port, resolver=resolver),
                    timeout=min(hop_timeout, remaining),
                )
            except SSRFBlockedError as exc:
                return RedirectTrace(
                    initial_url=validated.normalized_url,
                    final_url=current_url,
                    hops=tuple(hops),
                    status_code=last_status,
                    tls_ok=tls_ok,
                    blocked_reason=str(exc),
                )
            except (OSError, TimeoutError) as exc:
                return RedirectTrace(
                    initial_url=validated.normalized_url,
                    final_url=current_url,
                    hops=tuple(hops),
                    status_code=last_status,
                    tls_ok=tls_ok,
                    probe_error=type(exc).__name__,
                )

            req_timeout = min(hop_timeout, max(0.2, total_timeout - (time.monotonic() - started)))
            try:
                resp = await client.head(current_url, timeout=req_timeout)
                if resp.status_code == 405:
                    resp = await client.get(
                        current_url,
                        timeout=req_timeout,
                        headers={"Range": "bytes=0-1023"},
                    )
            except httpx.ConnectError as exc:
                msg = str(exc).lower()
                if "ssl" in msg or "certificate" in msg or "tls" in msg:
                    tls_ok = False
                return RedirectTrace(
                    initial_url=validated.normalized_url,
                    final_url=current_url,
                    hops=tuple(hops),
                    status_code=last_status,
                    tls_ok=tls_ok,
                    probe_error="connect_error",
                )
            except httpx.HTTPError as exc:
                return RedirectTrace(
                    initial_url=validated.normalized_url,
                    final_url=current_url,
                    hops=tuple(hops),
                    status_code=last_status,
                    tls_ok=tls_ok,
                    probe_error=type(exc).__name__,
                )

            last_status = resp.status_code
            if target.scheme == "https":
                tls_ok = True

            location = resp.headers.get("location")
            if resp.is_redirect and location:
                next_url = urljoin(current_url, location)
                hops.append(next_url)
                current_url = next_url
                continue

            return RedirectTrace(
                initial_url=validated.normalized_url,
                final_url=current_url,
                hops=tuple(hops),
                status_code=last_status,
                tls_ok=tls_ok,
            )

        return RedirectTrace(
            initial_url=validated.normalized_url,
            final_url=current_url,
            hops=tuple(hops),
            status_code=last_status,
            tls_ok=tls_ok,
            probe_error="too_many_redirects",
        )
    except SSRFBlockedError as exc:
        return RedirectTrace(
            initial_url=validated.normalized_url,
            final_url=current_url,
            hops=tuple(hops),
            status_code=last_status,
            tls_ok=tls_ok,
            blocked_reason=str(exc),
        )
    except UnsafeURLError as exc:
        return RedirectTrace(
            initial_url=validated.normalized_url,
            final_url=current_url,
            hops=tuple(hops),
            status_code=last_status,
            tls_ok=tls_ok,
            blocked_reason=str(exc),
        )
    finally:
        if owns_client:
            await client.aclose()
