"""Super Admin orchestration service: exclusive @ternakautomation guard, user tracking, log trail & AI setup."""

from datetime import datetime, timezone
import json
import time
from typing import Any, Dict, List, Optional
from fastapi import HTTPException, Request, status
from sqlalchemy import text

from app.config import get_settings
from app.models.auth_model import AuthAccount
from app.repositories.admin_repository import AdminRepository
from app.repositories.auth_repository import AuthRepository
from app.schemas.admin_schema import (
    AdminAiSetupConfigOut,
    AdminAiSetupResponse,
    AdminAiSetupUpdateRequest,
    AdminGatewayProbeResponse,
    AdminLogEntryOut,
    AdminLogsResponse,
    AdminOverviewResponse,
    AdminUserActivityResponse,
    AdminUserCountsOut,
    AdminUserOut,
    AdminUsersListResponse,
    AdminUserTimelineItem,
    AdminUserUpdateRequest,
    DiscoveredGatewayModelsOut,
    DomainRouterModelOut,
    FailoverTierOut,
    GatewayStatusOut,
    ModelUsageStatOut,
    RecentModelCallOut,
)
from app.services.auth_service import ROLE_BADGE_MAP, decode_access_token, extract_bearer_or_cookie_token, is_token_revoked
from app.services.hermes.gateway import resolve_ai_router, resolve_hermes_endpoints
from app.services.llm_factory import LLMFactory
from app.utils.activity_logger import (
    log_activity,
    read_ai_model_telemetry,
    read_all_user_stats_map,
    read_system_logs,
    read_user_events,
    read_user_stats,
)
from app.utils.db_session import async_session_factory
from app.utils.http_client import get_http_client
from app.utils.llm_circuit_breaker import LLMCircuitBreaker
from app.utils.logger import get_logger
from app.utils.redis import get_redis_client

logger = get_logger("services.admin")

SUPER_ADMIN_USERNAME = "ternakautomation"
AI_SETUP_CONFIG_KEY = "ai_setup"
AI_SETUP_REDIS_KEY = "idx:config:ai_setup"

_AI_FIELD_TO_SETTINGS_ATTR: Dict[str, str] = {
    "default_analysis_engine": "DEFAULT_ANALYSIS_ENGINE",
    "ai_router_mode": "AI_ROUTER_MODE",
    "xau_ai_router_mode": "XAU_AI_ROUTER_MODE",
    "ihsg_ai_router_mode": "IHSG_AI_ROUTER_MODE",
    "stocks_ai_router_mode": "STOCKS_AI_ROUTER_MODE",
    "broadcast_ai_router_mode": "BROADCAST_AI_ROUTER_MODE",
    "hermes_deep_router_mode": "HERMES_DEEP_ROUTER_MODE",
    "llm_model_name": "LLM_MODEL_NAME",
    "nine_router_model": "NINE_ROUTER_MODEL",
    "hermes_model": "HERMES_MODEL",
}

_LAST_SYNCED_AI_VERSION: Optional[str] = None


def mask_secret_status(val: Optional[str]) -> tuple[bool, str]:
    clean = (val or "").strip()
    if not clean:
        return False, "Not Configured"
    if len(clean) >= 8:
        return True, f"Configured (****{clean[-4:]})"
    return True, "Configured"


def _extract_ip(request: Optional[Request]) -> str:
    if request is None:
        return "127.0.0.1"
    for hdr in ("cf-connecting-ip", "x-forwarded-for", "x-real-ip"):
        val = request.headers.get(hdr)
        if val and val.strip():
            return val.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


def apply_ai_setup_overrides(cfg_dict: Optional[Dict[str, Any]]) -> None:
    """Apply persisted AI router/engine/model overrides onto active runtime Settings."""
    global _LAST_SYNCED_AI_VERSION
    if not isinstance(cfg_dict, dict):
        return
    settings = get_settings()
    model_changed = False
    for field_name, attr_name in _AI_FIELD_TO_SETTINGS_ATTR.items():
        raw_val = cfg_dict.get(field_name)
        if isinstance(raw_val, str) and raw_val.strip():
            clean_val = raw_val.strip()
            if getattr(settings, attr_name, None) != clean_val:
                setattr(settings, attr_name, clean_val)
                if "MODEL" in attr_name:
                    model_changed = True
    if model_changed:
        LLMFactory._model_cache.clear()
    ver = cfg_dict.get("updated_at")
    if isinstance(ver, str):
        _LAST_SYNCED_AI_VERSION = ver


