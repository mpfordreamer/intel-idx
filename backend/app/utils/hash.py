"""
Centralized Hashing & String Sanitization Utilities.
Provides deterministic, drift-resilient event hashing and URL canonicalization for deduplication.
"""

from datetime import datetime
import hashlib
import re


def normalize_title(title: str) -> str:
    """Strips punctuation, news prefixes, and excessive whitespace for deterministic matching."""
    t = re.sub(
        r"^(?:breaking|update|laporan|keterbukaan informasi|dow jones futures)[:\s\-]+",
        "",
        title or "",
        flags=re.IGNORECASE,
    )
    t = re.sub(r"[^a-zA-Z0-9]+", "", t).lower().strip()
    return t


def clean_canonical_url(url: str | None) -> str:
    """Strips query parameters (e.g. ?utm_source) and fragments to obtain canonical article URL."""
    if not url:
        return ""
    clean = url.split("?")[0].split("#")[0].strip().rstrip("/")
    return clean


def generate_event_hash(
    ticker: str,
    event_type: str = "PENDING_CLASSIFICATION",
    publication_date: datetime | None = None,
    title: str = "",
    source_url: str | None = None,
) -> str:
    """
    Generates a deterministic SHA-256 hash for corporate event deduplication.
    Uses normalized canonical title, ticker, and canonical URL.
    Resilient against timestamp drift in RSS/Yahoo feeds.
    """
    clean_t = normalize_title(title)
    canonical_url = clean_canonical_url(source_url)
    if canonical_url and len(canonical_url) > 12:
        raw_payload = f"{(ticker or '').upper()}|{canonical_url}|{clean_t}"
    else:
        raw_payload = f"{(ticker or '').upper()}|{clean_t}"
    return hashlib.sha256(raw_payload.encode("utf-8")).hexdigest()
