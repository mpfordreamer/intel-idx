/**
 * clientCacheDB.ts — Enterprise Frontend ACID-Compliant IndexedDB Cache Client (MVC Model).
 * Implements 5 isolated Object Stores with strict ACID transaction guarantees:
 * 1. db_btc: Bitcoin live ticks & multi-timeframe series
 * 2. db_ihsg: IHSG Composite live ticks & multi-timeframe series
 * 3. db_snp500: S&P 500 live ticks & multi-timeframe series
 * 4. db_xau: Spot Gold live ticks & multi-timeframe series
 * 5. db_stocks: Individual equities with Daily Fundamental Sync (24-hour calendar TTL)
 *
 * ACID Compliance:
 * - Atomicity: Operations execute in discrete transactions; abort() triggered upon failure.
 * - Consistency: Object stores enforce keyPath constraints & schema contracts.
 * - Isolation: Native browser snapshot-isolation per transaction.
 * - Durability: Write promises resolve strictly upon transaction 'oncomplete'.
 */

import type { CandleDataPoint, ChartVolumePoint, ChartMarket, MarketDataAvailability, VolumeKind } from "./stockGrid.types";
import { getChartVolumeSeries } from '../utils/marketPanels';

export type AssetCategory = "BTC" | "IHSG" | "SPX" | "XAU";

export interface CachedQuoteItem {
  id: string; // "live"
  ticker: string;
  name: string;
  market: string;
  price: number;
  change_pct: number;
  change_value?: number;
  currency: string;
  high_24h?: number;
  low_24h?: number;
  volume_24h?: string;
  sparkline_point?: number;
  timestamp: number;
}

export interface CachedChartSeries {
  id: string; // "1D" | "1W" | "1M" | "1Y"
  ticker: string;
  timeframe: string;
  points: number[];
  timestamps: number[];
  candles?: CandleDataPoint[];
  volume_points?: ChartVolumePoint[];
  current_price: number | null;
  min_val: number | null;
  max_val: number | null;
  currency: string;
  source: string;
  status: string;
  market?: ChartMarket;
  availability?: MarketDataAvailability;
  reason?: string | null;
  as_of?: number | null;
  volume_kind?: VolumeKind;
  volume_unit?: string | null;
  volume_source?: string | null;
  volume_reason?: string | null;
  aggregated_for_display?: boolean;
  cached_at: number;
}

export interface CachedStockFundamental {
  ticker: string;
  data: any;
  cached_date: string; // "YYYY-MM-DD"
  cached_at: number;
}

const DB_NAME = "IDXIntelClientDB";
const DB_VERSION = 3;

const STORE_MAP: Record<AssetCategory, string> = {
  BTC: "db_btc",
  IHSG: "db_ihsg",
  SPX: "db_snp500",
  XAU: "db_xau",
};

export const NAVBAR_STORE_MAP: Record<string, string> = {
  idx: "store_idx",
  us: "store_us",
  btc: "store_btc",
  xau: "store_xau",
  congress: "store_congress",
  news: "store_news",
};

function getTodayString(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

let dbInstance: IDBDatabase | null = null;

export async function openClientDB(): Promise<IDBDatabase> {
  if (dbInstance) return dbInstance;
  if (typeof window === "undefined" || !window.indexedDB) {
    throw new Error("IndexedDB is not supported in this runtime environment.");
  }

  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);

    request.onupgradeneeded = (event) => {
      const db = (event.target as IDBOpenDBRequest).result;

      // 4 Separate Asset Stores
      if (!db.objectStoreNames.contains("db_btc")) {
        db.createObjectStore("db_btc", { keyPath: "id" });
      }
      if (!db.objectStoreNames.contains("db_ihsg")) {
        db.createObjectStore("db_ihsg", { keyPath: "id" });
      }
      if (!db.objectStoreNames.contains("db_snp500")) {
        db.createObjectStore("db_snp500", { keyPath: "id" });
      }
      if (!db.objectStoreNames.contains("db_xau")) {
        db.createObjectStore("db_xau", { keyPath: "id" });
      }

      // Individual Equities Store with Daily Update Policy
      if (!db.objectStoreNames.contains("db_stocks")) {
        db.createObjectStore("db_stocks", { keyPath: "ticker" });
      }

      // Standardized Navbar Context Stores
      const navbarStores = ["store_idx", "store_us", "store_btc", "store_xau", "store_congress", "store_news"];
      for (const ns of navbarStores) {
        if (!db.objectStoreNames.contains(ns)) {
          db.createObjectStore(ns, { keyPath: "key" });
        }
      }
    };

    request.onsuccess = () => {
      dbInstance = request.result;
      resolve(dbInstance);
    };

    request.onerror = () => {
      reject(request.error);
    };
  });
}

