// stockGridService.ts — Service Layer for Stocks Intelligence Grid & Multi-Asset Dashboard (MVC Service)

import { apiFetch, apiFetchSWR, setSyncCache } from "./apiClient";
import { getAssetTimeframeChart, saveAssetTimeframeChart, clientCacheDB } from "../models/clientCacheDB";
import { shouldPersistMarketPanel } from "../utils/marketPanels";
import type {
  StockBrowseResponse,
  MarketBarometerItem,
  CongressTradesResponse,
  StockQuoteProfileResponse,
  AutocompleteResponse,
  CommoditiesChartsResponse,
  BrokerAnalysisResponse,
  IndexOverviewResponse,
  ForexOverviewResponse,
  StockMoversResponse,
  ChartMarket,
  TimeframeChartResponse,
} from "../models/stockGrid.types";

const forensicMemoryCache = new Map<string, { data: any; expiresAt: number }>();
const forensicInFlight = new Map<string, Promise<any>>();
const chartInFlight = new Map<string, Promise<TimeframeChartResponse>>();

const PANEL_CACHE_MAX_AGE_MS = 24 * 60 * 60 * 1000;
const PANEL_MIN_REVALIDATE_MS = 60_000;

async function fetchOverviewPanel<T>(
  baseEndpoint: string,
  forceRefresh: boolean,
  onCached?: (data: T) => void,
  fallbackBaseEndpoint?: string,
): Promise<T> {
  const endpoint = forceRefresh ? `${baseEndpoint}?force_refresh=true` : baseEndpoint;
  let result: T;
  try {
    result = await apiFetchSWR<T>(endpoint, {
      forceRefresh,
      maxAgeMs: PANEL_CACHE_MAX_AGE_MS,
      minRevalidateIntervalMs: PANEL_MIN_REVALIDATE_MS,
      onCached,
    });
  } catch (err: unknown) {
    const isNotFound = err instanceof Error && /\b404\b|not found/i.test(err.message);
    if (isNotFound && fallbackBaseEndpoint) {
      const fbEndpoint = forceRefresh ? `${fallbackBaseEndpoint}?force_refresh=true` : fallbackBaseEndpoint;
      result = await apiFetchSWR<T>(fbEndpoint, {
        forceRefresh,
        maxAgeMs: PANEL_CACHE_MAX_AGE_MS,
        minRevalidateIntervalMs: PANEL_MIN_REVALIDATE_MS,
        onCached,
      });
    } else {
      throw err;
    }
  }
  if (shouldPersistMarketPanel(result)) {
    setSyncCache(baseEndpoint, result);
    void clientCacheDB.saveNavbarCategoryCache("news", baseEndpoint, result, PANEL_CACHE_MAX_AGE_MS);
  }
  return result;
}

