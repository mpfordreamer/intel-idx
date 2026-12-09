// authController.ts — Reactive Svelte Store for Web Session, RBAC Roles & Route Protection

import { writable, get } from "svelte/store";
import {
  fetchOptionalSession,
  logoutAccount,
  type AuthAccount,
  type AuthSessionResponse,
} from "../services/authService";
import { getStoredAuthToken, setStoredAuthToken } from "../services/apiClient";

export interface AuthState {
  initialized: boolean;
  loading: boolean;
  authenticated: boolean;
  account: AuthAccount | null;
  accessToken: string | null;
}

const initialState: AuthState = {
  initialized: false,
  loading: false,
  authenticated: false,
  account: null,
  accessToken: null,
};

export const authState = writable<AuthState>(initialState);

let initPromise: Promise<void> | null = null;

export function applySession(res: AuthSessionResponse): void {
  setStoredAuthToken(res.access_token);
  authState.set({
    initialized: true,
    loading: false,
    authenticated: true,
    account: res.account,
    accessToken: res.access_token,
  });
}

export function applyAccountUpdate(account: AuthAccount): void {
  authState.update((s) => ({
    ...s,
    account,
  }));
}

export function clearSessionState(): void {
  setStoredAuthToken(null);
  authState.set({
    initialized: true,
    loading: false,
    authenticated: false,
    account: null,
    accessToken: null,
  });
}

export async function initAuthSession(): Promise<void> {
  if (typeof window === "undefined") return;
  if (get(authState).initialized) return;
  if (initPromise) return initPromise;

  initPromise = (async () => {
    const existingToken = getStoredAuthToken();
    if (!existingToken) {
      // Probe HttpOnly cookie quietly; 401 is expected for anonymous visitors
      authState.update((s) => ({ ...s, loading: true }));
    } else {
      authState.update((s) => ({ ...s, loading: true, accessToken: existingToken }));
    }

    try {
      const session = await fetchOptionalSession();
      if (session.authenticated && session.account && session.access_token) {
        applySession({
          status: "ok",
          token_type: session.token_type,
          access_token: session.access_token,
          expires_in: session.expires_in,
          account: session.account,
        });
      } else {
        clearSessionState();
      }
    } catch {
      clearSessionState();
    } finally {
      initPromise = null;
    }
  })();

  return initPromise;
}

export async function performLogout(): Promise<void> {
  try {
    await logoutAccount();
  } catch {
    // Clear local state regardless of network failure
  } finally {
    clearSessionState();
  }
}

export function getProtectedHref(targetPath: string, authenticated: boolean): string {
  if (authenticated) return targetPath;
  return `/login?next=${encodeURIComponent(targetPath)}`;
}

export const PROTECTED_ROUTE_PREFIXES = [
  "/market-system",
  "/stocks",
  "/gold-analysis",
  "/broker-analysis",
  "/news",
  "/account",
  "/admin",
];

export function isProtectedRoute(pathname: string): boolean {
  return PROTECTED_ROUTE_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
  );
}

const LAST_VISITED_STORAGE_KEY = "ternak_last_visited_path";
const IGNORED_BACK_PREFIXES = [
  "/account",
  "/admin",
  "/login",
  "/register",
  "/forgot-password",
  "/reset-password",
  "/verify-email",
];

export const lastVisitedPath = writable<string>("/market-system?market=home");

export function recordLastVisitedRoute(fullPath: string): void {
  if (!fullPath || !fullPath.startsWith("/") || fullPath.startsWith("//")) return;
  const pathname = fullPath.split("?")[0];
  if (IGNORED_BACK_PREFIXES.some((p) => pathname === p || pathname.startsWith(`${p}/`))) {
    return;
  }
  lastVisitedPath.set(fullPath);
  if (typeof window !== "undefined" && window.sessionStorage) {
    try {
      window.sessionStorage.setItem(LAST_VISITED_STORAGE_KEY, fullPath);
    } catch {
      // Ignore storage quota errors
    }
  }
}

export function getAccountBackTarget(): string {
  if (typeof window !== "undefined" && window.sessionStorage) {
    try {
      const saved = window.sessionStorage.getItem(LAST_VISITED_STORAGE_KEY);
      if (saved && saved.startsWith("/") && !saved.startsWith("//")) {
        return saved;
      }
    } catch {
      // Ignore storage access errors
    }
  }
  return get(lastVisitedPath) || "/market-system?market=home";
}
