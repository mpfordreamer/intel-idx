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

export async function apiFetch<T>(
  endpoint: string,
  options?: RequestInit
): Promise<T> {
  const url = resolveApiUrl(endpoint);
  const defaultHeaders = {
    "Content-Type": "application/json",
    Accept: "application/json",
  };

  try {
    const res = await fetch(url, {
      ...options,
      headers: {
        ...defaultHeaders,
        ...options?.headers,
      },
    });

    if (!res.ok) {
      const errBody = await res.text();
      throw new Error(`API Error ${res.status}: ${errBody}`);
    }

    return (await res.json()) as T;
  } catch (error: any) {
    if (error?.name === "TypeError" && (error?.message === "Failed to fetch" || error?.message?.includes("fetch"))) {
      console.warn(`[API Client] Backend belum aktif atau sedang booting pada ${url}.`);
    } else {
      console.error(`Fetch failed on ${url}:`, error);
    }
    throw error;
  }
}

