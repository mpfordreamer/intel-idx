"""
scraper_guard.py — Universal Anti-Limit & Anti-Bot Detection Guard for All Project Scrapers.

Provides:
1. Per-Domain Rate Limiting & Human-Like Random Jitter Pacing
2. Concurrency Semaphore Caps per Host
3. Stealth Browser Fingerprint Rotation (Cohesive User-Agent + Sec-Ch-Ua + Referer)
4. Adaptive Domain Circuit Breaker on HTTP 429 / 403 / 503 / WAF Challenges
5. Unified `guarded_get` and `guarded_post` async HTTP helpers
"""

import asyncio
import random
import time
from typing import Any, Dict, Optional
from urllib.parse import urlparse
import httpx

from app.utils.logger import get_logger

logger = get_logger("utils.scraper_guard")

_BROWSER_PROFILES = [
    {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
        "Sec-Ch-Ua": '"Chromium";v="130", "Google Chrome";v="130", "Not?A_Brand";v="99"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"Windows"',
        "Accept-Language": "en-US,en;q=0.9,id;q=0.8",
    },
    {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
        "Sec-Ch-Ua": '"Google Chrome";v="129", "Not=A?Brand";v="8", "Chromium";v="129"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"macOS"',
        "Accept-Language": "en-US,en;q=0.9",
    },
    {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36 Edg/129.0.0.0",
        "Sec-Ch-Ua": '"Microsoft Edge";v="129", "Not=A?Brand";v="8", "Chromium";v="129"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"Windows"',
        "Accept-Language": "en-US,en;q=0.9,id;q=0.7",
    },
    {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:131.0) Gecko/20100101 Firefox/131.0",
        "Accept-Language": "en-US,en;q=0.8,id;q=0.5",
    },
]

_DOMAIN_POLICIES: Dict[str, Dict[str, Any]] = {
    "query1.finance.yahoo.com": {"min_interval": 1.2, "jitter": (0.25, 0.7), "max_concurrent": 2, "referer": "https://finance.yahoo.com/"},
    "query2.finance.yahoo.com": {"min_interval": 1.2, "jitter": (0.25, 0.7), "max_concurrent": 2, "referer": "https://finance.yahoo.com/"},
    "finance.yahoo.com": {"min_interval": 1.5, "jitter": (0.3, 0.8), "max_concurrent": 2, "referer": "https://finance.yahoo.com/"},
    "tradingeconomics.com": {"min_interval": 2.2, "jitter": (0.5, 1.1), "max_concurrent": 1, "referer": "https://tradingeconomics.com/"},
    "scanner.tradingview.com": {"min_interval": 0.9, "jitter": (0.2, 0.5), "max_concurrent": 2, "referer": "https://www.tradingview.com/"},
    "stooq.com": {"min_interval": 1.5, "jitter": (0.3, 0.8), "max_concurrent": 1, "referer": "https://stooq.com/"},
    "markets.insider.com": {"min_interval": 1.8, "jitter": (0.4, 0.9), "max_concurrent": 1, "referer": "https://markets.insider.com/"},
    "news.google.com": {"min_interval": 1.4, "jitter": (0.3, 0.7), "max_concurrent": 2, "referer": "https://news.google.com/"},
    "www.google.com": {"min_interval": 1.5, "jitter": (0.4, 0.9), "max_concurrent": 2, "referer": "https://www.google.com/"},
    "idx.co.id": {"min_interval": 2.0, "jitter": (0.5, 1.0), "max_concurrent": 1, "referer": "https://www.idx.co.id/"},
    "www.idx.co.id": {"min_interval": 2.0, "jitter": (0.5, 1.0), "max_concurrent": 1, "referer": "https://www.idx.co.id/"},
    "cnbcindonesia.com": {"min_interval": 1.2, "jitter": (0.25, 0.6), "max_concurrent": 2, "referer": "https://www.cnbcindonesia.com/"},
    "kontan.co.id": {"min_interval": 1.2, "jitter": (0.25, 0.6), "max_concurrent": 2, "referer": "https://www.kontan.co.id/"},
    "default": {"min_interval": 1.0, "jitter": (0.2, 0.6), "max_concurrent": 2, "referer": None},
}