async def load_persisted_ai_setup() -> None:
    """Load cluster AI setup overrides from PostgreSQL at process startup and cache in Redis."""
    try:
        async with async_session_factory() as session:
            row = await AdminRepository(session).get_runtime_config(AI_SETUP_CONFIG_KEY)
            if row and isinstance(row.config_json, dict):
                payload = dict(row.config_json)
                payload["updated_by"] = row.updated_by
                payload["updated_at"] = row.updated_at.isoformat() if row.updated_at else None
                apply_ai_setup_overrides(payload)
                r = await get_redis_client()
                if r:
                    await r.set(AI_SETUP_REDIS_KEY, json.dumps(payload))
    except Exception as exc:
        logger.debug(f"Initial AI setup load skipped: {exc}")


async def sync_ai_setup_from_redis() -> None:
    """Lightweight worker/backend sync check so AI setup edits propagate across containers."""
    global _LAST_SYNCED_AI_VERSION
    try:
        r = await get_redis_client()
        if not r:
            return
        raw = await r.get(AI_SETUP_REDIS_KEY)
        if not raw:
            return
        parsed = json.loads(raw)
        ver = parsed.get("updated_at") if isinstance(parsed, dict) else None
        if ver and ver != _LAST_SYNCED_AI_VERSION:
            apply_ai_setup_overrides(parsed)
    except Exception:
        pass


async def require_super_admin(request: Request) -> AuthAccount:
    """Strictly restrict /api/v1/admin/* access to the active @ternakautomation admin account."""
    token = extract_bearer_or_cookie_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autentikasi diperlukan untuk mengakses terminal admin.",
        )
    claims = decode_access_token(token)
    if not claims or await is_token_revoked(claims):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesi tidak valid atau telah berakhir.",
        )
    try:
        account_id = int(claims["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token tidak valid.") from exc

    async with async_session_factory() as session:
        row = await AuthRepository(session).get_by_id(account_id)
    if row is None or not row.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Akun tidak aktif.")

    if (row.username or "").strip().lower() != SUPER_ADMIN_USERNAME or (row.role or "").strip().lower() != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akses ditolak: hanya akun Super Admin @ternakautomation yang diizinkan.",
        )
    return row


def _to_admin_user_out(row: AuthAccount, stats: Optional[Dict[str, Any]] = None) -> AdminUserOut:
    role_clean = (row.role or "member").strip().lower()
    st = stats or {}
    return AdminUserOut(
        id=row.id,
        username=row.username,
        email=row.email,
        full_name=row.full_name,
        role=role_clean,
        role_badge=ROLE_BADGE_MAP.get(role_clean, role_clean.upper()),
        is_active=bool(row.is_active),
        email_verified=bool(getattr(row, "email_verified", True)),
        last_login_at=row.last_login_at,
        created_at=row.created_at,
        last_seen_at=st.get("last_seen_at"),
        last_ip=st.get("last_ip"),
        last_endpoint=st.get("last_endpoint"),
        request_count=int(st.get("request_count") or 0),
        ai_chat_count=int(st.get("ai_chat_count") or 0),
    )


