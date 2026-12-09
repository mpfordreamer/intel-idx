"""Pydantic schemas for Super Admin Dashboard Terminal (/api/v1/admin/*)."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

RouterModeChoice = Literal["default", "bifrost", "hermes", "9router"]
AnalysisEngineChoice = Literal["hermes", "langgraph"]
UserRoleChoice = Literal["member", "pro", "admin"]


class AdminUserCountsOut(BaseModel):
    total: int = 0
    active: int = 0
    verified: int = 0
    admins: int = 0


class AdminOverviewResponse(BaseModel):
    status: str = "ok"
    super_admin_username: str
    environment: str
    postgres_ok: bool
    redis_ok: bool
    users: AdminUserCountsOut
    audit_events_24h: int = 0
    system_logs_cached: int = 0
    tracked_active_users: int = 0
    default_analysis_engine: str
    ai_router_mode: str
    active_models: Dict[str, str] = Field(default_factory=dict)


class AdminUserOut(BaseModel):
    id: int
    username: str
    email: Optional[str] = None
    full_name: str
    role: str
    role_badge: str
    is_active: bool
    email_verified: bool
    last_login_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    last_seen_at: Optional[str] = None
    last_ip: Optional[str] = None
    last_endpoint: Optional[str] = None
    request_count: int = 0
    ai_chat_count: int = 0


class AdminUsersListResponse(BaseModel):
    status: str = "ok"
    counts: AdminUserCountsOut
    users: List[AdminUserOut] = Field(default_factory=list)


class AdminUserUpdateRequest(BaseModel):
    role: Optional[UserRoleChoice] = None
    is_active: Optional[bool] = None
    email_verified: Optional[bool] = None


class AdminUserTimelineItem(BaseModel):
    ts: str
    source: str
    action: str
    status: str = "info"
    ip_address: Optional[str] = None
    path: Optional[str] = None
    latency_ms: Optional[float] = None
    model_used: Optional[str] = None
    detail: Optional[str] = None


class AdminUserActivityResponse(BaseModel):
    status: str = "ok"
    user: AdminUserOut
    timeline: List[AdminUserTimelineItem] = Field(default_factory=list)


class AdminLogEntryOut(BaseModel):
    id: str
    ts: str
    source: Literal["audit", "system"]
    category: str
    level: str
    action: str
    actor_username: Optional[str] = None
    target_identifier: Optional[str] = None
    ip_address: Optional[str] = None
    summary: str
    details: Dict[str, Any] = Field(default_factory=dict)


class AdminLogsResponse(BaseModel):
    status: str = "ok"
    total: int = 0
    logs: List[AdminLogEntryOut] = Field(default_factory=list)


class DomainRouterModelOut(BaseModel):
    domain: str
    configured_mode: str
    resolved_router: str
    active_model: str
    gateway_url: Optional[str] = None


class FailoverTierOut(BaseModel):
    tier: int
    name: str
    model: str
    base_url: str
    key_configured: bool
    circuit_state: str


class GatewayStatusOut(BaseModel):
    gateway: str
    label: str
    base_url: Optional[str] = None
    active_model: str
    key_status: str
    configured: bool
    circuit_state: str = "CLOSED"


class ModelUsageStatOut(BaseModel):
    router: str
    model: str
    calls: int = 0
    success_calls: int = 0
    failed_calls: int = 0
    avg_latency_ms: float = 0.0
    last_used_at: Optional[str] = None


class RecentModelCallOut(BaseModel):
    ts: str
    domain: str
    router: str
    configured_model: str
    actual_model: str
    success: bool
    latency_ms: float
    username: Optional[str] = None


class DiscoveredGatewayModelsOut(BaseModel):
    gateway: str
    status: str
    models: List[str] = Field(default_factory=list)
    error: Optional[str] = None


class AdminAiSetupConfigOut(BaseModel):
    default_analysis_engine: str
    ai_router_mode: str
    xau_ai_router_mode: str
    ihsg_ai_router_mode: str
    stocks_ai_router_mode: str
    broadcast_ai_router_mode: str
    hermes_deep_router_mode: str
    llm_model_name: str
    nine_router_model: str
    hermes_model: str
    updated_by: Optional[str] = None
    updated_at: Optional[str] = None


class AdminAiSetupResponse(BaseModel):
    status: str = "ok"
    config: AdminAiSetupConfigOut
    domain_resolution: List[DomainRouterModelOut] = Field(default_factory=list)
    failover_tiers: List[FailoverTierOut] = Field(default_factory=list)
    gateways: List[GatewayStatusOut] = Field(default_factory=list)
    model_usage_stats: List[ModelUsageStatOut] = Field(default_factory=list)
    recent_model_calls: List[RecentModelCallOut] = Field(default_factory=list)


class AdminAiSetupUpdateRequest(BaseModel):
    default_analysis_engine: Optional[AnalysisEngineChoice] = None
    ai_router_mode: Optional[RouterModeChoice] = None
    xau_ai_router_mode: Optional[RouterModeChoice] = None
    ihsg_ai_router_mode: Optional[RouterModeChoice] = None
    stocks_ai_router_mode: Optional[RouterModeChoice] = None
    broadcast_ai_router_mode: Optional[RouterModeChoice] = None
    hermes_deep_router_mode: Optional[RouterModeChoice] = None
    llm_model_name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    nine_router_model: Optional[str] = Field(default=None, min_length=1, max_length=160)
    hermes_model: Optional[str] = Field(default=None, min_length=1, max_length=160)


class AdminGatewayProbeRequest(BaseModel):
    gateway: Literal["bifrost", "9router", "hermes"]


class AdminGatewayProbeResponse(BaseModel):
    status: str = "ok"
    gateway: str
    reachable: bool
    http_status: Optional[int] = None
    latency_ms: float
    models_found: List[str] = Field(default_factory=list)
    detail: str
