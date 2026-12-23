import asyncio
import ipaddress
import re
import socket
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from ddgs import DDGS

RESEARCH_CONFIG = {
    "max_rounds": 4,
    "max_search_calls": 8,
    "max_page_fetches": 15,
    "max_competitors": 5,
    "max_sources_per_competitor": 3,
    "max_html_bytes": 1_000_000,
    "max_extracted_chars": 8_000,
    "max_total_extracted_chars": 60_000,
    "max_execution_seconds": 120,
}

STRIP_TAGS = ("script", "style", "nav", "footer", "header", "noscript", "svg")


class SSRFError(ValueError):
    """Raised when a URL fails SSRF or DNS validation."""


@dataclass
class ResearchBudget:
    config: Dict = field(default_factory=lambda: dict(RESEARCH_CONFIG))
    rounds: int = 0
    search_calls: int = 0
    page_fetches: int = 0
    total_extracted_chars: int = 0
    start_time: float = field(default_factory=time.monotonic)
    seen_urls: Set[str] = field(default_factory=set)
    seen_queries: Set[str] = field(default_factory=set)
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)

    def remaining_seconds(self) -> float:
        return self.config["max_execution_seconds"] - (time.monotonic() - self.start_time)

    def is_expired(self) -> bool:
        return self.remaining_seconds() <= 0

    async def reserve_search(self, query: str) -> bool:
        norm = " ".join(query.lower().strip().split())
        async with self._lock:
            if self.is_expired() or not norm or norm in self.seen_queries:
                return False
            if self.search_calls >= self.config["max_search_calls"]:
                return False
            self.seen_queries.add(norm)
            self.search_calls += 1
            return True

    async def reserve_fetch(self, url: str) -> bool:
        async with self._lock:
            if self.is_expired() or url in self.seen_urls:
                return False
            if self.page_fetches >= self.config["max_page_fetches"]:
                return False
            self.seen_urls.add(url)
            self.page_fetches += 1
            return True

    async def reserve_chars(self, requested: int) -> int:
        if requested <= 0:
            return 0
        async with self._lock:
            remaining = self.config["max_total_extracted_chars"] - self.total_extracted_chars
            if remaining <= 0 or self.is_expired():
                return 0
            granted = min(requested, remaining)
            self.total_extracted_chars += granted
            return granted

    def to_dict(self) -> Dict:
        return {
            "rounds": self.rounds,
            "search_calls": self.search_calls,
            "page_fetches": self.page_fetches,
            "total_extracted_chars": self.total_extracted_chars,
            "elapsed_seconds": round(time.monotonic() - self.start_time, 2),
        }


