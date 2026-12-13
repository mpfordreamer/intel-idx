"""Centralized activity logger, actor context, and non-blocking Redis telemetry store."""

import asyncio
from collections import deque
from contextvars import ContextVar, Token
from datetime import datetime, timezone
import json
import re
import sys
from typing import Any, Deque, Dict, List, Optional

# ANSI Color and Formatting Codes
CYAN = "\033[96m"
PURPLE = "\033[95m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
RED = "\033[91m"
MAGENTA = "\033[95m"
BRIGHT_MAGENTA = "\033[95;1m"
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"

LABEL_COLORS: Dict[str, str] = {
    "[IP_DETECTION]": CYAN,
    "[CONNECT_AI]": PURPLE,
    "[PROCESS_AI]": GREEN,
    "[CONNECT_PLATFORM]": YELLOW,
    "[SCRAPER_PIPELINE]": BLUE,
    "[RAG_DETECTION]": BRIGHT_MAGENTA,
    "[ADMIN_ACTION]": GREEN,
}

LOG_TRAIL_REDIS_KEY = "idx:admin:log_trail"
USER_STATS_REDIS_PREFIX = "idx:admin:user_stats:"
USER_EVENTS_REDIS_PREFIX = "idx:admin:user_events:"
AI_MODEL_STATS_REDIS_KEY = "idx:admin:ai_model_stats"
AI_MODEL_RECENT_REDIS_KEY = "idx:admin:ai_model_recent"

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
_SECRET_RE = re.compile(
    r"(bearer\s+[A-Za-z0-9\-_.~+/=]+|eyJ[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+|"
    r"(?:password|secret|api_key|token)=[^\s,&]+)",
    re.IGNORECASE,
)

_CURRENT_ACTOR_USERNAME: ContextVar[Optional[str]] = ContextVar("current_actor_username", default=None)
_RECENT_SYSTEM_LOGS: Deque[Dict[str, Any]] = deque(maxlen=400)
_RECENT_AI_CALLS: Deque[Dict[str, Any]] = deque(maxlen=100)
_LOCAL_AI_STATS: Dict[str, Dict[str, Any]] = {}
_LOCAL_USER_STATS: Dict[str, Dict[str, Any]] = {}
_LOCAL_USER_EVENTS: Dict[str, Deque[Dict[str, Any]]] = {}
_MAX_LOCAL_USER_ENTRIES = 500


def set_current_actor_username(username: Optional[str]) -> Token:
    return _CURRENT_ACTOR_USERNAME.set(username.strip().lower() if username and username.strip() else None)


def reset_current_actor_username(token: Token) -> None:
    _CURRENT_ACTOR_USERNAME.reset(token)


def get_current_actor_username() -> Optional[str]:
    return _CURRENT_ACTOR_USERNAME.get()


def _sanitize_text(val: Any) -> str:
    clean = _ANSI_RE.sub("", str(val or ""))
    return _SECRET_RE.sub("***", clean)


