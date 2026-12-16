"""Authentication, RBAC, Scrypt Hashing, HS256 JWT Tokens, Turnstile Verification & Idempotent Seeder."""

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import ipaddress
import json
import secrets
import time
from typing import Any, Callable, Dict, NoReturn, Optional
from urllib.parse import quote, urlsplit
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.models.auth_model import AuthAccount
from app.repositories.auth_repository import AuthRepository
from app.schemas.auth_schema import (
    ActionMessageResponse,
    AuthAccountOut,
    AuthConfigResponse,
    AuthSessionResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    RegisterResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    UpdateProfileRequest,
    VerifyEmailRequest,
    normalize_phone_number,
)
from app.services.email_service import (
    EmailBlockedError,
    is_smtp_configured,
    send_activation_email,
    send_password_reset_email,
)
from app.utils.db_session import async_session_factory
from app.utils.http_client import get_http_client
from app.utils.logger import get_logger
from app.utils.redis import get_redis_client

logger = get_logger("services.auth")
_IN_MEM_AUTH_RL_BUCKETS: Dict[str, tuple[int, float]] = {}
_REVOKED_JTIS: Dict[str, int] = {}
_USER_MIN_IAT_FLOOR: Dict[int, tuple[int, Optional[str]]] = {}
_REVOKED_JTI_REDIS_PREFIX = "auth:revoked_jti:"
_USER_MIN_IAT_REDIS_PREFIX = "auth:min_iat:"

ROLE_BADGE_MAP: Dict[str, str] = {
    "member": "MEMBER",
    "pro": "PRO",
    "admin": "ADMIN",
}

ROLE_PERMISSIONS: Dict[str, Dict[str, bool]] = {
    "member": {
        "dashboard_access": True,
        "edit_account": True,
        "trigger_force_refresh_and_rl": True,
        "admin_ops": False,
    },
    "pro": {
        "dashboard_access": True,
        "edit_account": True,
        "trigger_force_refresh_and_rl": True,
        "admin_ops": False,
    },
    "admin": {
        "dashboard_access": True,
        "edit_account": True,
        "trigger_force_refresh_and_rl": True,
        "admin_ops": True,
    },
}


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * ((4 - len(encoded) % 4) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def hash_password(plain_password: str) -> str:
    """Hash password with stdlib scrypt (N=16384, r=8, p=1) and random 16-byte salt."""
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        plain_password.encode("utf-8"),
        salt=salt,
        n=16384,
        r=8,
        p=1,
        dklen=32,
    )
    return f"scrypt${salt.hex()}${derived.hex()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Constant-time verification against `scrypt$<salt_hex>$<hash_hex>`."""
    try:
        parts = stored_hash.split("$")
        if len(parts) != 3 or parts[0] != "scrypt":
            return False
        salt = bytes.fromhex(parts[1])
        expected = bytes.fromhex(parts[2])
        actual = hashlib.scrypt(
            plain_password.encode("utf-8"),
            salt=salt,
            n=16384,
            r=8,
            p=1,
            dklen=len(expected),
        )
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


_WEAK_SECRET_MARKERS = (
    "replace_with",
    "ephemeral-dev-signing-key",
    "changeme",
    "secret",
)


def _get_signing_secret() -> bytes:
    settings = get_settings()
    raw_secret = (
        settings.AUTH_JWT_SECRET
        or settings.API_KEY_SECRET
        or settings.WAHA_WEBHOOK_SECRET
        or ""
    ).strip()
    is_prod = settings.ENVIRONMENT.lower() == "production" and not settings.DEBUG
    if not raw_secret:
        if is_prod:
            raise RuntimeError("AUTH_JWT_SECRET must be set to a strong secret (>= 32 chars) in production.")
        raw_secret = "idx-intel-ephemeral-dev-signing-key"
    elif is_prod and (
        len(raw_secret) < 32
        or any(marker == raw_secret or raw_secret.startswith("replace_with") for marker in _WEAK_SECRET_MARKERS)
    ):
        raise RuntimeError("AUTH_JWT_SECRET is too weak or uses a placeholder in production.")
    return hashlib.sha256(raw_secret.encode("utf-8")).digest()