def _is_public_ip(raw_ip: str) -> bool:
    ip = ipaddress.ip_address(raw_ip)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_and_resolve_url(url: str) -> Tuple[str, str]:
    """Validate scheme/hostname and resolve to a public IPv4/IPv6 address."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise SSRFError(f"Invalid or unsupported URL: {url}")

    hostname = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise SSRFError(f"DNS resolution failed for {hostname}") from exc

    if not infos:
        raise SSRFError(f"No IP addresses resolved for {hostname}")

    public_ips: List[str] = []
    for info in infos:
        ip_str = info[4][0].split("%")[0]
        if not _is_public_ip(ip_str):
            raise SSRFError(f"Blocked non-public IP {ip_str} for {hostname}")
        public_ips.append(ip_str)

    return hostname, public_ips[0]

# Web Searching IDEA Tool
def search_web_for_idea(query: str) -> List[Dict]:
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=10))
    except Exception as e:
        print(f"[warning] DuckDuckGo search failed: {e}")
        return []

    return [
        {
            "title": r.get("title", ""),
            "url": r.get("href", ""),
            "content": r.get("body", ""),
        }
        for r in results
    ]

# Webpage Fetching Tool 
async def fetch_webpage(
    client: httpx.AsyncClient,
    url: str,
    budget: ResearchBudget,
    max_redirects: int = 3,
) -> Optional[str]:
    """Fetch HTML from a public URL with SSRF/DNS pinning, redirect validation, and byte/time limits."""
    current_url = url
    for _ in range(max_redirects + 1):
        remaining = budget.remaining_seconds()
        if remaining <= 0:
            return None

        try:
            hostname, pinned_ip = validate_and_resolve_url(current_url)
        except SSRFError as exc:
            print(f"[warning] SSRF/DNS blocked {current_url}: {exc}")
            return None

        parsed = urlparse(current_url)
        ip_host = f"[{pinned_ip}]" if ":" in pinned_ip else pinned_ip
        netloc = f"{ip_host}:{parsed.port}" if parsed.port else ip_host
        pinned_url = parsed._replace(netloc=netloc).geturl()
        headers = {
            "Host": parsed.netloc,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }
        extensions = {"sni_hostname": hostname} if parsed.scheme == "https" else {}

        try:
            timeout = min(10.0, remaining)
            async with client.stream(
                "GET",
                pinned_url,
                headers=headers,
                extensions=extensions,
                timeout=timeout,
                follow_redirects=False,
            ) as resp:
                if resp.status_code in (301, 302, 303, 307, 308):
                    location = resp.headers.get("location")
                    if not location:
                        return None
                    current_url = urljoin(current_url, location)
                    continue

                if resp.status_code >= 400:
                    print(f"[warning] Fetch failed ({resp.status_code}) for {current_url}")
                    return None

                ctype = resp.headers.get("content-type", "").lower()
                if ctype and "text/html" not in ctype and "application/xhtml+xml" not in ctype:
                    return None

                chunks: List[bytes] = []
                total = 0
                max_bytes = budget.config["max_html_bytes"]
                async for chunk in resp.aiter_bytes():
                    total += len(chunk)
                    if total > max_bytes:
                        chunks.append(chunk[: max_bytes - (total - len(chunk))])
                        break
                    chunks.append(chunk)

                return b"".join(chunks).decode(resp.encoding or "utf-8", errors="replace")
        except (httpx.HTTPError, asyncio.TimeoutError, OSError) as exc:
            print(f"[warning] Fetch error for {current_url}: {exc}")
            return None

    return None


def extract_page_content(html: str, max_chars: int) -> str:
    """Extract clean text from HTML using BeautifulSoup + lxml, bounded by max_chars."""
    if not html or max_chars <= 0:
        return ""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup.find_all(STRIP_TAGS):
        tag.decompose()
    text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
    return text[:max_chars]


async def collect_competitor_evidence(
    competitor_name: str,
    urls: List[str],
    client: httpx.AsyncClient,
    budget: ResearchBudget,
    official_domain: str = "",
) -> Dict:
    """Fetch up to max_sources_per_competitor pages and return structured, attributed evidence."""
    max_sources = budget.config["max_sources_per_competitor"]
    max_per_page = budget.config["max_extracted_chars"]
    sem = asyncio.Semaphore(3)
    snippets: List[Dict] = []
    source_urls: List[str] = []

    async def _fetch_one(u: str):
        async with sem:
            if not await budget.reserve_fetch(u):
                return
            html = await fetch_webpage(client, u, budget)
            if not html:
                return
            extracted = extract_page_content(html, max_per_page)
            granted = await budget.reserve_chars(len(extracted))
            if granted <= 0:
                return
            text = extracted[:granted]
            host = (urlparse(u).hostname or "").lower()
            is_first_party = bool(official_domain and official_domain.lower() in host)
            snippets.append({
                "url": u,
                "source_type": "first_party_claim" if is_first_party else "independent_evidence",
                "snippet": text,
            })
            source_urls.append(u)

    await asyncio.gather(*[_fetch_one(u) for u in urls[:max_sources]])

    has_independent = any(s["source_type"] == "independent_evidence" for s in snippets)
    has_first_party = any(s["source_type"] == "first_party_claim" for s in snippets)
    if has_independent:
        status = "independent_evidence"
    elif has_first_party:
        status = "first_party_claim"
    else:
        status = "unknown"

    return {
        "name": competitor_name,
        "website": official_domain or (source_urls[0] if source_urls else "unknown"),
        "description": snippets[0]["snippet"][:400] if snippets else "unknown",
        "features": [],
        "pricing": "unknown",
        "target_audience": "unknown",
        "limitations": "unverified",
        "evidence_snippets": snippets,
        "source_urls": source_urls,
        "verification_status": status,
    }