export const stockGridService = {
  async getIndicesOverview(
    forceRefresh = false,
    onCached?: (data: IndexOverviewResponse) => void,
  ): Promise<IndexOverviewResponse> {
    return fetchOverviewPanel<IndexOverviewResponse>(
      "/api/v1/macro/indices",
      forceRefresh,
      onCached,
      "/api/v1/idx/indices",
    );
  },
  async getForexOverview(
    forceRefresh = false,
    onCached?: (data: ForexOverviewResponse) => void,
  ): Promise<ForexOverviewResponse> {
    return fetchOverviewPanel<ForexOverviewResponse>(
      "/api/v1/macro/forex",
      forceRefresh,
      onCached,
    );
  },
  async getMarketMovers(
    market: 'idx' | 'us' | 'all',
    forceRefresh = false,
    onCached?: (data: StockMoversResponse) => void,
  ): Promise<StockMoversResponse> {
    const baseEndpoint = market === 'all'
      ? '/api/v1/macro/commodities/movers'
      : `/api/v1/${market}/stocks/movers`;
    const response = await fetchOverviewPanel<StockMoversResponse>(
      baseEndpoint,
      forceRefresh,
      onCached,
    );
    if (response.market !== market) throw new Error('Market response does not match the requested universe.');
    return response;
  },
  /**
   * Browse multi-asset stocks grid feed (IDX, US S&P 500, Congress Trades, BTC, XAU)
   */
  async browseStocks(params?: {
    market?: string;
    q?: string;
    sector?: string;
    page?: number;
    limit?: number;
  }): Promise<StockBrowseResponse> {
    const sp = new URLSearchParams();
    if (params?.market) sp.append("market", params.market);
    if (params?.q) sp.append("q", params.q);
    if (params?.sector) sp.append("sector", params.sector);
    if (params?.page) sp.append("page", params.page.toString());
    if (params?.limit) sp.append("limit", params.limit.toString());

    return apiFetch<StockBrowseResponse>(`/api/v1/macro/stocks/browse?${sp.toString()}`);
  },

  /**
   * Stale-While-Revalidate: Retrieves cached stock grid results from clientCacheDB for instant 0ms render.
   */
  async getCachedStocks(
    market = "idx",
    page = 1,
    q = ""
  ): Promise<StockBrowseResponse | null> {
    const key = `grid_${market}_p${page}_q${q ? encodeURIComponent(q.trim()) : "all"}`;
    try {
      const cached = await clientCacheDB.getNavbarCategoryCache<StockBrowseResponse>(market, key);
      if (cached && !cached.isExpired && cached.data) {
        return cached.data;
      }
    } catch {
      // Non-blocking fallback
    }
    return null;
  },

  /**
   * Saves stock grid results to clientCacheDB for SWR replay (30m TTL).
   */
  async saveCachedStocks(
    market = "idx",
    page = 1,
    q = "",
    data: StockBrowseResponse
  ): Promise<void> {
    const key = `grid_${market}_p${page}_q${q ? encodeURIComponent(q.trim()) : "all"}`;
    try {
      await clientCacheDB.saveNavbarCategoryCache(market, key, data, 30 * 60 * 1000);
    } catch {
      // Non-blocking fallback
    }
  },

  /**
   * Autocomplete search across IDX and US stock universe
   */
  async suggestStocks(query: string, market: "idx" | "us" = "us"): Promise<AutocompleteResponse> {
    const clean = encodeURIComponent(query.trim());
    const endpoint = market === "idx" ? `/api/v1/idx/stocks/suggest?q=${clean}` : `/api/v1/us/stocks/suggest?q=${clean}`;
    try {
      return await apiFetch<AutocompleteResponse>(endpoint);
    } catch {
      return { status: "fallback", query, suggestions: [] };
    }
  },

  /**
   * Get US Congressional STOCK Act trade records for a specific ticker
   */
  async getCongressTrades(ticker: string): Promise<CongressTradesResponse> {
    const clean = ticker.toUpperCase().replace("$", "").trim();
    return apiFetch<CongressTradesResponse>(`/api/v1/us/stocks/${clean}/congress`);
  },

  /**
   * Get recent Congressional trades across all Senate & House members
   */
  async getRecentCongressTrades(limit = 15): Promise<CongressTradesResponse> {
    return apiFetch<CongressTradesResponse>(`/api/v1/us/congress/recent?limit=${limit}`);
  },

  /**
   * Get real-time US quote & fundamental metrics powered by Finnhub
   */
  async getQuoteAndMetrics(ticker: string): Promise<StockQuoteProfileResponse> {
    const clean = ticker.toUpperCase().replace("$", "").trim();
    return apiFetch<StockQuoteProfileResponse>(`/api/v1/us/quote/${clean}`);
  },

  /**
   * Retrieves comprehensive live fundamental intelligence from Yahoo Finance & TradingView
   * (PostgreSQL SSOT & Disk Cache) for an IDX or US issuer.
   */
  async getStockFundamental(ticker: string, market: string = "IDX"): Promise<any> {
    const clean = ticker.toUpperCase().replace("$", "").trim();
    const m = market.toUpperCase();
    if (clean === "BTC" || m === "BTC" || m === "CRYPTO") {
      return apiFetch<any>("/api/v1/btc/fundamental");
    }
    if (clean === "XAU" || m === "XAU" || m === "MACRO") {
      return apiFetch<any>("/api/v1/xau/fundamental");
    }
    const cat = m === "IDX" ? "idx" : "us";
    try {
      const cached = await clientCacheDB.getNavbarCategoryCache<any>(cat, `fund_${clean}`);
      if (cached && !cached.isExpired && cached.data) {
        return cached.data;
      }
    } catch {
      // Non-blocking cache fallback
    }
    const route = `/api/v1/${cat}/stocks/${clean}/fundamental`;
    try {
      const res = await apiFetch<any>(route);
      if (res) {
        await clientCacheDB.saveNavbarCategoryCache(cat, `fund_${clean}`, res, 86400000);
      }
      return res;
    } catch {
      return apiFetch<any>(`/api/v1/${cat}/fundamental/${clean}`);
    }
  },

  /**
   * Dual-engine forensics execution (Hermes Cognitive or LangGraph Quantitative)
   * Uses in-memory cache, IndexedDB (30m TTL), and in-flight deduplication for instant modal opens.
   */
  async getForensicDossier(
    ticker: string,
    market: "idx" | "us" = "us",
    engine: "hermes" | "langgraph" = "hermes",
    signal?: AbortSignal
  ): Promise<any> {
    const clean = ticker.toUpperCase().replace("$", "").trim();
    const cacheKey = `forensic_${market}_${clean}_${engine}`;
    const now = Date.now();
    const ttlMs = 30 * 60 * 1000;

    // 1. Synchronous in-memory cache check (0ms)
    const memHit = forensicMemoryCache.get(cacheKey);
    if (memHit && memHit.expiresAt > now) {
      return memHit.data;
    }

    // 2. IndexedDB persistent cache check
    try {
      const cached = await clientCacheDB.getNavbarCategoryCache<any>(market, cacheKey);
      if (cached && !cached.isExpired && cached.data) {
        forensicMemoryCache.set(cacheKey, { data: cached.data, expiresAt: now + ttlMs });
        return cached.data;
      }
    } catch {
      // Non-blocking IndexedDB fallback
    }

    // 3. In-flight promise deduplication
    const endpoint = `/api/v1/${market}/stocks/${clean}/forensics?engine=${engine}`;
    let pending = forensicInFlight.get(cacheKey);
    if (!pending) {
      pending = apiFetch<any>(endpoint, signal ? { signal } : {})
        .then((res) => {
          if (res && res.forensic_report) {
            forensicMemoryCache.set(cacheKey, { data: res, expiresAt: Date.now() + ttlMs });
            clientCacheDB.saveNavbarCategoryCache(market, cacheKey, res, ttlMs).catch(() => {});
          }
          return res;
        })
        .finally(() => {
          forensicInFlight.delete(cacheKey);
        });
      forensicInFlight.set(cacheKey, pending);
    }

    return pending;
  },

  /**
   * Generates or fetches the 4 major market barometer cards (IHSG, S&P 500, BTC, XAU)
   * with live prices directly from PostgreSQL `realtime_market_quotes` table.
   */
  async getMarketBarometer(): Promise<MarketBarometerItem[]> {
    try {
      const res = await apiFetch<any>("/api/v1/macro/barometer");
      if (res?.status === "success" && Array.isArray(res.barometer) && res.barometer.length > 0) {
        return res.barometer.map((b: any) => ({
          ticker: b.ticker,
          name: b.company_name || b.name,
          price: b.price,
          change_pct: b.change_24h_pct ?? b.change_pct,
          market: b.market,
          currency: b.currency,
          high_24h: b.high_24h || b.price * 1.01,
          low_24h: b.low_24h || b.price * 0.99,
          sparkline: (b.sparkline_points && b.sparkline_points.length > 0)
            ? b.sparkline_points
            : b.sparkline || [],
        }));
      }
    } catch (e) {
      console.warn("PostgreSQL /api/v1/macro/barometer fetch error:", e);
    }

    return [];
  },

  /**
   * Retrieves multi-timeframe chart series (1D, 1W, 1M, 1Y, 3Y, 5Y) with Two-Tier IndexedDB Cache.
   * Supports forceRefresh parameter and automatic flat/stuck point cache invalidation.
   */
  async getMultiTimeframeChart(
    ticker: string,
    timeframe: string = '1Y',
    forceRefresh: boolean = false,
    interval?: string,
    options?: { market?: ChartMarket; strictData?: boolean },
  ): Promise<TimeframeChartResponse> {
    const sym = ticker.toUpperCase();
    const tf = timeframe.toUpperCase();
    const effItv = interval?.trim() || '';
    const strict = Boolean(options?.strictData);
    const cacheKey = `${tf}_${effItv}_${options?.market || 'auto'}_${strict ? 'real-v2' : 'legacy'}`;
    const asset = ['BTC', 'IHSG', 'SPX', 'XAU'].includes(sym) ? sym as 'BTC' | 'IHSG' | 'SPX' | 'XAU' : null;
    const genuine = (data: Partial<TimeframeChartResponse> | null): boolean => Boolean(
      data?.source && !['postgresql_ssot_baseline', 'postgresql_ssot_fallback', 'unavailable'].includes(data.source)
      && data.availability !== 'unavailable'
      && (!strict || ['available', 'partial', 'stale'].includes(data.availability || ''))
      && data.points?.length
      && data.timestamps?.length === data.points?.length
      && data.points?.every(Number.isFinite) && data.timestamps?.every(Number.isFinite),
    );
    let staleBrowserCached: TimeframeChartResponse | null = null;
    if (asset) {
      try {
        const cached = await getAssetTimeframeChart(asset, cacheKey);
        if (cached && genuine(cached)) {
          if (!forceRefresh && Date.now() - cached.cached_at < 300_000) {
            return { ...cached, status: 'success' } as TimeframeChartResponse;
          }
          staleBrowserCached = { ...cached, status: 'success', availability: 'stale', reason: null } as TimeframeChartResponse;
        }
      } catch { /* Cache failure must not stop the source request. */ }
    }
    const query = new URLSearchParams({ timeframe: tf });
    if (effItv) query.set('interval', effItv);
    if (options?.market) query.set('market', options.market);
    if (strict) query.set('strict_data', 'true');
    const fetchSym = sym === 'USD/IDR' || sym === 'USDIDR' ? 'USDIDR' : encodeURIComponent(sym);
    const endpoint = `/api/v1/macro/charts/${fetchSym}?${query}`;
    try {
      let request = chartInFlight.get(endpoint);
      if (!request) {
        request = apiFetch<TimeframeChartResponse>(endpoint).finally(() => chartInFlight.delete(endpoint));
        chartInFlight.set(endpoint, request);
      }
      const fresh = await request;
      if (strict && !genuine(fresh)) {
        if (staleBrowserCached) return staleBrowserCached;
        return { ...fresh, status: 'unavailable', ticker: sym, timeframe: tf, currency: fresh?.currency || '',
          source: 'unavailable', points: [], timestamps: [], candles: [], volume_points: [], current_price: null, min_val: null, max_val: null,
          as_of: null, fear_greed: null, availability: 'unavailable', reason: fresh?.reason || 'Verified timestamped market data is unavailable.',
          volume_kind: 'unavailable', volume_unit: null, volume_source: null, volume_reason: fresh?.volume_reason || 'Verified volume is unavailable.' };
      }
      if (asset && genuine(fresh)) {
        try { await saveAssetTimeframeChart(asset, cacheKey, fresh); } catch { /* Genuine data remains usable when browser storage fails. */ }
      }
      return fresh;
    } catch (err) {
      if (staleBrowserCached) return staleBrowserCached;
      throw err;
    }
  },

  /**
   * Retrieves real-time quotes, momentum stances, and SVG chart curves for benchmark commodities
   */
  async getCommoditiesCharts(timeframe: string = "1D"): Promise<CommoditiesChartsResponse> {
    const tf = timeframe.toUpperCase();
    return apiFetch<CommoditiesChartsResponse>(`/api/v1/macro/commodities/charts?timeframe=${tf}`);
  },

  /**
   * Get Hermes AI-recommended and curated IDX stocks with cognitive thinking and 3 pillars
   */
  async getAIRecommendedStocks(): Promise<any> {
    return apiFetch<any>("/api/v1/macro/stocks/ai-recommended");
  },

  /**
   * Get Top-Down Fundamental & Macro Analysis for Indonesia (IHSG)
   * 3 Tiers: Macro 7 Variables -> Sectoral Condition -> Stock Picks
   */
  async getTopDownAnalysis(forceRefresh: boolean = false): Promise<any> {
    return apiFetch<any>(`/api/v1/idx/top-down-analysis${forceRefresh ? "?force_refresh=true" : ""}`);
  },

  async getBrokerAnalysis(params: {
    view_mode?: "activity" | "transaction" | "stock";
    trade_date?: string;
    broker_code?: string;
    symbol?: string;
    board?: string;
    investor_type?: string;
    value_mode?: string;
    top_limit?: number;
    force_sync?: boolean;
  } = {}): Promise<BrokerAnalysisResponse> {
    const q = new URLSearchParams();
    if (params.view_mode) q.set("view_mode", params.view_mode);
    if (params.trade_date) q.set("trade_date", params.trade_date);
    if (params.broker_code) q.set("broker_code", params.broker_code);
    if (params.symbol) q.set("symbol", params.symbol);
    if (params.board) q.set("board", params.board);
    if (params.investor_type) q.set("investor_type", params.investor_type);
    if (params.value_mode) q.set("value_mode", params.value_mode);
    if (params.top_limit) q.set("top_limit", String(params.top_limit));
    if (params.force_sync) q.set("force_sync", "true");
    return apiFetch<BrokerAnalysisResponse>(`/api/v1/idx/broker-analysis?${q.toString()}`);
  },

  async importBrokerSnapshot(payload: {
    format: "csv" | "json";
    content: string;
    trade_date: string;
    broker_code?: string;
    broker_name?: string;
    symbol?: string;
    board?: string;
    investor_type?: string;
  }): Promise<any> {
    return apiFetch<any>("/api/v1/idx/broker-analysis/import", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  async saveBrokerAnalysis(payload: {
    title: string;
    trade_date: string;
    broker_code?: string;
    symbol?: string;
    view_mode: string;
    filters?: Record<string, any>;
    notes?: string;
    snapshot_payload?: Record<string, any>;
  }): Promise<any> {
    return apiFetch<any>("/api/v1/idx/broker-analysis/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  async listSavedBrokerAnalyses(): Promise<{ status: string; items: any[] }> {
    return apiFetch<{ status: string; items: any[] }>("/api/v1/idx/broker-analysis/saved");
  },

  async getSavedBrokerAnalysis(savedId: number): Promise<any> {
    return apiFetch<any>(`/api/v1/idx/broker-analysis/saved/${savedId}`);
  },

  async deleteSavedBrokerAnalysis(savedId: number): Promise<any> {
    return apiFetch<any>(`/api/v1/idx/broker-analysis/saved/${savedId}`, {
      method: "DELETE",
    });
  },

  getBrokerExportUrl(params: {
    format: "csv" | "json";
    trade_date?: string;
    broker_code?: string;
    symbol?: string;
  }): string {
    const q = new URLSearchParams({ format: params.format });
    if (params.trade_date) q.set("trade_date", params.trade_date);
    if (params.broker_code) q.set("broker_code", params.broker_code);
    if (params.symbol) q.set("symbol", params.symbol);
    return `/api/v1/idx/broker-analysis/export?${q.toString()}`;
  },
};