_BOT_CHALLENGE_MARKERS = (
    "cf-browser-verification",
    "just a moment...",
    "attention required! | cloudflare",
    "access denied",
    "unusual traffic",
    "captcha",
)


class _DomainState:
    def __init__(self, max_concurrent: int = 2):
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.pace_lock = asyncio.Lock()
        self.last_request_ts: float = 0.0
        self.consecutive_blocks: int = 0
        self.cooldown_until: float = 0.0
        self.state: str = "CLOSED"


class UniversalScraperGuard:
    """
    Centralized guard preventing rate limits (HTTP 429) and AI/bot detection (HTTP 403/WAF)
    across all external scrapers and market data fetchers.
    """

    _domains: Dict[str, _DomainState] = {}

    @classmethod
    def _extract_domain(cls, url_or_domain: str) -> str:
        if "://" in url_or_domain:
            host = (urlparse(url_or_domain).hostname or "").lower()
        else:
            host = url_or_domain.strip().lower()
        return host or "default"

    @classmethod
    def _policy_for(cls, domain: str) -> Dict[str, Any]:
        if domain in _DOMAIN_POLICIES:
            return _DOMAIN_POLICIES[domain]
        for key, pol in _DOMAIN_POLICIES.items():
            if key != "default" and domain.endswith(key):
                return pol
        return _DOMAIN_POLICIES["default"]

    @classmethod
    def _state_for(cls, domain: str) -> _DomainState:
        if domain not in cls._domains:
            pol = cls._policy_for(domain)
            cls._domains[domain] = _DomainState(max_concurrent=pol["max_concurrent"])
        return cls._domains[domain]

    @classmethod
    def get_stealth_headers(
        cls,
        url_or_domain: str,
        accept_json: bool = False,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, str]:
        """Returns cohesive, rotated browser headers tailored to the target domain."""
        domain = cls._extract_domain(url_or_domain)
        pol = cls._policy_for(domain)
        profile = dict(random.choice(_BROWSER_PROFILES))

        headers: Dict[str, str] = {
            **profile,
            "Accept": (
                "application/json, text/plain, */*"
                if accept_json
                else "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"
            ),
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
            "DNT": "1",
        }
        if not accept_json:
            headers["Upgrade-Insecure-Requests"] = "1"
        if pol.get("referer"):
            headers["Referer"] = pol["referer"]
        if extra_headers:
            headers.update(extra_headers)
        return headers

    @classmethod
    def is_domain_available(cls, url_or_domain: str) -> bool:
        """Checks whether domain circuit breaker allows outbound requests."""
        domain = cls._extract_domain(url_or_domain)
        st = cls._state_for(domain)
        now = time.time()
        if st.state == "OPEN":
            if now < st.cooldown_until:
                return False
            st.state = "HALF_OPEN"
            logger.info(f"[ScraperGuard] Domain '{domain}' cooldown expired; transitioning to HALF_OPEN.")
        return True

    @classmethod
    def record_response(cls, url_or_domain: str, status_code: int, text_sample: str = "") -> bool:
        """
        Records HTTP outcome. Returns True if response looks healthy; False if rate-limited or bot-challenged.
        """
        domain = cls._extract_domain(url_or_domain)
        st = cls._state_for(domain)

        sample_low = (text_sample[:1200] if text_sample else "").lower()
        is_challenge = status_code in (403, 429, 503) or any(m in sample_low for m in _BOT_CHALLENGE_MARKERS)

        if is_challenge and status_code != 200:
            st.consecutive_blocks += 1
            base = 60 if status_code == 429 else 90
            cooldown = min(600, base * (2 ** min(4, st.consecutive_blocks - 1)))
            st.cooldown_until = time.time() + cooldown
            st.state = "OPEN"
            logger.warning(
                f"[ScraperGuard] Domain '{domain}' returned HTTP {status_code} "
                f"(streak={st.consecutive_blocks}). Circuit OPEN for {cooldown}s."
            )
            return False

        if status_code == 200 and not any(m in sample_low for m in _BOT_CHALLENGE_MARKERS):
            if st.state != "CLOSED" or st.consecutive_blocks > 0:
                logger.info(f"[ScraperGuard] Domain '{domain}' recovered cleanly; resetting circuit to CLOSED.")
            st.consecutive_blocks = 0
            st.cooldown_until = 0.0
            st.state = "CLOSED"
            return True

        return True

    @classmethod
    async def pace(cls, url_or_domain: str) -> None:
        """Enforces per-domain minimum interval plus randomized human jitter."""
        domain = cls._extract_domain(url_or_domain)
        pol = cls._policy_for(domain)
        st = cls._state_for(domain)

        async with st.pace_lock:
            now = time.time()
            j_lo, j_hi = pol["jitter"]
            target_wait = pol["min_interval"] + random.uniform(j_lo, j_hi)
            elapsed = now - st.last_request_ts
            if elapsed < target_wait:
                await asyncio.sleep(target_wait - elapsed)
            st.last_request_ts = time.time()

    @classmethod
    async def guarded_get(
        cls,
        url: str,
        *,
        client: Optional[httpx.AsyncClient] = None,
        params: Any = None,
        cookies: Any = None,
        timeout: float = 10.0,
        accept_json: bool = False,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> Optional[httpx.Response]:
        """Executes a rate-limited, stealth-header GET request protected by domain circuit breaker."""
        domain = cls._extract_domain(url)
        if not cls.is_domain_available(domain):
            logger.debug(f"[ScraperGuard] Blocked GET to '{domain}' (circuit OPEN).")
            return None

        st = cls._state_for(domain)
        headers = cls.get_stealth_headers(url, accept_json=accept_json, extra_headers=extra_headers)

        async with st.semaphore:
            await cls.pace(domain)
            try:
                from app.utils.http_client import get_http_client
                active_client = client or get_http_client()
                resp = await active_client.get(
                    url,
                    params=params,
                    cookies=cookies,
                    headers=headers,
                    timeout=timeout,
                )
                cls.record_response(domain, resp.status_code, resp.text if resp.status_code != 200 else "")
                return resp
            except Exception as exc:
                logger.debug(f"[ScraperGuard] GET error on '{domain}': {exc}")
                return None

    @classmethod
    async def guarded_post(
        cls,
        url: str,
        *,
        client: Optional[httpx.AsyncClient] = None,
        json_body: Any = None,
        timeout: float = 10.0,
        accept_json: bool = True,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> Optional[httpx.Response]:
        """Executes a rate-limited, stealth-header POST request protected by domain circuit breaker."""
        domain = cls._extract_domain(url)
        if not cls.is_domain_available(domain):
            logger.debug(f"[ScraperGuard] Blocked POST to '{domain}' (circuit OPEN).")
            return None

        st = cls._state_for(domain)
        headers = cls.get_stealth_headers(url, accept_json=accept_json, extra_headers=extra_headers)

        async with st.semaphore:
            await cls.pace(domain)
            try:
                from app.utils.http_client import get_http_client
                active_client = client or get_http_client()
                resp = await active_client.post(url, json=json_body, headers=headers, timeout=timeout)
                cls.record_response(domain, resp.status_code, resp.text if resp.status_code != 200 else "")
                return resp
            except Exception as exc:
                logger.debug(f"[ScraperGuard] POST error on '{domain}': {exc}")
                return None

    @classmethod
    def get_status_report(cls) -> Dict[str, Any]:
        """Returns diagnostic state for all guarded domains."""
        now = time.time()
        return {
            dom: {
                "state": st.state,
                "consecutive_blocks": st.consecutive_blocks,
                "cooldown_remaining_s": max(0.0, round(st.cooldown_until - now, 1)),
            }
            for dom, st in cls._domains.items()
        }
