from typing import Any


TOKEN_ERROR_PATTERNS = [
    # Google AI Studio (Gemini) Patterns
    "resource has been exhausted",
    "resource_exhausted",
    "resourceexhausted",
    "check quota",
    "exhausted",
    # Rate Limit & Quota Variations
    "rate limit reached",
    "rate limit exceeded",
    "rate_limit_exceeded",
    "rate limit",
    "quota exceeded",
    "insufficient_quota",
    "exceeded your current quota",
    "token limit",
    "token habis",
    # Billing, Budget & Account Status
    "billing is not enabled",
    "billing not enabled",
    "billing or credits exhausted",
    "credits exhausted",
    "budget_exceeded",
    "budget exceeded",
    "payment required",
    "billing",
    # HTTP & System Overload
    "too many requests",
    "sistem sibuk",
    "402",
    "429",
]


class TokenExhaustedError(Exception):
    """Raised when LLM quota or token limit is reached."""
    pass


def is_token_or_quota_error(target: Any) -> bool:
    """
    Checks if a given string, Exception, or response object contains
    indications of token or quota exhaustion.
    """
    if target is None:
        return False
    msg = str(target).lower()
    return any(pattern in msg for pattern in TOKEN_ERROR_PATTERNS)