def _sanitize_dict(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not data:
        return {}
    out: Dict[str, Any] = {}
    for k, v in data.items():
        if v is None:
            continue
        low_k = str(k).lower()
        if any(s in low_k for s in ("password", "secret", "token", "api_key", "authorization")):
            out[str(k)] = "***"
        else:
            out[str(k)] = _sanitize_text(v) if isinstance(v, str) else v
    return out


async def _push_system_log_redis(entry: Dict[str, Any]) -> None:
    try:
        from app.utils.redis import get_redis_client
        r = await get_redis_client()
        if not r:
            return
        await r.lpush(LOG_TRAIL_REDIS_KEY, json.dumps(entry, default=str))
        await r.ltrim(LOG_TRAIL_REDIS_KEY, 0, 999)
    except Exception:
        pass


def log_activity(
    label: str,
    summary: str,
    details: Optional[Dict[str, Any]] = None,
    level: str = "INFO",
) -> None:
    """Print structured ANSI activity log to stdout and enqueue non-blocking trail entry."""
    now_dt = datetime.now(timezone.utc)
    now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    color = LABEL_COLORS.get(label, RESET)
    if level == "ERROR":
        color = RED
    elif level == "WARNING":
        color = YELLOW

    detail_str = ""
    if details:
        pairs = []
        for k, v in details.items():
            if v is not None:
                pairs.append(f"{k}={v}")
        if pairs:
            detail_str = f" {DIM}|{RESET} {BOLD}{' '.join(pairs)}{RESET}"

    log_line = f"[{now_str}] {color}{BOLD}{label:<20}{RESET} {summary}{detail_str}\n"

    try:
        sys.stdout.write(log_line)
        sys.stdout.flush()
    except Exception:
        print(f"[{now_str}] {label} {summary}")

    clean_details = _sanitize_dict(details)
    path_val = str(clean_details.get("path") or "")
    # Skip noisy Docker health polling from the admin Log Trail store.
    if label == "[IP_DETECTION]" and path_val in ("/api/v1/health", "/health"):
        return

    entry: Dict[str, Any] = {
        "id": f"sys-{int(now_dt.timestamp() * 1000)}-{len(_RECENT_SYSTEM_LOGS)}",
        "ts": now_dt.isoformat(),
        "source": "system",
        "category": "system",
        "level": (level or "INFO").upper(),
        "action": _sanitize_text(label),
        "actor_username": get_current_actor_username(),
        "ip_address": clean_details.get("ip"),
        "summary": _sanitize_text(summary),
        "details": clean_details,
    }
    _RECENT_SYSTEM_LOGS.appendleft(entry)
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(_push_system_log_redis(entry))
    except RuntimeError:
        pass


def log_rag_detection(
    summary: str,
    details: Optional[Dict[str, Any]] = None,
    level: str = "INFO",
) -> None:
    """High-visibility stdout logger dedicated to RAG context retrieval and dossier hits."""
    log_activity(
        label="[RAG_DETECTION]",
        summary=summary,
        details=details,
        level=level,
    )


async def record_user_request_telemetry(
    *,
    username: str,
    ip_address: str,
    method: str,
    path: str,
    status_code: int,
    latency_ms: float,
) -> None:
    """Track non-noisy per-user endpoint telemetry in Redis with in-memory fallback."""
    if not username or path in ("/api/v1/health", "/health", "/api/v1/auth/session"):
        return
    clean_user = username.strip().lower()
    now_iso = datetime.now(timezone.utc).isoformat()
    is_chat = path.startswith("/api/v1/ai/chat")

    if clean_user not in _LOCAL_USER_STATS and len(_LOCAL_USER_STATS) >= _MAX_LOCAL_USER_ENTRIES:
        oldest_key = next(iter(_LOCAL_USER_STATS))
        _LOCAL_USER_STATS.pop(oldest_key, None)
        _LOCAL_USER_EVENTS.pop(oldest_key, None)
    stat = _LOCAL_USER_STATS.setdefault(
        clean_user,
        {"request_count": 0, "ai_chat_count": 0},
    )
    stat["last_seen_at"] = now_iso
    stat["last_ip"] = ip_address
    stat["last_endpoint"] = f"{method} {path}"
    stat["request_count"] = int(stat.get("request_count", 0)) + 1
    if is_chat:
        stat["ai_chat_count"] = int(stat.get("ai_chat_count", 0)) + 1

    ev = {
        "ts": now_iso,
        "source": "http_request",
        "action": f"{method} {path}",
        "status": "ok" if status_code < 400 else "error",
        "ip_address": ip_address,
        "path": path,
        "latency_ms": round(float(latency_ms), 2),
        "detail": f"HTTP {status_code}",
    }
    buf = _LOCAL_USER_EVENTS.setdefault(clean_user, deque(maxlen=100))
    buf.appendleft(ev)

    try:
        from app.utils.redis import get_redis_client
        r = await get_redis_client()
        if not r:
            return
        stats_key = f"{USER_STATS_REDIS_PREFIX}{clean_user}"
        await r.hset(
            stats_key,
            mapping={
                "last_seen_at": now_iso,
                "last_ip": ip_address,
                "last_endpoint": f"{method} {path}",
            },
        )
        await r.hincrby(stats_key, "request_count", 1)
        if is_chat:
            await r.hincrby(stats_key, "ai_chat_count", 1)
        ev_key = f"{USER_EVENTS_REDIS_PREFIX}{clean_user}"
        await r.lpush(ev_key, json.dumps(ev))
        await r.ltrim(ev_key, 0, 99)
    except Exception:
        pass


def record_ai_model_usage(
    *,
    domain: str,
    router: str,
    configured_model: str,
    actual_model: Optional[str] = None,
    latency_ms: float = 0.0,
    success: bool = True,
    username: Optional[str] = None,
) -> None:
    """Record active AI gateway/model call telemetry into Redis & in-memory ring buffer."""
    now_iso = datetime.now(timezone.utc).isoformat()
    eff_actual = (actual_model or configured_model or "unknown").strip()
    eff_cfg = (configured_model or eff_actual).strip()
    eff_router = (router or "default").strip().lower()
    eff_domain = (domain or "global").strip().lower()
    actor = (username or get_current_actor_username() or None)
    lat = round(float(latency_ms), 2)

    stat_key = f"{eff_router}|{eff_actual}"
    entry_stat = _LOCAL_AI_STATS.setdefault(
        stat_key,
        {
            "router": eff_router,
            "model": eff_actual,
            "calls": 0,
            "success_calls": 0,
            "failed_calls": 0,
            "latency_sum_ms": 0.0,
            "last_used_at": now_iso,
        },
    )
    entry_stat["calls"] += 1
    if success:
        entry_stat["success_calls"] += 1
    else:
        entry_stat["failed_calls"] += 1
    entry_stat["latency_sum_ms"] += lat
    entry_stat["last_used_at"] = now_iso

    call_record = {
        "ts": now_iso,
        "domain": eff_domain,
        "router": eff_router,
        "configured_model": eff_cfg,
        "actual_model": eff_actual,
        "success": bool(success),
        "latency_ms": lat,
        "username": actor,
    }
    _RECENT_AI_CALLS.appendleft(call_record)

    async def _push_ai_redis() -> None:
        try:
            from app.utils.redis import get_redis_client
            r = await get_redis_client()
            if not r:
                return
            current_raw = await r.hget(AI_MODEL_STATS_REDIS_KEY, stat_key)
            current = json.loads(current_raw) if current_raw else {
                "router": eff_router,
                "model": eff_actual,
                "calls": 0,
                "success_calls": 0,
                "failed_calls": 0,
                "latency_sum_ms": 0.0,
            }
            current["calls"] = int(current.get("calls", 0)) + 1
            if success:
                current["success_calls"] = int(current.get("success_calls", 0)) + 1
            else:
                current["failed_calls"] = int(current.get("failed_calls", 0)) + 1
            current["latency_sum_ms"] = round(float(current.get("latency_sum_ms", 0.0)) + lat, 2)
            current["last_used_at"] = now_iso
            await r.hset(AI_MODEL_STATS_REDIS_KEY, stat_key, json.dumps(current))
            await r.lpush(AI_MODEL_RECENT_REDIS_KEY, json.dumps(call_record))
            await r.ltrim(AI_MODEL_RECENT_REDIS_KEY, 0, 49)
        except Exception:
            pass

    try:
        loop = asyncio.get_running_loop()
        loop.create_task(_push_ai_redis())
    except RuntimeError:
        pass


async def read_system_logs(limit: int = 100) -> List[Dict[str, Any]]:
    try:
        from app.utils.redis import get_redis_client
        r = await get_redis_client()
        if r:
            raw_items = await r.lrange(LOG_TRAIL_REDIS_KEY, 0, max(0, limit - 1))
            if raw_items:
                return [json.loads(item) for item in raw_items]
    except Exception:
        pass
    return list(_RECENT_SYSTEM_LOGS)[:limit]


async def read_user_stats(username: str) -> Dict[str, Any]:
    clean_user = username.strip().lower()
    try:
        from app.utils.redis import get_redis_client
        r = await get_redis_client()
        if r:
            raw = await r.hgetall(f"{USER_STATS_REDIS_PREFIX}{clean_user}")
            if raw:
                return {
                    "last_seen_at": raw.get("last_seen_at"),
                    "last_ip": raw.get("last_ip"),
                    "last_endpoint": raw.get("last_endpoint"),
                    "request_count": int(raw.get("request_count") or 0),
                    "ai_chat_count": int(raw.get("ai_chat_count") or 0),
                }
    except Exception:
        pass
    local = _LOCAL_USER_STATS.get(clean_user) or {}
    return {
        "last_seen_at": local.get("last_seen_at"),
        "last_ip": local.get("last_ip"),
        "last_endpoint": local.get("last_endpoint"),
        "request_count": int(local.get("request_count") or 0),
        "ai_chat_count": int(local.get("ai_chat_count") or 0),
    }


async def read_all_user_stats_map(usernames: List[str]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for uname in usernames:
        out[uname.strip().lower()] = await read_user_stats(uname)
    return out


async def read_user_events(username: str, limit: int = 50) -> List[Dict[str, Any]]:
    clean_user = username.strip().lower()
    try:
        from app.utils.redis import get_redis_client
        r = await get_redis_client()
        if r:
            raw_items = await r.lrange(f"{USER_EVENTS_REDIS_PREFIX}{clean_user}", 0, max(0, limit - 1))
            if raw_items:
                return [json.loads(item) for item in raw_items]
    except Exception:
        pass
    return list(_LOCAL_USER_EVENTS.get(clean_user, ()))[:limit]


async def read_ai_model_telemetry() -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    stats_list: List[Dict[str, Any]] = []
    recent_list: List[Dict[str, Any]] = []
    try:
        from app.utils.redis import get_redis_client
        r = await get_redis_client()
        if r:
            raw_hash = await r.hgetall(AI_MODEL_STATS_REDIS_KEY)
            if raw_hash:
                for raw_v in raw_hash.values():
                    d = json.loads(raw_v)
                    calls = int(d.get("calls") or 0)
                    avg_lat = round(float(d.get("latency_sum_ms", 0.0)) / calls, 2) if calls > 0 else 0.0
                    stats_list.append({
                        "router": d.get("router", "default"),
                        "model": d.get("model", "unknown"),
                        "calls": calls,
                        "success_calls": int(d.get("success_calls") or 0),
                        "failed_calls": int(d.get("failed_calls") or 0),
                        "avg_latency_ms": avg_lat,
                        "last_used_at": d.get("last_used_at"),
                    })
            raw_recent = await r.lrange(AI_MODEL_RECENT_REDIS_KEY, 0, 24)
            if raw_recent:
                recent_list = [json.loads(item) for item in raw_recent]
    except Exception:
        pass

    if not stats_list and _LOCAL_AI_STATS:
        for d in _LOCAL_AI_STATS.values():
            calls = int(d.get("calls") or 0)
            avg_lat = round(float(d.get("latency_sum_ms", 0.0)) / calls, 2) if calls > 0 else 0.0
            stats_list.append({
                "router": d.get("router", "default"),
                "model": d.get("model", "unknown"),
                "calls": calls,
                "success_calls": int(d.get("success_calls") or 0),
                "failed_calls": int(d.get("failed_calls") or 0),
                "avg_latency_ms": avg_lat,
                "last_used_at": d.get("last_used_at"),
            })
    if not recent_list and _RECENT_AI_CALLS:
        recent_list = list(_RECENT_AI_CALLS)[:25]

    stats_list.sort(key=lambda x: x["calls"], reverse=True)
    return stats_list, recent_list
