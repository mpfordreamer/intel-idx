// adminService.ts - Typed API client for Super Admin Dashboard Terminal (/api/v1/admin/*)

import { apiFetch } from "./apiClient";

export interface AdminUserCounts {
  total: number;
  active: number;
  verified: number;
  admins: number;
}

export interface AdminOverviewResponse {
  status: string;
  super_admin_username: string;
  environment: string;
  postgres_ok: boolean;
  redis_ok: boolean;
  users: AdminUserCounts;
  audit_events_24h: number;
  system_logs_cached: number;
  tracked_active_users: number;
  default_analysis_engine: string;
  ai_router_mode: string;
  active_models: Record<string, string>;
}

export interface AdminUserRecord {
  id: number;
  username: string;
  email: string | null;
  full_name: string;
  role: "member" | "pro" | "admin" | string;
  role_badge: string;
  is_active: boolean;
  email_verified: boolean;
  last_login_at: string | null;
  created_at: string | null;
  last_seen_at: string | null;
  last_ip: string | null;
  last_endpoint: string | null;
  request_count: number;
  ai_chat_count: number;
}

export interface AdminUsersListResponse {
  status: string;
  counts: AdminUserCounts;
  users: AdminUserRecord[];
}

export interface AdminUserTimelineItem {
  ts: string;
  source: string;
  action: string;
  status: string;
  ip_address: string | null;
  path: string | null;
  latency_ms: number | null;
  model_used: string | null;
  detail: string | null;
}

export interface AdminUserActivityResponse {
  status: string;
  user: AdminUserRecord;
  timeline: AdminUserTimelineItem[];
}

export interface AdminLogEntry {
  id: string;
  ts: string;
  source: "audit" | "system";
  category: string;
  level: string;
  action: string;
  actor_username: string | null;
  target_identifier: string | null;
  ip_address: string | null;
  summary: string;
  details: Record<string, unknown>;
}

export interface AdminLogsResponse {
  status: string;
  total: number;
  logs: AdminLogEntry[];
}

export interface DomainRouterModel {
  domain: string;
  configured_mode: string;
  resolved_router: string;
  active_model: string;
  gateway_url: string | null;
}

export interface FailoverTier {
  tier: number;
  name: string;
  model: string;
  base_url: string;
  key_configured: boolean;
  circuit_state: string;
}

export interface GatewayStatus {
  gateway: string;
  label: string;
  base_url: string | null;
  active_model: string;
  key_status: string;
  configured: boolean;
  circuit_state: string;
}

export interface ModelUsageStat {
  router: string;
  model: string;
  calls: number;
  success_calls: number;
  failed_calls: number;
  avg_latency_ms: number;
  last_used_at: string | null;
}

export interface RecentModelCall {
  ts: string;
  domain: string;
  router: string;
  configured_model: string;
  actual_model: string;
  success: boolean;
  latency_ms: number;
  username: string | null;
}

export interface DiscoveredGatewayModels {
  gateway: string;
  status: string;
  models: string[];
  error: string | null;
}

export interface AdminAiSetupConfig {
  default_analysis_engine: string;
  ai_router_mode: string;
  xau_ai_router_mode: string;
  ihsg_ai_router_mode: string;
  stocks_ai_router_mode: string;
  broadcast_ai_router_mode: string;
  hermes_deep_router_mode: string;
  llm_model_name: string;
  nine_router_model: string;
  hermes_model: string;
  updated_by: string | null;
  updated_at: string | null;
}

export interface AdminAiSetupResponse {
  status: string;
  config: AdminAiSetupConfig;
  domain_resolution: DomainRouterModel[];
  failover_tiers: FailoverTier[];
  gateways: GatewayStatus[];
  model_usage_stats: ModelUsageStat[];
  recent_model_calls: RecentModelCall[];
}

export interface AdminGatewayProbeResponse {
  status: string;
  gateway: string;
  reachable: boolean;
  http_status: number | null;
  latency_ms: number;
  models_found: string[];
  detail: string;
}

export async function fetchAdminOverview(): Promise<AdminOverviewResponse> {
  return apiFetch<AdminOverviewResponse>("/api/v1/admin/overview");
}

