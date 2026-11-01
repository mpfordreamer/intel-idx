// apiClient.ts — Centralized HTTP Client for FastAPI Backend (Port 8045 in Docker / 8002 local)

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ||
  (typeof window !== "undefined"
    ? (window.location.port === "3000" ? "http://127.0.0.1:8045" : "")
    : "http://127.0.0.1:8045");

export async function apiFetch<T>(
  endpoint: string,
  options?: RequestInit
): Promise<T> {
  const url = `${API_BASE_URL}${endpoint}`;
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
  } catch (error) {
    console.error(`Fetch failed on ${url}:`, error);
    throw error;
  }
}