def issue_access_token(account: AuthAccount, ttl_seconds: Optional[int] = None) -> tuple[str, int]:
    """Create compact HS256 JWT access token using stdlib hmac."""
    settings = get_settings()
    ttl = max(300, int(ttl_seconds or settings.AUTH_TOKEN_TTL_SECONDS or 604800))
    now_ts = int(datetime.now(timezone.utc).timestamp())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(account.id),
        "username": account.username,
        "role": account.role,
        "iat": now_ts,
        "exp": now_ts + ttl,
        "jti": secrets.token_hex(8),
    }
    h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(_get_signing_secret(), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64url_encode(sig)}", ttl


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify HS256 signature and expiration. Returns claims dict or None."""
    try:
        parts = token.strip().split(".")
        if len(parts) != 3:
            return None
        h_b64, p_b64, s_b64 = parts
        signing_input = f"{h_b64}.{p_b64}".encode("ascii")
        expected_sig = hmac.new(_get_signing_secret(), signing_input, hashlib.sha256).digest()
        provided_sig = _b64url_decode(s_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None
        claims = json.loads(_b64url_decode(p_b64).decode("utf-8"))
        now_ts = int(datetime.now(timezone.utc).timestamp())
        if int(claims.get("exp", 0)) < now_ts:
            return None
        return claims
    except Exception:
        return None


def _prune_revocation_cache(now_ts: int) -> None:
    if len(_REVOKED_JTIS) > 2000:
        expired = [k for k, exp in _REVOKED_JTIS.items() if exp < now_ts]
        for k in expired:
            _REVOKED_JTIS.pop(k, None)


async def revoke_access_token(token: Optional[str]) -> None:
    """Revoke a specific JWT by `jti` in Redis and local fallback until its expiration."""
    if not token or not token.strip():
        return
    claims = decode_access_token(token)
    if not claims:
        return
    jti = str(claims.get("jti") or "").strip()
    if not jti:
        return
    now_ts = int(datetime.now(timezone.utc).timestamp())
    exp_ts = int(claims.get("exp") or (now_ts + 3600))
    ttl = max(60, exp_ts - now_ts)
    _prune_revocation_cache(now_ts)
    _REVOKED_JTIS[jti] = exp_ts
    try:
        r = await get_redis_client()
        if r is not None:
            await r.set(f"{_REVOKED_JTI_REDIS_PREFIX}{jti}", "1", ex=ttl)
    except Exception as exc:
        logger.debug(f"Redis JWT revocation store fallback active: {exc}")


async def revoke_prior_user_tokens(account_id: int, keep_token: Optional[str] = None) -> None:
    """Invalidate all JWTs issued before/at password rotation except an optional fresh token."""
    now_ts = int(datetime.now(timezone.utc).timestamp())
    keep_jti: Optional[str] = None
    floor_iat = now_ts
    if keep_token:
        keep_claims = decode_access_token(keep_token)
        if keep_claims:
            keep_jti = str(keep_claims.get("jti") or "").strip() or None
            floor_iat = max(now_ts, int(keep_claims.get("iat") or now_ts))
    _USER_MIN_IAT_FLOOR[int(account_id)] = (floor_iat, keep_jti)
    ttl = max(3600, int(get_settings().AUTH_TOKEN_TTL_SECONDS or 604800))
    try:
        r = await get_redis_client()
        if r is not None:
            payload = json.dumps({"min_iat": floor_iat, "keep_jti": keep_jti})
            await r.set(f"{_USER_MIN_IAT_REDIS_PREFIX}{int(account_id)}", payload, ex=ttl)
    except Exception as exc:
        logger.debug(f"Redis user token floor store fallback active: {exc}")


async def is_token_revoked(claims: Optional[Dict[str, Any]]) -> bool:
    """Return True if JWT `jti` was explicitly logged out or superseded by a password change."""
    if not claims:
        return True
    jti = str(claims.get("jti") or "").strip()
    now_ts = int(datetime.now(timezone.utc).timestamp())
    _prune_revocation_cache(now_ts)

    if jti and _REVOKED_JTIS.get(jti, 0) >= now_ts:
        return True

    r = None
    try:
        r = await get_redis_client()
    except Exception:
        r = None

    if jti and r is not None:
        try:
            if await r.exists(f"{_REVOKED_JTI_REDIS_PREFIX}{jti}"):
                _REVOKED_JTIS[jti] = int(claims.get("exp") or (now_ts + 3600))
                return True
        except Exception:
            pass

    sub_raw = claims.get("sub")
    if sub_raw is None:
        return False
    try:
        account_id = int(sub_raw)
    except (TypeError, ValueError):
        return True
    tok_iat = int(claims.get("iat") or 0)

    floor_entry = _USER_MIN_IAT_FLOOR.get(account_id)
    if r is not None:
        try:
            raw_floor = await r.get(f"{_USER_MIN_IAT_REDIS_PREFIX}{account_id}")
            if raw_floor:
                parsed = json.loads(raw_floor)
                if isinstance(parsed, dict) and "min_iat" in parsed:
                    floor_entry = (int(parsed["min_iat"]), parsed.get("keep_jti"))
                    _USER_MIN_IAT_FLOOR[account_id] = floor_entry
        except Exception:
            pass

    if floor_entry is not None:
        min_iat, keep_jti = floor_entry
        if tok_iat < min_iat:
            return True
        if tok_iat == min_iat and (not keep_jti or jti != keep_jti):
            return True

    return False


def extract_bearer_or_cookie_token(request: Request) -> Optional[str]:
    """Read Bearer token from Authorization header first, falling back to HttpOnly cookie."""
    auth_header = request.headers.get("authorization")
    if auth_header:
        parts = auth_header.strip().split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
            return parts[1].strip()
    cookie_name = get_settings().AUTH_COOKIE_NAME
    cookie_token = request.cookies.get(cookie_name)
    if cookie_token and cookie_token.strip():
        return cookie_token.strip()
    return None


def to_account_out(row: AuthAccount) -> AuthAccountOut:
    role_clean = (row.role or "member").lower()
    return AuthAccountOut(
        id=row.id,
        username=row.username,
        email=row.email,
        phone_number=row.phone_number,
        full_name=row.full_name,
        role=role_clean,
        role_badge=ROLE_BADGE_MAP.get(role_clean, "MEMBER"),
        is_active=row.is_active,
        email_verified=bool(getattr(row, "email_verified", True)),
        last_login_at=row.last_login_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _hash_action_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _normalize_origin(raw: Optional[str]) -> Optional[str]:
    if not raw or not raw.strip():
        return None
    parts = urlsplit(raw.strip())
    if parts.scheme.lower() in ("http", "https") and parts.netloc:
        return f"{parts.scheme.lower()}://{parts.netloc.lower()}"
    return None


def _trusted_forwarded_origin(request: Optional[Request]) -> Optional[str]:
    if request is None:
        return None
    peer_host = request.client.host if request.client else None
    if not _is_trusted_proxy_peer(peer_host):
        return None
    xf_host = (request.headers.get("x-forwarded-host") or "").split(",")[0].strip()
    if not xf_host:
        return None
    xf_proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    scheme = xf_proto if xf_proto in ("http", "https") else "https"
    return _normalize_origin(f"{scheme}://{xf_host}")


def _resolve_app_base_url(
    origin_hint: Optional[str] = None,
    request: Optional[Request] = None,
) -> str:
    settings = get_settings()
    primary = _normalize_origin(settings.APP_PUBLIC_URL) or "http://localhost:3001"
    allowed = {primary}
    for entry in (settings.APP_PUBLIC_URLS or "").split(","):
        norm = _normalize_origin(entry)
        if norm:
            allowed.add(norm)
    for candidate_raw in (origin_hint, _trusted_forwarded_origin(request)):
        candidate = _normalize_origin(candidate_raw)
        if candidate and candidate in allowed:
            return candidate
    return primary


def _remaining_email_cooldown(last_sent_at: Optional[datetime], cooldown_seconds: int = 60) -> int:
    last_utc = _as_utc(last_sent_at)
    if last_utc is None:
        return 0
    elapsed = (datetime.now(timezone.utc) - last_utc).total_seconds()
    remaining = int(cooldown_seconds - elapsed)
    return remaining if remaining > 0 else 0


def _pick_msg(locale: Optional[str], *, id_msg: str, en_msg: str) -> str:
    return en_msg if (locale or "").strip().lower().startswith("en") else id_msg


def _raise_email_delivery_503(
    exc: Exception,
    *,
    action: str,
    recipient: Optional[str],
    locale: Optional[str],
) -> NoReturn:
    if isinstance(exc, EmailBlockedError):
        # Log internal relay setup hints strictly server-side to avoid exposing config details to clients.
        logger.error(
            f"Blocked SMTP ({action}) to {recipient}: {exc}. "
            "Configure GMAIL_WEBHOOK_URL or BREVO_API_KEY (HTTPS 443) in .dockerenv."
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_pick_msg(
                locale,
                id_msg="Layanan pengiriman email sedang tidak dapat terhubung ke server Gmail. Silakan coba beberapa saat lagi atau hubungi administrator.",
                en_msg="Email delivery cannot reach the Gmail server right now. Please try again shortly or contact the administrator.",
            ),
        ) from exc

    logger.error(f"Failed sending {action} email to {recipient}: {exc}")
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=_pick_msg(
            locale,
            id_msg="Gagal mengirim email saat ini. Silakan coba lagi beberapa saat lagi.",
            en_msg="Unable to send the email right now. Please try again shortly.",
        ),
    ) from exc


_TRUSTED_PROXY_NETS = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    # Published Cloudflare IPv4 proxy ranges so direct Cloudflare connections preserve CF-Connecting-IP.
    ipaddress.ip_network("173.245.48.0/20"),
    ipaddress.ip_network("103.21.244.0/22"),
    ipaddress.ip_network("103.22.200.0/22"),
    ipaddress.ip_network("103.31.4.0/22"),
    ipaddress.ip_network("141.101.64.0/18"),
    ipaddress.ip_network("108.162.192.0/18"),
    ipaddress.ip_network("190.93.240.0/20"),
    ipaddress.ip_network("188.114.96.0/20"),
    ipaddress.ip_network("197.234.240.0/22"),
    ipaddress.ip_network("198.41.128.0/17"),
    ipaddress.ip_network("162.158.0.0/15"),
    ipaddress.ip_network("104.16.0.0/13"),
    ipaddress.ip_network("104.24.0.0/14"),
    ipaddress.ip_network("172.64.0.0/13"),
    ipaddress.ip_network("131.0.72.0/22"),
)


def _is_trusted_proxy_peer(peer_host: Optional[str]) -> bool:
    if not peer_host or not peer_host.strip():
        return False
    clean = peer_host.strip()
    try:
        addr = ipaddress.ip_address(clean)
        return any(addr in net for net in _TRUSTED_PROXY_NETS)
    except ValueError:
        return clean.lower() in ("localhost", "testclient")


def extract_client_ip(request: Optional[Request], remote_ip: Optional[str] = None) -> str:
    """Resolve client IP from trusted reverse-proxy headers only when peer is a local/private proxy."""
    if remote_ip and remote_ip.strip():
        return remote_ip.split(",")[0].strip()
    if request is None:
        return "127.0.0.1"
    peer_host = request.client.host if request.client else None
    if _is_trusted_proxy_peer(peer_host):
        for header_name in ("cf-connecting-ip", "x-forwarded-for", "x-real-ip"):
            val = request.headers.get(header_name)
            if val and val.strip():
                return val.split(",")[0].strip()
    return peer_host or "127.0.0.1"


def _extract_ip_from_request(request: Optional[Request], remote_ip: Optional[str] = None) -> str:
    return extract_client_ip(request, remote_ip)


def _audit_auth_event(
    event: str,
    *,
    ip: str = "127.0.0.1",
    account_id: Optional[int] = None,
    identifier: Optional[str] = None,
    detail: Optional[str] = None,
) -> None:
    import asyncio

    clean_ident = identifier.strip().lower() if identifier and identifier.strip() else None
    ident_hash = (
        hashlib.sha256(clean_ident.encode("utf-8")).hexdigest()[:12]
        if clean_ident
        else None
    )
    logger.info(
        "AUTH_AUDIT",
        action=event,
        ip=ip,
        account_id=account_id,
        ident_hash=ident_hash,
        detail=detail,
    )

    async def _persist() -> None:
        try:
            from app.repositories.admin_repository import AdminRepository
            is_bad = event.endswith(("failed", "blocked", "limited"))
            async with async_session_factory() as session:
                async with session.begin():
                    await AdminRepository(session).insert_audit_log(
                        category="auth",
                        action=event,
                        actor_username=clean_ident if (clean_ident and "@" not in clean_ident) else None,
                        target_identifier=clean_ident,
                        ip_address=ip,
                        status="blocked" if is_bad else "ok",
                        detail_text=detail or event,
                        detail_json={"account_id": account_id, "ident_hash": ident_hash},
                    )
        except Exception:
            pass

    try:
        asyncio.get_running_loop().create_task(_persist())
    except RuntimeError:
        pass


def _allowed_auth_origins(request: Optional[Request] = None) -> set[str]:
    settings = get_settings()
    allowed: set[str] = set()
    explicit_turnstile_hosts = _parse_allowed_turnstile_hosts(settings.TURNSTILE_ALLOWED_HOSTS)
    trusted_hosts = set(explicit_turnstile_hosts)
    trusted_hosts.update({"localhost", "127.0.0.1", "::1"})
    for th in explicit_turnstile_hosts:
        clean_th = th.strip().lower().strip(".")
        if clean_th and "*" not in clean_th:
            host_for_url = f"[{clean_th}]" if ":" in clean_th else clean_th
            allowed.add(f"https://{host_for_url}")
            allowed.add(f"http://{host_for_url}")
    for candidate in (
        settings.APP_PUBLIC_URL,
        *(settings.APP_PUBLIC_URLS or "").split(","),
        *(settings.CORS_ORIGINS or "").split(","),
    ):
        norm = _normalize_origin(candidate)
        if norm:
            allowed.add(norm)
            parsed_norm = urlsplit(norm)
            if parsed_norm.hostname:
                trusted_hosts.add(parsed_norm.hostname.lower().strip("."))
    if request is not None:
        peer_host = request.client.host if request.client else None
        is_trusted_proxy = _is_trusted_proxy_peer(peer_host)
        sec_fetch = (request.headers.get("sec-fetch-site") or "").strip().lower()
        host_candidates = [request.headers.get("host") or ""]
        if is_trusted_proxy:
            xf_host = (request.headers.get("x-forwarded-host") or "").split(",")[0]
            if xf_host:
                host_candidates.insert(0, xf_host)
        for raw_host in host_candidates:
            host_hdr = raw_host.strip().lower()
            if not host_hdr:
                continue
            parsed_hdr = urlsplit(f"http://{host_hdr}")
            hdr_hostname = (parsed_hdr.hostname or "").lower().strip(".")
            if not hdr_hostname:
                continue
            # Allow true same-origin requests arriving through a trusted local/Docker/Cloudflare proxy.
            is_proxy_same_origin = is_trusted_proxy and sec_fetch != "cross-site" and (
                sec_fetch == "same-origin" or "." in hdr_hostname
            )
            if hdr_hostname in trusted_hosts or is_proxy_same_origin:
                host_for_url = f"[{hdr_hostname}]" if ":" in hdr_hostname else hdr_hostname
                allowed.add(f"http://{host_hdr}")
                allowed.add(f"https://{host_hdr}")
                allowed.add(f"http://{host_for_url}")
                allowed.add(f"https://{host_for_url}")
    return allowed


def _verify_trusted_origin(request: Optional[Request], ip: str, locale: str = "id") -> None:
    if request is None:
        return
    origin_hdr = request.headers.get("origin")
    sec_fetch = (request.headers.get("sec-fetch-site") or "").strip().lower()
    if origin_hdr:
        norm_origin = _normalize_origin(origin_hdr)
        if not norm_origin or norm_origin not in _allowed_auth_origins(request):
            host_dbg = (request.headers.get("host") or "").strip()
            xfh_dbg = (request.headers.get("x-forwarded-host") or "").strip()
            peer_dbg = request.client.host if request.client else None
            _audit_auth_event(
                "csrf_blocked",
                ip=ip,
                detail=f"untrusted_origin={origin_hdr} host={host_dbg} xfh={xfh_dbg} sec_fetch={sec_fetch} peer={peer_dbg}",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=_pick_msg(
                    locale,
                    id_msg="Permintaan ditolak oleh validasi keamanan origin.",
                    en_msg="Request blocked by trusted origin validation.",
                ),
            )
    elif sec_fetch == "cross-site":
        _audit_auth_event("csrf_blocked", ip=ip, detail="sec_fetch_site=cross-site")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=_pick_msg(
                locale,
                id_msg="Permintaan cross-site tidak diizinkan.",
                en_msg="Cross-site requests are not allowed.",
            ),
        )


async def _enforce_auth_rate_limit(
    action: str,
    ip: str,
    *,
    max_requests: int,
    window_seconds: int = 60,
    locale: str = "id",
) -> None:
    if not get_settings().AUTH_RATE_LIMIT_ENABLED:
        return
    bucket = int(time.time() // window_seconds)
    redis_key = f"rl:auth:{action}:{ip}:{bucket}"
    current_count = 0

    redis = await get_redis_client()
    if redis is not None:
        try:
            current_count = int(await redis.incr(redis_key))
            if current_count == 1:
                await redis.expire(redis_key, window_seconds + 10)
        except Exception as exc:
            logger.debug(f"Redis auth rate-limit fallback active: {exc}")
            current_count = 0

    if current_count == 0:
        mem_key = f"{action}:{ip}"
        now = time.time()
        cnt, reset_at = _IN_MEM_AUTH_RL_BUCKETS.get(mem_key, (0, now + window_seconds))
        if now >= reset_at:
            cnt = 0
            reset_at = now + window_seconds
        cnt += 1
        _IN_MEM_AUTH_RL_BUCKETS[mem_key] = (cnt, reset_at)
        current_count = cnt

    if current_count > max_requests:
        _audit_auth_event("rate_limited", ip=ip, detail=f"action={action} count={current_count}")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=_pick_msg(
                locale,
                id_msg=f"Terlalu banyak percobaan {action}. Silakan tunggu 1 menit lalu coba lagi.",
                en_msg="Too many attempts. Please wait a minute and try again.",
            ),
        )


def _extract_request_hostname(request: Optional[Request]) -> Optional[str]:
    """Extract clean lowercase hostname (without port) from Origin, trusted X-Forwarded-Host, Host, or Referer."""
    if request is None:
        return None
    peer_host = request.client.host if request.client else None
    header_order = ("origin", "x-forwarded-host", "host", "referer") if _is_trusted_proxy_peer(peer_host) else ("origin", "host", "referer")
    for header_name in header_order:
        raw_val = (request.headers.get(header_name) or "").split(",")[0].strip()
        if not raw_val:
            continue
        candidate = raw_val if "://" in raw_val else f"http://{raw_val}"
        parsed = urlsplit(candidate)
        if parsed.hostname:
            return parsed.hostname.lower().strip(".")
    return None


def _normalize_identifier_phone(identifier: str) -> Optional[str]:
    raw = identifier.strip()
    if not raw or "@" in raw or not any(ch.isdigit() for ch in raw):
        return None
    try:
        return normalize_phone_number(raw)
    except ValueError:
        return None


def _parse_allowed_turnstile_hosts(raw_hosts: Optional[str]) -> set[str]:
    hosts: set[str] = set()
    for entry in (raw_hosts or "").split(","):
        cleaned = entry.strip()
        if not cleaned:
            continue
        candidate = cleaned if "://" in cleaned else f"http://{cleaned}"
        parsed = urlsplit(candidate)
        if parsed.hostname:
            hosts.add(parsed.hostname.lower().strip("."))
    return hosts


def _raise_auth_unavailable_503(exc: Exception, *, action: str, locale: str = "id") -> NoReturn:
    """Translate DB outage/recovery or JWT configuration errors into structured HTTP 503."""
    if isinstance(exc, RuntimeError):
        logger.error(f"[AUTH_CONFIG_ERROR] {action}: {exc}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_pick_msg(
                locale,
                id_msg="Konfigurasi keamanan otentikasi server belum siap. Hubungi administrator.",
                en_msg="Authentication security configuration is not ready on the server.",
            ),
        ) from exc

    logger.error(f"[AUTH_DB_UNAVAILABLE] {action}: {exc}")
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=_pick_msg(
            locale,
            id_msg="Layanan database otentikasi sedang dalam pemulihan. Silakan coba beberapa saat lagi.",
            en_msg="Authentication database service is recovering. Please try again in a moment.",
        ),
    ) from exc


class AuthService:
    """Orchestrates account authentication, Gmail activation, password reset, Turnstile, and seed accounts."""

    @staticmethod
    def _is_turnstile_active(request: Optional[Request] = None) -> bool:
        settings = get_settings()
        site_key = (settings.TURNSTILE_SITE_KEY or "").strip()
        secret_key = (settings.TURNSTILE_SECRET_KEY or "").strip()
        if not (site_key and secret_key):
            return False
        allowed_hosts = _parse_allowed_turnstile_hosts(settings.TURNSTILE_ALLOWED_HOSTS)
        if not allowed_hosts:
            return True
        req_host = _extract_request_hostname(request)
        return bool(req_host and req_host in allowed_hosts)

    def get_public_config(self, request: Optional[Request] = None) -> AuthConfigResponse:
        settings = get_settings()
        site_key = (settings.TURNSTILE_SITE_KEY or "").strip() or None
        turnstile_on = self._is_turnstile_active(request)
        smtp_ready = is_smtp_configured()
        return AuthConfigResponse(
            turnstile_enabled=turnstile_on,
            turnstile_site_key=site_key if turnstile_on else None,
            registration_enabled=True,
            email_verification_enabled=bool(settings.EMAIL_VERIFICATION_REQUIRED and smtp_ready),
            smtp_configured=smtp_ready,
        )

    async def _verify_turnstile_if_needed(
        self,
        token: Optional[str],
        remote_ip: Optional[str],
        locale: str = "id",
        request: Optional[Request] = None,
    ) -> None:
        settings = get_settings()
        secret = (settings.TURNSTILE_SECRET_KEY or "").strip()
        if not self._is_turnstile_active(request):
            return
        if not token or not token.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=_pick_msg(
                    locale,
                    id_msg="Verifikasi keamanan Turnstile wajib diselesaikan.",
                    en_msg="Please complete the Turnstile security check.",
                ),
            )
        try:
            client = get_http_client()
            resp = await client.post(
                "https://challenges.cloudflare.com/turnstile/v0/siteverify",
                data={
                    "secret": secret,
                    "response": token.strip(),
                    **({"remoteip": remote_ip} if remote_ip else {}),
                },
                timeout=8.0,
            )
            data = resp.json()
            if not data.get("success"):
                logger.warning(f"Turnstile rejection codes: {data.get('error-codes')}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=_pick_msg(
                        locale,
                        id_msg="Verifikasi keamanan gagal. Silakan muat ulang captcha.",
                        en_msg="Security verification failed. Please retry the captcha.",
                    ),
                )
        except HTTPException:
            raise
        except Exception as exc:
            logger.warning(f"Turnstile verification HTTP error: {exc}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=_pick_msg(
                    locale,
                    id_msg="Layanan verifikasi keamanan sedang sibuk.",
                    en_msg="Security verification service is temporarily busy.",
                ),
            )

    async def register(
        self,
        payload: RegisterRequest,
        remote_ip: Optional[str] = None,
        origin_hint: Optional[str] = None,
        request: Optional[Request] = None,
    ) -> RegisterResponse:
        client_ip = _extract_ip_from_request(request, remote_ip)
        _verify_trusted_origin(request, client_ip, locale=payload.locale)
        await _enforce_auth_rate_limit("register", client_ip, max_requests=3, window_seconds=60, locale=payload.locale)
        await self._verify_turnstile_if_needed(payload.turnstile_token, client_ip, locale=payload.locale, request=request)
        settings = get_settings()
        smtp_ready = is_smtp_configured()
        require_verification = bool(settings.EMAIL_VERIFICATION_REQUIRED)

        if require_verification and not smtp_ready:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=_pick_msg(
                    payload.locale,
                    id_msg="Layanan verifikasi email Gmail belum dikonfigurasi di server.",
                    en_msg="Gmail verification service is not configured on the server.",
                ),
            )

        try:
            async with async_session_factory() as session:
                async with session.begin():
                    repo = AuthRepository(session)
                    if await repo.get_by_username(payload.username):
                        raise HTTPException(status_code=409, detail="Username sudah digunakan.")
                    if await repo.get_by_email(payload.email):
                        raise HTTPException(status_code=409, detail="Email sudah terdaftar.")
                    if payload.phone_number and await repo.get_by_phone(payload.phone_number):
                        raise HTTPException(status_code=409, detail="Nomor telepon sudah terdaftar.")

                    display_name = (payload.full_name or payload.username).strip()
                    row = await repo.create_account(
                        username=payload.username,
                        email=payload.email,
                        phone_number=payload.phone_number,
                        full_name=display_name,
                        password_hash=hash_password(payload.password),
                        role="member",
                        is_active=True,
                        email_verified=not require_verification,
                    )
                    now_dt = datetime.now(timezone.utc)

                    if require_verification:
                        raw_token = secrets.token_urlsafe(32)
                        ttl_sec = max(300, int(settings.EMAIL_VERIFICATION_TTL_SECONDS or 86400))
                        row.verification_token_hash = _hash_action_token(raw_token)
                        row.verification_expires_at = now_dt + timedelta(seconds=ttl_sec)
                        row.auth_email_sent_at = now_dt
                        await session.flush()
                        await session.refresh(row)

                        resolved_origin = origin_hint or (
                            request.headers.get("origin") or request.headers.get("referer")
                            if request is not None
                            else None
                        )
                        base_url = _resolve_app_base_url(resolved_origin, request=request)
                        activation_url = f"{base_url}/verify-email?token={quote(raw_token, safe='')}"
                        try:
                            await send_activation_email(
                                recipient=row.email or payload.email,
                                full_name=row.full_name,
                                activation_url=activation_url,
                                ttl_seconds=ttl_sec,
                                locale=payload.locale,
                            )
                        except Exception as exc:
                            _raise_email_delivery_503(
                                exc,
                                action="register_activation",
                                recipient=row.email or payload.email,
                                locale=payload.locale,
                            )

                        _audit_auth_event("register.pending_verification", ip=client_ip, account_id=row.id, identifier=row.username)
                        return RegisterResponse(
                            status="verification_required",
                            requires_email_verification=True,
                            email=row.email,
                            message=_pick_msg(
                                payload.locale,
                                id_msg=f"Tautan aktivasi telah dikirim ke {row.email}. Cek kotak masuk atau folder spam Anda.",
                                en_msg=f"An activation link has been sent to {row.email}. Please check your inbox or spam folder.",
                            ),
                            account=to_account_out(row),
                        )

                    row.last_login_at = now_dt
                    await session.flush()
                    await session.refresh(row)
                    account_out = to_account_out(row)
                    token, ttl = issue_access_token(row)
        except HTTPException:
            raise
        except (RuntimeError, SQLAlchemyError, OSError) as exc:
            _raise_auth_unavailable_503(exc, action="register", locale=payload.locale)

        _audit_auth_event("register.created", ip=client_ip, account_id=account_out.id, identifier=account_out.username)
        return RegisterResponse(
            status="created",
            requires_email_verification=False,
            email=account_out.email,
            access_token=token,
            expires_in=ttl,
            account=account_out,
        )

    async def login(
        self,
        payload: LoginRequest,
        remote_ip: Optional[str] = None,
        request: Optional[Request] = None,
    ) -> AuthSessionResponse:
        client_ip = _extract_ip_from_request(request, remote_ip)
        _verify_trusted_origin(request, client_ip)
        await _enforce_auth_rate_limit("login", client_ip, max_requests=5, window_seconds=60)
        await self._verify_turnstile_if_needed(payload.turnstile_token, client_ip, request=request)
        try:
            async with async_session_factory() as session:
                async with session.begin():
                    repo = AuthRepository(session)
                    row = await repo.get_by_identifier(
                        payload.identifier,
                        normalized_phone=_normalize_identifier_phone(payload.identifier),
                    )
                    if row is None or not verify_password(payload.password, row.password_hash):
                        _audit_auth_event("login.failed", ip=client_ip, identifier=payload.identifier, detail="bad_credentials")
                        raise HTTPException(
                            status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Username / email atau kata sandi salah.",
                        )
                    if not row.is_active:
                        _audit_auth_event("login.blocked", ip=client_ip, account_id=row.id, identifier=row.username, detail="inactive")
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail="Akun Anda sedang dinonaktifkan.",
                        )
                    if not row.email_verified:
                        _audit_auth_event("login.blocked", ip=client_ip, account_id=row.id, identifier=row.username, detail="email_unverified")
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail="Email belum diaktivasi. Cek Gmail Anda atau kirim ulang email aktivasi.",
                        )
                    now_dt = datetime.now(timezone.utc)
                    row.last_login_at = now_dt
                    await session.flush()
                    await session.refresh(row)
                    account_out = to_account_out(row)
                    token, ttl = issue_access_token(row)
        except HTTPException:
            raise
        except (RuntimeError, SQLAlchemyError, OSError) as exc:
            _raise_auth_unavailable_503(exc, action="login")

        _audit_auth_event("login.success", ip=client_ip, account_id=account_out.id, identifier=account_out.username)
        return AuthSessionResponse(
            status="ok",
            access_token=token,
            expires_in=ttl,
            account=account_out,
        )

    async def get_account_by_id(self, account_id: int) -> Optional[AuthAccount]:
        async with async_session_factory() as session:
            repo = AuthRepository(session)
            return await repo.get_by_id(account_id)

    async def update_profile(
        self,
        account_id: int,
        payload: UpdateProfileRequest,
        request: Optional[Request] = None,
    ) -> AuthAccountOut:
        _verify_trusted_origin(request, _extract_ip_from_request(request))
        async with async_session_factory() as session:
            async with session.begin():
                repo = AuthRepository(session)
                current = await repo.get_by_id(account_id)
                if current is None:
                    raise HTTPException(status_code=404, detail="Akun tidak ditemukan.")

                next_full_name = payload.full_name if payload.full_name is not None else current.full_name
                next_email = payload.email if "email" in payload.model_fields_set else current.email
                next_phone = payload.phone_number if "phone_number" in payload.model_fields_set else current.phone_number

                if next_email and next_email != current.email:
                    existing_email = await repo.get_by_email(next_email)
                    if existing_email and existing_email.id != account_id:
                        raise HTTPException(status_code=409, detail="Email sudah digunakan akun lain.")
                if next_phone and next_phone != current.phone_number:
                    existing_phone = await repo.get_by_phone(next_phone)
                    if existing_phone and existing_phone.id != account_id:
                        raise HTTPException(status_code=409, detail="Nomor telepon sudah digunakan akun lain.")

                current.full_name = next_full_name
                current.email = next_email
                current.phone_number = next_phone
                current.updated_at = datetime.now(timezone.utc)
                await session.flush()
                await session.refresh(current)
                return to_account_out(current)

    async def change_password(
        self,
        account_id: int,
        payload: ChangePasswordRequest,
        request: Optional[Request] = None,
    ) -> AuthSessionResponse:
        client_ip = _extract_ip_from_request(request)
        _verify_trusted_origin(request, client_ip)
        async with async_session_factory() as session:
            async with session.begin():
                repo = AuthRepository(session)
                current = await repo.get_by_id(account_id)
                if current is None:
                    raise HTTPException(status_code=404, detail="Akun tidak ditemukan.")
                if not verify_password(payload.current_password, current.password_hash):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Kata sandi saat ini tidak sesuai.",
                    )
                if payload.current_password == payload.new_password:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Kata sandi baru tidak boleh sama dengan kata sandi lama.",
                    )
                current.password_hash = hash_password(payload.new_password)
                current.updated_at = datetime.now(timezone.utc)
                await session.flush()
                await session.refresh(current)
                account_out = to_account_out(current)
                token, ttl = issue_access_token(current)

        await revoke_prior_user_tokens(current.id, keep_token=token)
        _audit_auth_event("password.changed", ip=client_ip, account_id=account_out.id, identifier=account_out.username)
        return AuthSessionResponse(
            status="password_updated",
            access_token=token,
            expires_in=ttl,
            account=account_out,
        )

    async def verify_email(
        self,
        payload: VerifyEmailRequest,
        request: Optional[Request] = None,
    ) -> AuthSessionResponse:
        client_ip = _extract_ip_from_request(request)
        _verify_trusted_origin(request, client_ip, locale=payload.locale)
        await _enforce_auth_rate_limit("verify_email", client_ip, max_requests=10, window_seconds=60, locale=payload.locale)
        token_hash = _hash_action_token(payload.token)
        now_dt = datetime.now(timezone.utc)
        async with async_session_factory() as session:
            async with session.begin():
                repo = AuthRepository(session)
                row = await repo.get_by_verification_token_hash(token_hash)
                expires_at = _as_utc(row.verification_expires_at) if row else None
                if row is None or expires_at is None or expires_at < now_dt:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=_pick_msg(
                            payload.locale,
                            id_msg="Tautan aktivasi tidak valid atau sudah kedaluwarsa. Silakan minta tautan baru.",
                            en_msg="Activation link is invalid or has expired. Please request a new link.",
                        ),
                    )
                if not row.is_active:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail=_pick_msg(
                            payload.locale,
                            id_msg="Akun Anda sedang dinonaktifkan.",
                            en_msg="Your account is disabled.",
                        ),
                    )
                row.email_verified = True
                row.verification_token_hash = None
                row.verification_expires_at = None
                row.last_login_at = now_dt
                row.updated_at = now_dt
                await session.flush()
                await session.refresh(row)
                account_out = to_account_out(row)
                token, ttl = issue_access_token(row)

        _audit_auth_event("email.verified", ip=client_ip, account_id=account_out.id, identifier=account_out.username)
        return AuthSessionResponse(
            status="verified",
            access_token=token,
            expires_in=ttl,
            account=account_out,
        )

    async def resend_verification(
        self,
        payload: ResendVerificationRequest,
        remote_ip: Optional[str] = None,
        origin_hint: Optional[str] = None,
        request: Optional[Request] = None,
    ) -> ActionMessageResponse:
        client_ip = _extract_ip_from_request(request, remote_ip)
        _verify_trusted_origin(request, client_ip, locale=payload.locale)
        await _enforce_auth_rate_limit(
            "resend_verification",
            client_ip,
            max_requests=3,
            window_seconds=60,
            locale=payload.locale,
        )
        if payload.turnstile_token:
            await self._verify_turnstile_if_needed(payload.turnstile_token, client_ip, locale=payload.locale, request=request)
        if not is_smtp_configured():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=_pick_msg(
                    payload.locale,
                    id_msg="Layanan email Gmail belum dikonfigurasi.",
                    en_msg="Gmail email service is not configured.",
                ),
            )

        settings = get_settings()
        now_dt = datetime.now(timezone.utc)
        resolved_origin = origin_hint or (
            request.headers.get("origin") or request.headers.get("referer")
            if request is not None
            else None
        )
        async with async_session_factory() as session:
            async with session.begin():
                repo = AuthRepository(session)
                row = await repo.get_by_identifier(
                    payload.identifier,
                    normalized_phone=_normalize_identifier_phone(payload.identifier),
                )
                if row is not None and not row.email_verified and row.email:
                    cooldown = _remaining_email_cooldown(row.auth_email_sent_at, 60)
                    if cooldown > 0:
                        return ActionMessageResponse(
                            status="cooldown",
                            cooldown_seconds=cooldown,
                            message=_pick_msg(
                                payload.locale,
                                id_msg=f"Mohon tunggu {cooldown} detik sebelum mengirim ulang email aktivasi.",
                                en_msg=f"Please wait {cooldown} seconds before resending the activation email.",
                            ),
                        )
                    raw_token = secrets.token_urlsafe(32)
                    ttl_sec = max(300, int(settings.EMAIL_VERIFICATION_TTL_SECONDS or 86400))
                    row.verification_token_hash = _hash_action_token(raw_token)
                    row.verification_expires_at = now_dt + timedelta(seconds=ttl_sec)
                    row.auth_email_sent_at = now_dt
                    await session.flush()

                    base_url = _resolve_app_base_url(resolved_origin, request=request)
                    activation_url = f"{base_url}/verify-email?token={quote(raw_token, safe='')}"
                    try:
                        await send_activation_email(
                            recipient=row.email,
                            full_name=row.full_name,
                            activation_url=activation_url,
                            ttl_seconds=ttl_sec,
                            locale=payload.locale,
                        )
                    except Exception as exc:
                        _raise_email_delivery_503(
                            exc,
                            action="resend_activation",
                            recipient=row.email,
                            locale=payload.locale,
                        )

        _audit_auth_event("email.verification_resent", ip=client_ip, identifier=payload.identifier)
        return ActionMessageResponse(
            status="sent",
            cooldown_seconds=60,
            message=_pick_msg(
                payload.locale,
                id_msg="Jika akun belum terverifikasi, tautan aktivasi baru telah dikirim ke Gmail Anda.",
                en_msg="If your account is unverified, a new activation link has been sent to your Gmail.",
            ),
        )

    async def forgot_password(
        self,
        payload: ForgotPasswordRequest,
        remote_ip: Optional[str] = None,
        origin_hint: Optional[str] = None,
        request: Optional[Request] = None,
    ) -> ActionMessageResponse:
        client_ip = _extract_ip_from_request(request, remote_ip)
        _verify_trusted_origin(request, client_ip, locale=payload.locale)
        await _enforce_auth_rate_limit(
            "forgot_password",
            client_ip,
            max_requests=3,
            window_seconds=60,
            locale=payload.locale,
        )
        await self._verify_turnstile_if_needed(payload.turnstile_token, client_ip, locale=payload.locale, request=request)
        if not is_smtp_configured():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=_pick_msg(
                    payload.locale,
                    id_msg="Layanan email Gmail belum dikonfigurasi untuk reset kata sandi.",
                    en_msg="Gmail email service is not configured for password resets.",
                ),
            )

        settings = get_settings()
        now_dt = datetime.now(timezone.utc)
        resolved_origin = origin_hint or (
            request.headers.get("origin") or request.headers.get("referer")
            if request is not None
            else None
        )

        async with async_session_factory() as session:
            async with session.begin():
                repo = AuthRepository(session)
                row = await repo.get_by_identifier(
                    payload.identifier,
                    normalized_phone=_normalize_identifier_phone(payload.identifier),
                )
                if row is not None and row.is_active and row.email:
                    cooldown = _remaining_email_cooldown(row.auth_email_sent_at, 60)
                    if cooldown == 0:
                        raw_token = secrets.token_urlsafe(32)
                        ttl_sec = max(300, int(settings.PASSWORD_RESET_TTL_SECONDS or 1800))
                        row.reset_token_hash = _hash_action_token(raw_token)
                        row.reset_expires_at = now_dt + timedelta(seconds=ttl_sec)
                        row.auth_email_sent_at = now_dt
                        await session.flush()

                        base_url = _resolve_app_base_url(resolved_origin, request=request)
                        reset_url = f"{base_url}/reset-password?token={quote(raw_token, safe='')}"
                        try:
                            await send_password_reset_email(
                                recipient=row.email,
                                full_name=row.full_name,
                                reset_url=reset_url,
                                ttl_seconds=ttl_sec,
                                locale=payload.locale,
                            )
                        except Exception as exc:
                            _raise_email_delivery_503(
                                exc,
                                action="password_reset",
                                recipient=row.email,
                                locale=payload.locale,
                            )

        _audit_auth_event("password.reset_requested", ip=client_ip, identifier=payload.identifier)
        return ActionMessageResponse(
            status="sent",
            cooldown_seconds=60,
            message=_pick_msg(
                payload.locale,
                id_msg="Jika akun dengan identitas tersebut terdaftar, tautan reset kata sandi telah dikirim ke Gmail Anda.",
                en_msg="If an account matches those details, a password reset link has been sent to your Gmail.",
            ),
        )

    async def validate_reset_token(self, raw_token: str, locale: str = "id") -> ActionMessageResponse:
        if not raw_token or len(raw_token.strip()) < 16:
            return ActionMessageResponse(
                status="invalid",
                valid=False,
                message=_pick_msg(
                    locale,
                    id_msg="Tautan reset kata sandi tidak valid.",
                    en_msg="Password reset link is invalid.",
                ),
            )
        token_hash = _hash_action_token(raw_token)
        now_dt = datetime.now(timezone.utc)
        async with async_session_factory() as session:
            repo = AuthRepository(session)
            row = await repo.get_by_reset_token_hash(token_hash)
            expires_at = _as_utc(row.reset_expires_at) if row else None
            is_valid = bool(row and row.is_active and expires_at and expires_at >= now_dt)
        if not is_valid:
            return ActionMessageResponse(
                status="invalid",
                valid=False,
                message=_pick_msg(
                    locale,
                    id_msg="Tautan reset kata sandi sudah kedaluwarsa atau pernah digunakan.",
                    en_msg="Password reset link has expired or has already been used.",
                ),
            )
        return ActionMessageResponse(
            status="valid",
            valid=True,
            message=_pick_msg(
                locale,
                id_msg="Tautan valid. Silakan buat kata sandi baru Anda.",
                en_msg="Link is valid. Please enter your new password.",
            ),
        )

    async def reset_password(
        self,
        payload: ResetPasswordRequest,
        request: Optional[Request] = None,
    ) -> ActionMessageResponse:
        client_ip = _extract_ip_from_request(request)
        _verify_trusted_origin(request, client_ip, locale=payload.locale)
        await _enforce_auth_rate_limit("reset_password", client_ip, max_requests=5, window_seconds=60, locale=payload.locale)
        token_hash = _hash_action_token(payload.token)
        now_dt = datetime.now(timezone.utc)
        async with async_session_factory() as session:
            async with session.begin():
                repo = AuthRepository(session)
                row = await repo.get_by_reset_token_hash(token_hash)
                expires_at = _as_utc(row.reset_expires_at) if row else None
                if row is None or not row.is_active or expires_at is None or expires_at < now_dt:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=_pick_msg(
                            payload.locale,
                            id_msg="Tautan reset kata sandi tidak valid atau sudah kedaluwarsa.",
                            en_msg="Password reset link is invalid or has expired.",
                        ),
                    )
                row.password_hash = hash_password(payload.new_password)
                row.email_verified = True
                row.verification_token_hash = None
                row.verification_expires_at = None
                row.reset_token_hash = None
                row.reset_expires_at = None
                row.updated_at = now_dt
                await session.flush()

        await revoke_prior_user_tokens(row.id, keep_token=None)
        _audit_auth_event("password.reset_completed", ip=client_ip, account_id=row.id, identifier=row.username)
        return ActionMessageResponse(
            status="reset_complete",
            valid=True,
            message=_pick_msg(
                payload.locale,
                id_msg="Kata sandi berhasil diperbarui. Silakan masuk menggunakan kata sandi baru Anda.",
                en_msg="Your password has been updated. Please sign in with your new password.",
            ),
        )

    @classmethod
    async def ensure_seed_accounts(cls) -> int:
        """Idempotently seed accounts declared in env `AUTH_SEED_ACCOUNTS_JSON` without touching existing rows."""
        raw_json = (get_settings().AUTH_SEED_ACCOUNTS_JSON or "").strip()
        if not raw_json:
            return 0
        try:
            items, _ = json.JSONDecoder().raw_decode(raw_json)
            if not isinstance(items, list):
                return 0
        except Exception as exc:
            logger.warning(f"Invalid AUTH_SEED_ACCOUNTS_JSON skipped: {exc}")
            return 0

        created_count = 0
        async with async_session_factory() as session:
            async with session.begin():
                repo = AuthRepository(session)
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    username = str(item.get("username") or "").strip().lower()
                    pwd_b64 = str(item.get("password_b64") or "").strip()
                    password = ""
                    if pwd_b64:
                        try:
                            password = base64.b64decode(pwd_b64).decode("utf-8")
                        except Exception:
                            password = ""
                    if not password:
                        password = str(item.get("password") or "")
                    if not username or len(password) < 6:
                        continue
                    existing = await repo.get_by_username(username)
                    if existing is not None:
                        continue
                    email_raw = (item.get("email") or "").strip().lower() or None
                    phone_raw = (item.get("phone_number") or "").strip() or None
                    try:
                        phone_norm = normalize_phone_number(phone_raw) if phone_raw else None
                    except ValueError:
                        phone_norm = None
                    role_raw = str(item.get("role") or "admin").strip().lower()
                    role = role_raw if role_raw in ROLE_BADGE_MAP else "member"
                    full_name = str(item.get("full_name") or username).strip()
                    await repo.create_account(
                        username=username,
                        email=email_raw,
                        phone_number=phone_norm,
                        full_name=full_name,
                        password_hash=hash_password(password),
                        role=role,
                        is_active=True,
                    )
                    created_count += 1
        if created_count > 0:
            logger.info(f"Seeded {created_count} web auth account(s) from environment.")
        return created_count


_auth_service = AuthService()


async def get_optional_account(request: Request) -> Optional[AuthAccount]:
    """Resolve optional session account without failing `/auth/session` on transient DB errors."""
    try:
        token = extract_bearer_or_cookie_token(request)
        if not token:
            return None
        claims = decode_access_token(token)
        if not claims or not claims.get("sub"):
            return None
        if await is_token_revoked(claims):
            return None
        try:
            account_id = int(claims["sub"])
        except (TypeError, ValueError):
            return None
        account = await _auth_service.get_account_by_id(account_id)
    except Exception as exc:
        logger.warning(f"[AUTH_SESSION_DEGRADED] Optional session lookup failed, falling back to unauthenticated: {exc}")
        return None
    if account is None or not account.is_active or not getattr(account, "email_verified", True):
        return None
    return account


async def require_admin_or_api_secret(request: Request) -> Optional[AuthAccount]:
    """Allow operational/admin mutations only via server `API_KEY_SECRET` or active admin account."""
    settings = get_settings()
    secret = (settings.API_KEY_SECRET or "").strip()
    supplied_x_key = (request.headers.get("x-api-key") or "").strip()
    auth_hdr = (request.headers.get("authorization") or "").strip()
    bearer_tok = ""
    if auth_hdr.lower().startswith("bearer "):
        bearer_tok = auth_hdr[7:].strip()

    if secret:
        if supplied_x_key and hmac.compare_digest(supplied_x_key, secret):
            return None
        if bearer_tok and hmac.compare_digest(bearer_tok, secret):
            return None

    account = await get_optional_account(request)
    if account is not None and (account.role or "").strip().lower() == "admin":
        return account

    if account is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hak akses admin diperlukan untuk operasi ini.",
        )
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Autentikasi admin atau X-Api-Key server diperlukan.",
    )


async def get_current_account(
    account: Optional[AuthAccount] = Depends(get_optional_account),
) -> AuthAccount:
    if account is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autentikasi diperlukan. Silakan login terlebih dahulu.",
        )
    return account


def require_roles(*allowed_roles: str) -> Callable:
    normalized = {r.lower() for r in allowed_roles}

    async def _guard(account: AuthAccount = Depends(get_current_account)) -> AuthAccount:
        if (account.role or "member").lower() not in normalized:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Hak akses tidak mencukupi untuk operasi ini.",
            )
        return account

    return _guard
