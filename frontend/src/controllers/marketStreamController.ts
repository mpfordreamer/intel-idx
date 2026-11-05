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
      window.location.port === "3000" || window.location.port === "5173"
        ? "8045"
        : (window.location.port || "8045");
    const wsUrl =
      (typeof import.meta !== "undefined" && import.meta.env && import.meta.env.VITE_WS_URL) ||
      `${protocol}//${host}:${targetPort}/ws/market-stream`;

    try {
      ws = new WebSocket(wsUrl);

      ws.onopen = () => {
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
        if (pingInterval) clearInterval(pingInterval);
        if (reconnectTimeout) clearTimeout(reconnectTimeout);
        reconnectTimeout = setTimeout(connect, 3000);
      };

      ws.onerror = () => {
        try {
          ws?.close();
        } catch (_) {}
      };
    } catch (_) {
      if (reconnectTimeout) clearTimeout(reconnectTimeout);
      reconnectTimeout = setTimeout(connect, 5000);
    }
  }

  connect();

  return () => {
    if (pingInterval) clearInterval(pingInterval);
    if (reconnectTimeout) clearTimeout(reconnectTimeout);
    if (ws) {
      ws.onclose = null;
      ws.onerror = null;
      ws.close();
      ws = null;
    }
    isConnected.set(false);
  };
}

