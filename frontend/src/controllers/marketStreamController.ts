/**
 * marketStreamController.ts — Full-Duplex WebSocket Controller & Real-Time Tick Orchestrator (MVC Controller).
 * Manages reactive tick distribution and seamless hydration from ACID-compliant IndexedDB stores.
 */

import { writable } from 'svelte/store';
import {
  saveAssetLiveQuote,
  getAssetLiveQuote,
  type AssetCategory,
  type CachedQuoteItem,
} from '../models/clientCacheDB';

export const isConnected = writable<boolean>(false);
export const marketTicks = writable<Record<string, CachedQuoteItem>>({});

let ws: WebSocket | null = null;
let reconnectTimeout: ReturnType<typeof setTimeout> | null = null;
let pingInterval: ReturnType<typeof setInterval> | null = null;
let targetSubscriptions: string[] = ["BTC", "IHSG", "SPX", "XAU"];
let reconnectAttempts = 0;

function closeSocketSafely(socket: WebSocket | null): void {
  if (!socket) return;
  socket.onmessage = null;
  socket.onerror = null;
  socket.onclose = null;

  if (socket.readyState === WebSocket.OPEN) {
    try {
      socket.close();
    } catch (_) {}
  } else if (socket.readyState === WebSocket.CONNECTING) {
    // Wait until handshake finishes before closing to prevent Chrome premature close error
    socket.onopen = () => {
      try {
        socket.close();
      } catch (_) {}
    };
  }
}

/**
 * Hydrates reactive state from local IndexedDB stores for zero-latency initial paint.
 */
export async function hydrateFromIndexedDB(): Promise<void> {
  const initialMap: Record<string, CachedQuoteItem> = {};
  const coreAssets: AssetCategory[] = ["BTC", "IHSG", "SPX", "XAU"];

  for (const asset of coreAssets) {
    const cached = await getAssetLiveQuote(asset);
    if (cached) {
      initialMap[asset] = cached;
    }
  }

  if (Object.keys(initialMap).length > 0) {
    marketTicks.update((prev) => ({ ...initialMap, ...prev }));
  }
}

/**
 * Initializes the full-duplex WebSocket streaming pipeline.
 */
export function initMarketStream(assets?: string[]): () => void {
  if (typeof window === "undefined") return () => {};

  if (assets && assets.length > 0) {
    targetSubscriptions = Array.from(new Set([...targetSubscriptions, ...assets]));
  }

  // Hydrate from DB immediately
  hydrateFromIndexedDB();

  function connect() {
    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
      return;
    }

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const host = window.location.hostname || "localhost";
    const targetPort =
      window.location.port === "3000" || window.location.port === "3001" || window.location.port === "5173"
        ? "8045"
        : (window.location.port || "8045");
    const wsUrl =
      (typeof import.meta !== "undefined" && import.meta.env && import.meta.env.VITE_WS_URL) ||
      `${protocol}//${host}:${targetPort}/ws/market-stream`;

    try {
      ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        reconnectAttempts = 0;
        isConnected.set(true);
        ws?.send(
          JSON.stringify({
            action: "subscribe",
            assets: targetSubscriptions,
          })
        );

        if (pingInterval) clearInterval(pingInterval);
        pingInterval = setInterval(() => {
          if (ws?.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ action: "ping" }));
          }
        }, 15000);
      };

      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          if (payload.type === "tick") {
            const ticker = (payload.ticker || "").toUpperCase();
            const quoteItem: CachedQuoteItem = {
              id: "live",
              ticker: ticker,
              name: payload.name || ticker,
              market: payload.market || "ALL",
              price: payload.price,
              change_pct: payload.change_pct,
              change_value: payload.change_value,
              currency: payload.currency || "USD",
              high_24h: payload.high_24h,
              low_24h: payload.low_24h,
              volume_24h: payload.volume_24h,
              sparkline_point: payload.price,
              timestamp: payload.timestamp || Date.now(),
            };

            marketTicks.update((prev) => ({
              ...prev,
              [ticker]: quoteItem,
            }));

            // ACID write to isolated store
            if (["BTC", "IHSG", "SPX", "XAU"].includes(ticker)) {
              saveAssetLiveQuote(ticker as AssetCategory, quoteItem);
            }
          }
        } catch (_) {}
      };

      ws.onclose = () => {
        isConnected.set(false);
        ws = null;
        if (pingInterval) clearInterval(pingInterval);
        if (reconnectTimeout) clearTimeout(reconnectTimeout);

        const delayMs = Math.min(60000, 5000 * Math.pow(2, reconnectAttempts));
        reconnectAttempts += 1;
        reconnectTimeout = setTimeout(() => {
          if (typeof document === "undefined" || document.visibilityState === "visible") {
            connect();
          }
        }, delayMs);
      };

      ws.onerror = () => {
        if (ws && ws.readyState === WebSocket.OPEN) {
          try {
            ws.close();
          } catch (_) {}
        }
      };
    } catch (_) {
      if (reconnectTimeout) clearTimeout(reconnectTimeout);
      reconnectTimeout = setTimeout(connect, 10000);
    }
  }

  connect();

  return () => {
    if (pingInterval) clearInterval(pingInterval);
    if (reconnectTimeout) clearTimeout(reconnectTimeout);
    closeSocketSafely(ws);
    ws = null;
    isConnected.set(false);
  };
}