export async function fetchAdminUsers(params: {
  search?: string;
  role?: string;
  status?: string;
}): Promise<AdminUsersListResponse> {
  const qs = new URLSearchParams();
  if (params.search?.trim()) qs.set("search", params.search.trim());
  if (params.role && params.role !== "all") qs.set("role", params.role);
  if (params.status && params.status !== "all") qs.set("status", params.status);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch<AdminUsersListResponse>(`/api/v1/admin/users${query}`);
}

export async function updateAdminUser(
  accountId: number,
  payload: { role?: string; is_active?: boolean; email_verified?: boolean }
): Promise<AdminUserRecord> {
  return apiFetch<AdminUserRecord>(`/api/v1/admin/users/${accountId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteAdminUser(accountId: number): Promise<{ status: string; account_id: number; username: string }> {
  return apiFetch(`/api/v1/admin/users/${accountId}`, { method: "DELETE" });
}

export async function fetchAdminUserActivity(accountId: number): Promise<AdminUserActivityResponse> {
  return apiFetch<AdminUserActivityResponse>(`/api/v1/admin/users/${accountId}/activity`);
}

export async function fetchAdminLogs(params: {
  source?: string;
  actor?: string;
  level?: string;
  search?: string;
  limit?: number;
}): Promise<AdminLogsResponse> {
  const qs = new URLSearchParams();
  if (params.source && params.source !== "all") qs.set("source", params.source);
  if (params.actor?.trim()) qs.set("actor", params.actor.trim());
  if (params.level && params.level !== "all") qs.set("level", params.level);
  if (params.search?.trim()) qs.set("search", params.search.trim());
  if (params.limit) qs.set("limit", String(params.limit));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch<AdminLogsResponse>(`/api/v1/admin/logs${query}`);
}

export async function fetchAdminAiSetup(): Promise<AdminAiSetupResponse> {
  return apiFetch<AdminAiSetupResponse>("/api/v1/admin/ai-setup");
}

export async function updateAdminAiSetup(
  payload: Partial<AdminAiSetupConfig>
): Promise<AdminAiSetupResponse> {
  return apiFetch<AdminAiSetupResponse>("/api/v1/admin/ai-setup", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function discoverAdminAiModels(): Promise<DiscoveredGatewayModels[]> {
  return apiFetch<DiscoveredGatewayModels[]>("/api/v1/admin/ai-setup/models");
}

export async function probeAdminGateway(gateway: "bifrost" | "9router" | "hermes"): Promise<AdminGatewayProbeResponse> {
  return apiFetch<AdminGatewayProbeResponse>("/api/v1/admin/ai-setup/probe", {
    method: "POST",
    body: JSON.stringify({ gateway }),
  });
}

export async function resetAdminCircuitBreakers(): Promise<{ status: string; message: string }> {
  return apiFetch<{ status: string; message: string }>("/api/v1/admin/ai-setup/reset-circuit-breakers", {
    method: "POST",
  });
}

export interface AdminSectorRecapItem {
  sector: string;
  window: "1W" | "1M" | string;
  year: number;
  month: string;
  week: string;
  period_key: string;
  return_pct: number;
  close: number;
  decision_hint: string;
  source: string;
  summary: string;
  ai_statement?: string;
}

export interface AdminSectorRecapsResponse {
  status: string;
  updated_at: string | null;
  active_week_key: string | null;
  active_month_key: string | null;
  years_covered: number[];
  sectors: string[];
  total_recap_docs: number;
  qdrant_sector_recap_points: number;
  items: AdminSectorRecapItem[];
}

export async function fetchAdminSectorRecaps(params: {
  sector?: string;
  year?: string;
  limit?: number;
} = {}): Promise<AdminSectorRecapsResponse> {
  const qs = new URLSearchParams();
  if (params.sector && params.sector !== "all") qs.set("sector", params.sector);
  if (params.year && params.year !== "all") qs.set("year", params.year);
  if (params.limit) qs.set("limit", String(params.limit));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch<AdminSectorRecapsResponse>(`/api/v1/admin/sector-recaps${query}`);
}

export async function syncAdminSectorRecaps(): Promise<Record<string, unknown>> {
  return apiFetch<Record<string, unknown>>("/api/v1/admin/sector-recaps/sync", {
    method: "POST",
  });
}