def _current_ai_config_out(updated_by: Optional[str] = None, updated_at: Optional[str] = None) -> AdminAiSetupConfigOut:
    s = get_settings()
    return AdminAiSetupConfigOut(
        default_analysis_engine=(getattr(s, "DEFAULT_ANALYSIS_ENGINE", "hermes") or "hermes").strip().lower(),
        ai_router_mode=(getattr(s, "AI_ROUTER_MODE", "default") or "default").strip().lower(),
        xau_ai_router_mode=(getattr(s, "XAU_AI_ROUTER_MODE", "bifrost") or "bifrost").strip().lower(),
        ihsg_ai_router_mode=(getattr(s, "IHSG_AI_ROUTER_MODE", "bifrost") or "bifrost").strip().lower(),
        stocks_ai_router_mode=(getattr(s, "STOCKS_AI_ROUTER_MODE", "9router") or "9router").strip().lower(),
        broadcast_ai_router_mode=(getattr(s, "BROADCAST_AI_ROUTER_MODE", "9router") or "9router").strip().lower(),
        hermes_deep_router_mode=(getattr(s, "HERMES_DEEP_ROUTER_MODE", "hermes") or "hermes").strip().lower(),
        llm_model_name=(getattr(s, "LLM_MODEL_NAME", "default") or "default").strip(),
        nine_router_model=(getattr(s, "NINE_ROUTER_EFFECTIVE_MODEL", None) or getattr(s, "NINE_ROUTER_MODEL", "free-model-combo") or "free-model-combo").strip(),
        hermes_model=(getattr(s, "HERMES_MODEL", "hermes") or "hermes").strip(),
        updated_by=updated_by,
        updated_at=updated_at,
    )


def _build_domain_resolutions() -> List[DomainRouterModelOut]:
    s = get_settings()
    domains = [
        ("global", getattr(s, "AI_ROUTER_MODE", "default")),
        ("ihsg", getattr(s, "IHSG_AI_ROUTER_MODE", "bifrost")),
        ("xau", getattr(s, "XAU_AI_ROUTER_MODE", "bifrost")),
        ("stocks", getattr(s, "STOCKS_AI_ROUTER_MODE", "9router")),
        ("broadcast", getattr(s, "BROADCAST_AI_ROUTER_MODE", "9router")),
        ("terminal", getattr(s, "HERMES_DEEP_ROUTER_MODE", "hermes")),
    ]
    out: List[DomainRouterModelOut] = []
    for dom, cfg_mode in domains:
        resolved_router, router_cfg = resolve_ai_router(domain=dom, settings_obj=s)
        if resolved_router == "hermes":
            eps, _ = resolve_hermes_endpoints(s)
            active_model = getattr(s, "HERMES_MODEL", "hermes") or "hermes"
            gw_url = eps[0] if eps else getattr(s, "HERMES_BASE_URL", None)
        elif router_cfg:
            active_model = router_cfg.get("model") or "unknown"
            gw_url = router_cfg.get("base_url")
        else:
            tiers = LLMFactory.get_tier_configs(purpose=dom)
            active_model = tiers[0]["model"] if tiers else "unconfigured"
            gw_url = tiers[0]["base_url"] if tiers else None
        out.append(
            DomainRouterModelOut(
                domain=dom,
                configured_mode=str(cfg_mode or "default"),
                resolved_router=resolved_router,
                active_model=str(active_model),
                gateway_url=gw_url,
            )
        )
    return out