/**
 * ACID Transaction Helper for Writes
 */
async function executeWriteTransaction(
  storeName: string,
  operation: (store: IDBObjectStore) => void
): Promise<void> {
  const db = await openClientDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction([storeName], "readwrite");
    tx.oncomplete = () => resolve();
    tx.onerror = () => {
      try {
        tx.abort();
      } catch (_) {}
      reject(tx.error);
    };
    tx.onabort = () => reject(new Error("Transaction aborted"));

    const store = tx.objectStore(storeName);
    operation(store);
  });
}

/**
 * ACID Transaction Helper for Reads
 */
async function executeReadTransaction<T>(
  storeName: string,
  operation: (store: IDBObjectStore) => IDBRequest
): Promise<T | null> {
  const db = await openClientDB();
  return new Promise((resolve) => {
    const tx = db.transaction([storeName], "readonly");
    const store = tx.objectStore(storeName);
    const req = operation(store);
    req.onsuccess = () => resolve(req.result || null);
    req.onerror = () => resolve(null);
  });
}

/**
 * Saves live tick into dedicated asset store (db_btc / db_ihsg / db_snp500 / db_xau) with ACID guarantees.
 */
export async function saveAssetLiveQuote(
  asset: AssetCategory,
  quote: Omit<CachedQuoteItem, "id">
): Promise<void> {
  try {
    const storeName = STORE_MAP[asset];
    if (!storeName) return;

    await executeWriteTransaction(storeName, (store) => {
      store.put({ ...quote, id: "live" });
    });
  } catch (err) {
    // Non-blocking fallback
  }
}

/**
 * Retrieves live tick from dedicated asset store.
 */
export async function getAssetLiveQuote(asset: AssetCategory): Promise<CachedQuoteItem | null> {
  try {
    const storeName = STORE_MAP[asset];
    if (!storeName) return null;

    return await executeReadTransaction<CachedQuoteItem>(storeName, (store) => store.get("live"));
  } catch {
    return null;
  }
}

/**
 * Saves multi-timeframe chart series into dedicated asset store with ACID guarantees.
 */
export async function saveAssetTimeframeChart(
  asset: AssetCategory,
  timeframe: string,
  chartData: any
): Promise<void> {
  try {
    const storeName = STORE_MAP[asset];
    if (!storeName) return;

    const points: number[] = chartData?.points;
    const timestamps: number[] = chartData?.timestamps;
    const source = typeof chartData?.source === 'string' ? chartData.source : '';
    if (
      !Array.isArray(points) || points.length === 0 ||
      !Array.isArray(timestamps) || timestamps.length !== points.length ||
      points.some((p) => !Number.isFinite(p)) ||
      timestamps.some((ts) => !Number.isFinite(ts) || ts <= 0) ||
      !source || source.startsWith('postgresql_ssot_') ||
      chartData.availability === 'unavailable'
    ) return;

    const item: CachedChartSeries = {
      id: timeframe.toUpperCase(),
      ticker: asset,
      timeframe: chartData.timeframe ?? timeframe.toUpperCase(),
      points: [...points],
      timestamps: [...timestamps],
      candles: Array.isArray(chartData.candles) ? chartData.candles : [],
      volume_points: getChartVolumeSeries(chartData),
      current_price: Number.isFinite(chartData.current_price) ? chartData.current_price : points[points.length - 1],
      min_val: Number.isFinite(chartData.min_val) ? chartData.min_val : Math.min(...points),
      max_val: Number.isFinite(chartData.max_val) ? chartData.max_val : Math.max(...points),
      currency: chartData.currency ?? (asset === 'IHSG' ? 'IDR' : 'USD'),
      source,
      status: chartData.status ?? 'success',
      market: chartData.market,
      availability: chartData.availability,
      reason: chartData.reason,
      as_of: chartData.as_of ?? null,
      volume_kind: chartData.volume_kind,
      volume_unit: chartData.volume_unit ?? null,
      volume_source: chartData.volume_source ?? null,
      volume_reason: chartData.volume_reason ?? null,
      aggregated_for_display: chartData.aggregated_for_display,
      cached_at: Date.now(),
    };

    await executeWriteTransaction(storeName, (store) => {
      store.put(item);
    });
  } catch {
    // Non-blocking
  }
}

