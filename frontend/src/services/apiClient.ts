// apiClient.ts — Centralized HTTP Client for FastAPI Backend (Port 8045 in Docker / 8002 local)

export const API_BASE_URL =
  (typeof import.meta !== "undefined" && import.meta.env && import.meta.env.VITE_API_URL) ||
  (typeof window !== "undefined"
    ? (window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1"
        ? (window.location.port === "8045" ? "" : "http://127.0.0.1:8045")
        : "")
    : "http://127.0.0.1:8045");

export function resolveApiUrl(path: string): string {
  if (!path.startsWith("/")) path = `/${path}`;
  return API_BASE_URL ? `${API_BASE_URL}${path}` : path;
}

interface SyncCacheEntry<T> {
  data: T;
  cachedAt: number;
}

const SYNC_CACHE_PREFIX = "idx_swr:";
const memoryCache = new Map<string, SyncCacheEntry<any>>();
const inFlightGets = new Map<string, Promise<any>>();

/**
 * Synchronously reads cached API payload from L1 memory or localStorage (<1ms).
 * Only stores real backend responses previously fetched (never synthetic fallbacks).
 */
export function getSyncCache<T>(endpoint: string, maxAgeMs: number = 30 * 60 * 1000): T | null {
  const key = resolveApiUrl(endpoint);
  const now = Date.now();

  const mem = memoryCache.get(key);
  if (mem) {
    if (now - mem.cachedAt <= maxAgeMs) {
      return mem.data as T;
    }
    memoryCache.delete(key);
  }

  if (typeof window === "undefined" || !window.localStorage) {
    return null;
  }

  try {
    const raw = window.localStorage.getItem(`${SYNC_CACHE_PREFIX}${key}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as SyncCacheEntry<T>;
    if (!parsed || typeof parsed.cachedAt !== "number" || parsed.data === undefined) {
      return null;
    }
    if (now - parsed.cachedAt <= maxAgeMs) {
      memoryCache.set(key, parsed);
      return parsed.data;
    }
    window.localStorage.removeItem(`${SYNC_CACHE_PREFIX}${key}`);
  } catch {
    // Ignore malformed JSON or storage access errors
  }
  return null;
}

/**
 * Persists a real backend response into L1 memory and localStorage for instant subsequent renders.
 */
export function setSyncCache<T>(endpoint: string, data: T): void {
  const key = resolveApiUrl(endpoint);
  const entry: SyncCacheEntry<T> = { data, cachedAt: Date.now() };
  memoryCache.set(key, entry);

  if (typeof window === "undefined" || !window.localStorage) {
    return;
  }

  try {
    window.localStorage.setItem(`${SYNC_CACHE_PREFIX}${key}`, JSON.stringify(entry));
  } catch {
    // Evict expired or oldest SWR entries on quota pressure without blocking execution
    try {
      const swrKeys: string[] = [];
      for (let i = 0; i < window.localStorage.length; i++) {
        const k = window.localStorage.key(i);
        if (k && k.startsWith(SYNC_CACHE_PREFIX)) swrKeys.push(k);
      }
      if (swrKeys.length > 0) {
        window.localStorage.removeItem(swrKeys[0]);
        window.localStorage.setItem(`${SYNC_CACHE_PREFIX}${key}`, JSON.stringify(entry));
      }
    } catch {
      // Ignore unrecoverable storage quota errors
    }
  }
}

export interface SwrFetchOptions<T> {
  forceRefresh?: boolean;
  maxAgeMs?: number;
  minRevalidateIntervalMs?: number;
  onCached?: (data: T) => void;
}

/**
 * Stale-While-Revalidate HTTP GET client with synchronous L1 hit,
 * in-flight request deduplication, and background freshness revalidation.
 */
export async function apiFetchSWR<T>(
  endpoint: string,
  options?: SwrFetchOptions<T>
): Promise<T> {
  const forceRefresh = Boolean(options?.forceRefresh);
  const maxAgeMs = options?.maxAgeMs ?? 30 * 60 * 1000;
  const minRevalidateMs = options?.minRevalidateIntervalMs ?? 12_000;
  const resolvedUrl = resolveApiUrl(endpoint);

  if (!forceRefresh) {
    const cached = getSyncCache<T>(endpoint, maxAgeMs);
    if (cached !== null) {
      options?.onCached?.(cached);
      const mem = memoryCache.get(resolvedUrl);
      if (mem && Date.now() - mem.cachedAt < minRevalidateMs) {
        return cached;
      }
    }
  }

  const existing = !forceRefresh ? inFlightGets.get(resolvedUrl) : undefined;
  if (existing) {
    return existing as Promise<T>;
  }

  const requestPromise = apiFetch<T>(endpoint)
    .then((fresh) => {
      if (fresh !== null && fresh !== undefined) {
        setSyncCache(endpoint, fresh);
      }
      return fresh;
    })
    .finally(() => {
      inFlightGets.delete(resolvedUrl);
    });

  if (!forceRefresh) {
    inFlightGets.set(resolvedUrl, requestPromise);
  }
  return requestPromise;
}

export const AUTH_TOKEN_STORAGE_KEY = "ternak_auth_token";

export function getStoredAuthToken(): string | null {
  if (typeof window === "undefined" || !window.localStorage) return null;
  try {
    return window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredAuthToken(token: string | null): void {
  if (typeof window === "undefined" || !window.localStorage) return;
  try {
    if (token && token.trim()) {
      window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, token.trim());
    } else {
      window.localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage quota errors
  }
}

export async function apiFetch<T>(
  endpoint: string,
  options?: RequestInit
): Promise<T> {
  const url = resolveApiUrl(endpoint);
  const token = getStoredAuthToken();
  const defaultHeaders: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };

  try {
    const res = await fetch(url, {
      credentials: "include",
      ...options,
      headers: {
        ...defaultHeaders,
        ...(options?.headers as Record<string, string> | undefined),
      },
    });

    if (!res.ok) {
      const errBody = await res.text();
      let detail = errBody;
      try {
        const parsed = JSON.parse(errBody);
        if (parsed?.detail) {
          detail = typeof parsed.detail === "string" ? parsed.detail : JSON.stringify(parsed.detail);
        }
      } catch {
        // Keep raw body text
      }
      const err = new Error(detail || `API Error ${res.status}`) as Error & { status?: number };
      err.status = res.status;
      throw err;
    }

    return (await res.json()) as T;
  } catch (error: any) {
    if (error?.name === "TypeError" && (error?.message === "Failed to fetch" || error?.message?.includes("fetch"))) {
      console.warn(`[API Client] Backend belum aktif atau sedang booting pada ${url}.`);
    } else if (typeof error?.status === "number" && error.status >= 400 && error.status < 500) {
      // Expected 4xx validation / credential rejection surfaced cleanly via UI alerts
    } else {
      console.error(`Fetch failed on ${url}:`, error);
    }
    throw error;
  }
}

