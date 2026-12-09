// authService.ts — Clean HTTP Service Layer for /api/v1/auth endpoints

import { apiFetch, setStoredAuthToken } from "./apiClient";

export type AuthRole = "member" | "pro" | "admin";
export type AuthLocale = "id" | "en";

export interface AuthAccount {
  id: number;
  username: string;
  email: string | null;
  phone_number: string | null;
  full_name: string;
  role: AuthRole | string;
  role_badge: string;
  is_active: boolean;
  email_verified?: boolean;
  last_login_at?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface AuthSessionResponse {
  status: string;
  token_type: string;
  access_token: string;
  expires_in: number;
  account: AuthAccount;
}

export interface RegisterResponse {
  status: string;
  requires_email_verification: boolean;
  email: string | null;
  message: string | null;
  token_type: string;
  access_token: string | null;
  expires_in: number;
  account: AuthAccount | null;
}

export interface ActionMessageResponse {
  status: string;
  message: string;
  valid?: boolean | null;
  cooldown_seconds?: number | null;
}

export interface AuthConfigResponse {
  turnstile_enabled: boolean;
  turnstile_site_key: string | null;
  registration_enabled: boolean;
  email_verification_enabled: boolean;
  smtp_configured: boolean;
  roles_available: string[];
}

export async function getAuthConfig(): Promise<AuthConfigResponse> {
  return apiFetch<AuthConfigResponse>("/api/v1/auth/config");
}

export async function loginAccount(payload: {
  identifier: string;
  password: string;
  turnstile_token?: string | null;
}): Promise<AuthSessionResponse> {
  const res = await apiFetch<AuthSessionResponse>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  setStoredAuthToken(res.access_token);
  return res;
}

export async function registerAccount(payload: {
  username: string;
  email: string;
  phone_number: string;
  full_name: string;
  password: string;
  turnstile_token?: string | null;
  locale?: AuthLocale;
}): Promise<RegisterResponse> {
  const res = await apiFetch<RegisterResponse>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  if (res.access_token) {
    setStoredAuthToken(res.access_token);
  }
  return res;
}

export async function verifyEmailToken(
  token: string,
  locale: AuthLocale = "id"
): Promise<AuthSessionResponse> {
  const res = await apiFetch<AuthSessionResponse>("/api/v1/auth/verify-email", {
    method: "POST",
    body: JSON.stringify({ token, locale }),
  });
  if (res.access_token) {
    setStoredAuthToken(res.access_token);
  }
  return res;
}

export async function resendVerificationEmail(payload: {
  identifier: string;
  turnstile_token?: string | null;
  locale?: AuthLocale;
}): Promise<ActionMessageResponse> {
  return apiFetch<ActionMessageResponse>("/api/v1/auth/resend-verification", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function requestPasswordReset(payload: {
  identifier: string;
  turnstile_token?: string | null;
  locale?: AuthLocale;
}): Promise<ActionMessageResponse> {
  return apiFetch<ActionMessageResponse>("/api/v1/auth/forgot-password", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function validateResetToken(
  token: string,
  locale: AuthLocale = "id"
): Promise<ActionMessageResponse> {
  const qs = new URLSearchParams({ token, locale }).toString();
  return apiFetch<ActionMessageResponse>(`/api/v1/auth/reset-password/validate?${qs}`);
}

export async function confirmPasswordReset(payload: {
  token: string;
  new_password: string;
  locale?: AuthLocale;
}): Promise<ActionMessageResponse> {
  return apiFetch<ActionMessageResponse>("/api/v1/auth/reset-password", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export interface OptionalAuthSessionResponse {
  authenticated: boolean;
  token_type: string;
  access_token: string | null;
  expires_in: number;
  account: AuthAccount | null;
}

export async function fetchOptionalSession(): Promise<OptionalAuthSessionResponse> {
  const res = await apiFetch<OptionalAuthSessionResponse>("/api/v1/auth/session");
  if (res.authenticated && res.access_token) {
    setStoredAuthToken(res.access_token);
  }
  return res;
}

export async function fetchCurrentSession(): Promise<AuthSessionResponse> {
  const res = await apiFetch<AuthSessionResponse>("/api/v1/auth/me");
  if (res.access_token) {
    setStoredAuthToken(res.access_token);
  }
  return res;
}

export async function updateProfileInfo(payload: {
  full_name?: string;
  email?: string | null;
  phone_number?: string | null;
}): Promise<{ status: string; account: AuthAccount }> {
  return apiFetch<{ status: string; account: AuthAccount }>("/api/v1/auth/me", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function changeAccountPassword(payload: {
  current_password: string;
  new_password: string;
}): Promise<AuthSessionResponse> {
  const res = await apiFetch<AuthSessionResponse>("/api/v1/auth/me/password", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
  if (res.access_token) {
    setStoredAuthToken(res.access_token);
  }
  return res;
}

export async function logoutAccount(): Promise<void> {
  try {
    await apiFetch<{ status: string }>("/api/v1/auth/logout", { method: "POST" });
  } finally {
    setStoredAuthToken(null);
  }
}