/**
 * Retrieves multi-timeframe chart series from dedicated asset store.
 */
export async function getAssetTimeframeChart(
  asset: AssetCategory,
  timeframe: string
): Promise<CachedChartSeries | null> {
  try {
    const storeName = STORE_MAP[asset];
    if (!storeName) return null;

    return await executeReadTransaction<CachedChartSeries>(storeName, (store) =>
      store.get(timeframe.toUpperCase())
    );
  } catch {
    return null;
  }
}

/**
 * Saves individual stock metrics with Daily Sync date tag and ACID guarantees.
 */
export async function saveStockFundamentals(ticker: string, data: any): Promise<void> {
  try {
    const item: CachedStockFundamental = {
      ticker: ticker.toUpperCase(),
      data,
      cached_date: getTodayString(),
      cached_at: Date.now(),
    };

    await executeWriteTransaction("db_stocks", (store) => {
      store.put(item);
    });
  } catch {
    // Non-blocking
  }
}

/**
 * Retrieves stock fundamentals and checks if stale (daily calendar expiration).
 */
export async function getStockFundamentals(
  ticker: string
): Promise<{ data: any; isStale: boolean } | null> {
  try {
    const item = await executeReadTransaction<CachedStockFundamental>("db_stocks", (store) =>
      store.get(ticker.toUpperCase())
    );
    if (!item) return null;

    const today = getTodayString();
    const isStale = item.cached_date !== today;
    return { data: item.data, isStale };
  } catch {
    return null;
  }
}

/**
 * Purges all cached client records across all 5 stores.
 */
export async function clearClientDBCache(): Promise<void> {
  try {
    const db = await openClientDB();
    const stores = ["db_btc", "db_ihsg", "db_snp500", "db_xau", "db_stocks"];
    for (const s of stores) {
      if (db.objectStoreNames.contains(s)) {
        await executeWriteTransaction(s, (store) => store.clear());
      }
    }
  } catch {
    // Non-blocking
  }
}

export async function saveNavbarCategoryCache(
  category: string,
  key: string,
  data: any,
  ttlMs: number = 300000
): Promise<void> {
  const storeName = NAVBAR_STORE_MAP[category.toLowerCase()] || "store_news";
  try {
    const item = {
      key,
      data,
      expires_at: Date.now() + ttlMs,
      cached_at: Date.now(),
    };
    await executeWriteTransaction(storeName, (store) => {
      store.put(item);
    });
  } catch {
    // Non-blocking
  }
}

export async function getNavbarCategoryCache<T = any>(
  category: string,
  key: string
): Promise<{ data: T; isExpired: boolean } | null> {
  const storeName = NAVBAR_STORE_MAP[category.toLowerCase()] || "store_news";
  try {
    const item = await executeReadTransaction<{
      key: string;
      data: T;
      expires_at: number;
      cached_at: number;
    }>(storeName, (store) => store.get(key));

    if (!item) return null;
    const isExpired = Date.now() > item.expires_at;
    return { data: item.data, isExpired };
  } catch {
    return null;
  }
}

export const clientCacheDB = {
  open: openClientDB,
  saveAssetLiveQuote,
  getAssetLiveQuote,
  saveAssetTimeframeChart,
  getAssetTimeframeChart,
  saveStockFundamentals,
  getStockFundamentals,
  saveNavbarCategoryCache,
  getNavbarCategoryCache,
  clearClientDBCache,
};