def _gateway_endpoints_snapshot() -> List[GatewayStatusOut]:
    s = get_settings()
    bifrost_ok, bifrost_status = mask_secret_status(getattr(s, "BIFROST_API_KEY", None))
    nine_ok, nine_status = mask_secret_status(getattr(s, "NINE_ROUTER_EFFECTIVE_KEY", None))
    hermes_ok, hermes_status = mask_secret_status(getattr(s, "HERMES_API_KEY", None))
    gem_ok, gem_status = mask_secret_status(getattr(s, "GEMINI_API_KEY", None))
    groq_ok, groq_status = mask_secret_status(getattr(s, "GROQ_API_KEY", None))
    hermes_eps, _ = resolve_hermes_endpoints(s)

    def _cb_state(key: str) -> str:
        info = LLMCircuitBreaker._tier_data.get(key)
        return str(info.get("state", "CLOSED")) if info else "CLOSED"

    return [
        GatewayStatusOut(
            gateway="bifrost",
            label="Bifrost Gateway",
            base_url=getattr(s, "BIFROST_BASE_URL", None),
            active_model=getattr(s, "LLM_MODEL_NAME", "default"),
            key_status=bifrost_status,
            configured=bool(bifrost_ok and (getattr(s, "BIFROST_BASE_URL", None) or "").strip()),
            circuit_state=_cb_state("Bifrost Gateway"),
        ),
        GatewayStatusOut(
            gateway="9router",
            label="9Router Gateway",
            base_url=getattr(s, "NINE_ROUTER_EFFECTIVE_URL", None),
            active_model=getattr(s, "NINE_ROUTER_EFFECTIVE_MODEL", "free-model-combo"),
            key_status=nine_status,
            configured=bool(nine_ok and (getattr(s, "NINE_ROUTER_EFFECTIVE_URL", None) or "").strip()),
            circuit_state=_cb_state("9Router Gateway (Free Model Combo)"),
        ),
        GatewayStatusOut(
            gateway="hermes",
            label="Hermes Agent Gateway",
            base_url=hermes_eps[0] if hermes_eps else getattr(s, "HERMES_BASE_URL", None),
            active_model=getattr(s, "HERMES_MODEL", "hermes"),
            key_status=hermes_status,
            configured=bool(hermes_eps),
            circuit_state="CLOSED",
        ),
        GatewayStatusOut(
            gateway="gemini",
            label="Google AI Studio (Fallback)",
            base_url=getattr(s, "GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"),
            active_model=getattr(s, "GEMINI_MODEL", "gemini-3.8-flash"),
            key_status=gem_status,
            configured=gem_ok,
            circuit_state=_cb_state("Google AI Studio (Gemini)"),
        ),
        GatewayStatusOut(
            gateway="groq",
            label="Groq Cloud (Fallback)",
            base_url=getattr(s, "GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
            active_model=getattr(s, "GROQ_MODEL", "openai/gpt-oss-120b"),
            key_status=groq_status,
            configured=groq_ok,
            circuit_state=_cb_state("Groq Cloud (Fast Failover)"),
        ),
    ]


class AdminService:
    """Super Admin operations for user tracking, log trail, and AI setup."""

    async def get_overview(self, current_admin: AuthAccount) -> AdminOverviewResponse:
        postgres_ok = False
        counts_dict = {"total": 0, "active": 0, "verified": 0, "admins": 0}
        audit_24h = 0
        tracked_active_users = 0

        try:
            async with async_session_factory() as session:
                await session.execute(text("SELECT 1"))
                postgres_ok = True
                repo = AdminRepository(session)
                counts_dict = await repo.get_user_counts()
                audit_24h = await repo.count_recent_audit_logs(hours=24)
                users = await repo.list_users(limit=200)
                stats_map = await read_all_user_stats_map([u.username for u in users])
                tracked_active_users = sum(1 for st in stats_map.values() if int(st.get("request_count") or 0) > 0)
        except Exception as exc:
            logger.error(f"Admin overview DB query failed: {exc}")

        redis_ok = False
        try:
            r = await get_redis_client()
            if r:
                redis_ok = bool(await r.ping())
        except Exception:
            redis_ok = False

        sys_logs = await read_system_logs(limit=200)
        resolutions = _build_domain_resolutions()
        active_models = {d.domain: f"{d.resolved_router} ({d.active_model})" for d in resolutions}
        s = get_settings()

        return AdminOverviewResponse(
            super_admin_username=current_admin.username,
            environment=s.ENVIRONMENT,
            postgres_ok=postgres_ok,
            redis_ok=redis_ok,
            users=AdminUserCountsOut(**counts_dict),
            audit_events_24h=audit_24h,
            system_logs_cached=len(sys_logs),
            tracked_active_users=tracked_active_users,
            default_analysis_engine=(getattr(s, "DEFAULT_ANALYSIS_ENGINE", "hermes") or "hermes"),
            ai_router_mode=(getattr(s, "AI_ROUTER_MODE", "default") or "default"),
            active_models=active_models,
        )

    async def list_users(
        self,
        *,
        search: Optional[str] = None,
        role: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: int = 100,
    ) -> AdminUsersListResponse:
        async with async_session_factory() as session:
            repo = AdminRepository(session)
            counts_dict = await repo.get_user_counts()
            rows = await repo.list_users(search=search, role=role, status_filter=status_filter, limit=limit)

        stats_map = await read_all_user_stats_map([r.username for r in rows])
        out_users = [_to_admin_user_out(r, stats_map.get(r.username.lower())) for r in rows]
        return AdminUsersListResponse(
            counts=AdminUserCountsOut(**counts_dict),
            users=out_users,
        )

    async def update_user(
        self,
        *,
        current_admin: AuthAccount,
        account_id: int,
        payload: AdminUserUpdateRequest,
        request: Optional[Request] = None,
    ) -> AdminUserOut:
        client_ip = _extract_ip(request)
        now_dt = datetime.now(timezone.utc)
        async with async_session_factory() as session:
            async with session.begin():
                repo = AdminRepository(session)
                target = await repo.get_user_by_id(account_id)
                if target is None:
                    raise HTTPException(status_code=404, detail="Akun pengguna tidak ditemukan.")

                if target.username.strip().lower() == SUPER_ADMIN_USERNAME:
                    if payload.role is not None and payload.role != "admin":
                        raise HTTPException(status_code=400, detail="Role Super Admin @ternakautomation tidak boleh diturunkan.")
                    if payload.is_active is False:
                        raise HTTPException(status_code=400, detail="Akun Super Admin @ternakautomation tidak boleh dinonaktifkan.")

                updated = await repo.update_user_fields(
                    account_id,
                    role=payload.role,
                    is_active=payload.is_active,
                    email_verified=payload.email_verified,
                    updated_at=now_dt,
                )
                assert updated is not None
                await repo.insert_audit_log(
                    category="admin",
                    action="admin.user.updated",
                    actor_username=current_admin.username,
                    target_identifier=updated.username,
                    ip_address=client_ip,
                    status="ok",
                    detail_text=f"role={updated.role} is_active={updated.is_active} email_verified={updated.email_verified}",
                    detail_json={
                        "account_id": updated.id,
                        "role": updated.role,
                        "is_active": updated.is_active,
                        "email_verified": updated.email_verified,
                    },
                )

        log_activity(
            label="[ADMIN_ACTION]",
            summary=f"Super Admin updated @{updated.username}",
            details={"role": updated.role, "active": updated.is_active, "verified": updated.email_verified, "ip": client_ip},
        )
        stats = await read_user_stats(updated.username)
        return _to_admin_user_out(updated, stats)

    async def delete_user(
        self,
        *,
        current_admin: AuthAccount,
        account_id: int,
        request: Optional[Request] = None,
    ) -> Dict[str, Any]:
        client_ip = _extract_ip(request)
        async with async_session_factory() as session:
            async with session.begin():
                repo = AdminRepository(session)
                target = await repo.get_user_by_id(account_id)
                if target is None:
                    raise HTTPException(status_code=404, detail="Akun pengguna tidak ditemukan.")
                if target.username.strip().lower() == SUPER_ADMIN_USERNAME or target.id == current_admin.id:
                    raise HTTPException(status_code=400, detail="Akun Super Admin @ternakautomation tidak dapat dihapus.")

                deleted_username = target.username
                deleted_email = target.email
                await repo.delete_user(account_id)
                await repo.insert_audit_log(
                    category="admin",
                    action="admin.user.deleted",
                    actor_username=current_admin.username,
                    target_identifier=deleted_username,
                    ip_address=client_ip,
                    status="warning",
                    detail_text=f"Deleted account id={account_id} email={deleted_email}",
                    detail_json={"deleted_account_id": account_id, "deleted_username": deleted_username},
                )

        log_activity(
            label="[ADMIN_ACTION]",
            summary=f"Super Admin deleted @{deleted_username}",
            details={"deleted_id": account_id, "ip": client_ip},
            level="WARNING",
        )
        return {"status": "deleted", "account_id": account_id, "username": deleted_username}

    async def get_user_activity(self, *, account_id: int, limit: int = 60) -> AdminUserActivityResponse:
        async with async_session_factory() as session:
            repo = AdminRepository(session)
            row = await repo.get_user_by_id(account_id)
            if row is None:
                raise HTTPException(status_code=404, detail="Akun pengguna tidak ditemukan.")
            audit_rows = await repo.list_user_audit_logs(username=row.username, email=row.email, limit=limit)

        stats = await read_user_stats(row.username)
        req_events = await read_user_events(row.username, limit=limit)
        _, recent_ai = await read_ai_model_telemetry()

        timeline: List[AdminUserTimelineItem] = []
        for a in audit_rows:
            timeline.append(
                AdminUserTimelineItem(
                    ts=a.created_at.isoformat() if a.created_at else "",
                    source=f"audit:{a.category}",
                    action=a.action,
                    status=a.status,
                    ip_address=a.ip_address,
                    detail=a.detail_text,
                )
            )
        for ev in req_events:
            timeline.append(
                AdminUserTimelineItem(
                    ts=str(ev.get("ts") or ""),
                    source=str(ev.get("source") or "http_request"),
                    action=str(ev.get("action") or "request"),
                    status=str(ev.get("status") or "ok"),
                    ip_address=ev.get("ip_address"),
                    path=ev.get("path"),
                    latency_ms=ev.get("latency_ms"),
                    detail=ev.get("detail"),
                )
            )
        low_u = row.username.strip().lower()
        for call in recent_ai:
            if (call.get("username") or "").strip().lower() == low_u:
                timeline.append(
                    AdminUserTimelineItem(
                        ts=str(call.get("ts") or ""),
                        source="ai_model",
                        action=f"AI {call.get('domain', 'global')}",
                        status="ok" if call.get("success") else "error",
                        latency_ms=call.get("latency_ms"),
                        model_used=f"{call.get('router')}: {call.get('actual_model')}",
                        detail=f"configured={call.get('configured_model')}",
                    )
                )

        timeline.sort(key=lambda item: item.ts, reverse=True)
        return AdminUserActivityResponse(
            user=_to_admin_user_out(row, stats),
            timeline=timeline[:limit],
        )

    async def get_logs(
        self,
        *,
        source: str = "all",
        actor: Optional[str] = None,
        level: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 120,
    ) -> AdminLogsResponse:
        items: List[AdminLogEntryOut] = []
        src_clean = (source or "all").strip().lower()

        if src_clean in ("all", "audit"):
            async with async_session_factory() as session:
                repo = AdminRepository(session)
                audit_rows = await repo.list_audit_logs(actor=actor, search=search, limit=limit)
            for row in audit_rows:
                items.append(
                    AdminLogEntryOut(
                        id=f"audit-{row.id}",
                        ts=row.created_at.isoformat() if row.created_at else "",
                        source="audit",
                        category=row.category,
                        level="WARNING" if row.status in ("warning", "blocked", "error") else "INFO",
                        action=row.action,
                        actor_username=row.actor_username,
                        target_identifier=row.target_identifier,
                        ip_address=row.ip_address,
                        summary=row.detail_text or row.action,
                        details=row.detail_json or {},
                    )
                )

        if src_clean in ("all", "system"):
            sys_logs = await read_system_logs(limit=max(limit, 200))
            low_actor = actor.strip().lower() if actor and actor.strip() else None
            low_search = search.strip().lower() if search and search.strip() else None
            for idx, entry in enumerate(sys_logs):
                e_actor = (entry.get("actor_username") or "").lower()
                if low_actor and e_actor != low_actor:
                    continue
                if low_search:
                    blob = f"{entry.get('action','')} {entry.get('summary','')} {e_actor} {entry.get('details','')}".lower()
                    if low_search not in blob:
                        continue
                items.append(
                    AdminLogEntryOut(
                        id=str(entry.get("id") or f"sys-{idx}"),
                        ts=str(entry.get("ts") or ""),
                        source="system",
                        category=str(entry.get("category") or "system"),
                        level=str(entry.get("level") or "INFO").upper(),
                        action=str(entry.get("action") or "[SYSTEM]"),
                        actor_username=entry.get("actor_username"),
                        ip_address=entry.get("ip_address"),
                        summary=str(entry.get("summary") or ""),
                        details=entry.get("details") if isinstance(entry.get("details"), dict) else {},
                    )
                )

        if level and level.strip().lower() not in ("", "all"):
            lvl = level.strip().upper()
            items = [i for i in items if i.level.upper() == lvl]

        items.sort(key=lambda i: i.ts, reverse=True)
        sliced = items[:limit]
        return AdminLogsResponse(total=len(sliced), logs=sliced)

    async def get_ai_setup(self) -> AdminAiSetupResponse:
        await LLMCircuitBreaker.pull_shared_state()
        updated_by: Optional[str] = None
        updated_at: Optional[str] = None
        try:
            async with async_session_factory() as session:
                row = await AdminRepository(session).get_runtime_config(AI_SETUP_CONFIG_KEY)
                if row:
                    updated_by = row.updated_by
                    updated_at = row.updated_at.isoformat() if row.updated_at else None
        except Exception:
            pass

        s = get_settings()
        tiers_raw = LLMFactory.get_tier_configs(purpose="default")
        failover_tiers: List[FailoverTierOut] = []
        for t in tiers_raw:
            cb_info = LLMCircuitBreaker._tier_data.get(t["name"])
            failover_tiers.append(
                FailoverTierOut(
                    tier=int(t["tier"]),
                    name=str(t["name"]),
                    model=str(t["model"]),
                    base_url=str(t["base_url"]),
                    key_configured=bool((t.get("api_key") or "").strip()),
                    circuit_state=str(cb_info.get("state", "CLOSED")) if cb_info else "CLOSED",
                )
            )

        stats_raw, recent_raw = await read_ai_model_telemetry()
        return AdminAiSetupResponse(
            config=_current_ai_config_out(updated_by=updated_by, updated_at=updated_at),
            domain_resolution=_build_domain_resolutions(),
            failover_tiers=failover_tiers,
            gateways=_gateway_endpoints_snapshot(),
            model_usage_stats=[ModelUsageStatOut(**st) for st in stats_raw],
            recent_model_calls=[RecentModelCallOut(**rc) for rc in recent_raw],
        )

    async def update_ai_setup(
        self,
        *,
        current_admin: AuthAccount,
        payload: AdminAiSetupUpdateRequest,
        request: Optional[Request] = None,
    ) -> AdminAiSetupResponse:
        client_ip = _extract_ip(request)
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()
        changes = payload.model_dump(exclude_none=True)

        async with async_session_factory() as session:
            async with session.begin():
                repo = AdminRepository(session)
                existing_row = await repo.get_runtime_config(AI_SETUP_CONFIG_KEY)
                merged = dict(existing_row.config_json) if (existing_row and isinstance(existing_row.config_json, dict)) else {}
                for k, v in changes.items():
                    if isinstance(v, str) and v.strip():
                        merged[k] = v.strip()
                merged["updated_by"] = current_admin.username
                merged["updated_at"] = now_iso

                await repo.upsert_runtime_config(
                    config_key=AI_SETUP_CONFIG_KEY,
                    config_json=merged,
                    updated_by=current_admin.username,
                    updated_at=now_dt,
                )
                await repo.insert_audit_log(
                    category="admin",
                    action="admin.ai_setup.updated",
                    actor_username=current_admin.username,
                    target_identifier="ai_setup",
                    ip_address=client_ip,
                    status="ok",
                    detail_text=", ".join(f"{k}={v}" for k, v in changes.items()) or "no_changes",
                    detail_json=changes,
                )

        apply_ai_setup_overrides(merged)
        try:
            r = await get_redis_client()
            if r:
                await r.set(AI_SETUP_REDIS_KEY, json.dumps(merged))
        except Exception:
            pass

        log_activity(
            label="[ADMIN_ACTION]",
            summary="Super Admin updated AI Setup overrides",
            details={**changes, "ip": client_ip},
        )
        return await self.get_ai_setup()

    async def probe_gateway(self, gateway_name: str) -> AdminGatewayProbeResponse:
        s = get_settings()
        client = get_http_client()
        gw = gateway_name.strip().lower()
        base_url: Optional[str] = None
        api_key: Optional[str] = None

        if gw == "bifrost":
            base_url = (getattr(s, "BIFROST_BASE_URL", None) or "").strip().rstrip("/")
            api_key = (getattr(s, "BIFROST_API_KEY", None) or "").strip()
        elif gw == "9router":
            base_url = (getattr(s, "NINE_ROUTER_EFFECTIVE_URL", None) or "").strip().rstrip("/")
            api_key = (getattr(s, "NINE_ROUTER_EFFECTIVE_KEY", None) or "").strip()
        elif gw == "hermes":
            eps, _ = resolve_hermes_endpoints(s)
            if eps:
                base_url = eps[0].rsplit("/chat/completions", 1)[0].rstrip("/")
            elif getattr(s, "HERMES_BASE_URL", None):
                base_url = str(s.HERMES_BASE_URL).strip().rstrip("/")
            api_key = (getattr(s, "HERMES_API_KEY", None) or "").strip()

        if not base_url:
            return AdminGatewayProbeResponse(
                gateway=gw,
                reachable=False,
                latency_ms=0.0,
                detail=f"Gateway '{gw}' base URL is not configured.",
            )

        target_url = f"{base_url}/models"
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        t0 = time.perf_counter()
        try:
            resp = await client.get(target_url, headers=headers, timeout=6.0)
            lat = round((time.perf_counter() - t0) * 1000, 2)
            models_found: List[str] = []
            if resp.status_code == 200:
                try:
                    data = resp.json()
                    raw_models = data.get("data") if isinstance(data, dict) else None
                    if isinstance(raw_models, list):
                        models_found = [str(m["id"]) for m in raw_models if isinstance(m, dict) and m.get("id")][:50]
                except Exception:
                    pass
            return AdminGatewayProbeResponse(
                gateway=gw,
                reachable=resp.status_code < 500,
                http_status=resp.status_code,
                latency_ms=lat,
                models_found=models_found,
                detail=f"HTTP {resp.status_code} ({len(models_found)} models listed)" if resp.status_code == 200 else f"HTTP {resp.status_code}",
            )
        except Exception as exc:
            lat = round((time.perf_counter() - t0) * 1000, 2)
            return AdminGatewayProbeResponse(
                gateway=gw,
                reachable=False,
                latency_ms=lat,
                detail=f"Unreachable: {type(exc).__name__}",
            )

    async def discover_all_gateway_models(self) -> List[DiscoveredGatewayModelsOut]:
        results: List[DiscoveredGatewayModelsOut] = []
        for gw in ("bifrost", "9router", "hermes"):
            probe = await self.probe_gateway(gw)
            results.append(
                DiscoveredGatewayModelsOut(
                    gateway=gw,
                    status="ok" if probe.reachable and probe.http_status == 200 else "error",
                    models=probe.models_found,
                    error=None if (probe.reachable and probe.http_status == 200) else probe.detail,
                )
            )
        return results

    async def reset_circuit_breakers(self, *, current_admin: AuthAccount, request: Optional[Request] = None) -> Dict[str, Any]:
        await LLMCircuitBreaker.reset_all_shared()
        client_ip = _extract_ip(request)
        async with async_session_factory() as session:
            async with session.begin():
                await AdminRepository(session).insert_audit_log(
                    category="admin",
                    action="admin.ai_setup.circuit_reset",
                    actor_username=current_admin.username,
                    target_identifier="llm_circuit_breaker",
                    ip_address=client_ip,
                    status="ok",
                    detail_text="All LLM circuit breakers cleared to CLOSED",
                )
        log_activity(label="[ADMIN_ACTION]", summary="LLM Circuit Breakers reset to CLOSED", details={"ip": client_ip})
        return {"status": "ok", "message": "Seluruh LLM circuit breaker telah di-reset ke status CLOSED."}

    async def get_sector_recaps(
        self,
        *,
        sector: str = "all",
        year: str = "all",
        limit: int = 40,
    ) -> Dict[str, Any]:
        from app.services.sector_recap_service import SectorRecapService
        return await SectorRecapService.list_recaps_for_admin(sector=sector, year=year, limit=limit)

    async def sync_sector_recaps(
        self,
        *,
        current_admin: AuthAccount,
        request: Optional[Request] = None,
    ) -> Dict[str, Any]:
        from app.services.sector_recap_service import SectorRecapService
        res = await SectorRecapService.build_and_sync_to_qdrant(backfill_years=True)
        client_ip = _extract_ip(request)
        async with async_session_factory() as session:
            async with session.begin():
                await AdminRepository(session).insert_audit_log(
                    category="admin",
                    action="admin.sector_recaps.sync",
                    actor_username=current_admin.username,
                    target_identifier="qdrant_sector_recap",
                    ip_address=client_ip,
                    status="ok",
                    detail_text=f"Synced {res.get('total_recap_docs', 0)} docs to Qdrant ({res.get('qdrant_upserted', 0)} points)",
                )
        return res
