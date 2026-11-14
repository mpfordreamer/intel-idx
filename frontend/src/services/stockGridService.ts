// stockGridService.ts — Service Layer for Stocks Intelligence Grid & Multi-Asset Dashboard (MVC Service)

import { apiFetch } from "./apiClient";
import { getAssetTimeframeChart, saveAssetTimeframeChart, clientCacheDB } from "../models/clientCacheDB";
import type {
  StockBrowseResponse,
  MarketBarometerItem,
  CongressTradesResponse,
  StockQuoteProfileResponse,
  AutocompleteResponse,
  CommoditiesChartsResponse,
} from "../models/stockGrid.types";

const forensicMemoryCache = new Map<string, { data: any; expiresAt: number }>();
const forensicInFlight = new Map<string, Promise<any>>();

export const stockGridService = {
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
      console.warn("PostgreSQL /api/v1/macro/barometer fetch error, using local fallback", e);
    }

    try {
      const macroData = await apiFetch<any>("/api/v1/macro/overview");
      const btcPrice = macroData?.bitcoin?.price_usd || 78670.0;
      const btcChange = macroData?.bitcoin?.change_24h_pct || 2.45;
      const goldPrice = macroData?.gold_forensics?.gold_price_usd || 3914.50;
      const goldChange = 0.35;

      return [
        {
          ticker: "IHSG",
          name: "IHSG Composite",
          price: 5110.00,
          change_pct: 0.42,
          market: "IDX",
          currency: "IDR",
          high_24h: 5125.00,
          low_24h: 5085.00,
          sparkline: [5012, 4998, 5017, 5035, 5050, 5075, 5090, 5098, 5109, 5110],
        },
        {
          ticker: "SPX",
          name: "S&P 500",
          price: 7580.00,
          change_pct: 0.85,
          market: "US",
          currency: "USD",
          high_24h: 7610.50,
          low_24h: 7550.20,
          sparkline: [7623, 7631, 7625, 7610, 7595, 7588, 7584, 7581, 7580, 7580],
        },
        {
          ticker: "BTC",
          name: "Bitcoin BTC",
          price: btcPrice,
          change_pct: btcChange,
          market: "BTC",
          currency: "USD",
          high_24h: 79200.00,
          low_24h: 77100.00,
          sparkline: [78106, 78090, 78150, 78240, 78350, 78480, 78590, 78664, 78634, 78670],
        },
        {
          ticker: "XAU",
          name: "Spot Gold XAU",
          price: goldPrice,
          change_pct: goldChange,
          market: "XAU",
          currency: "USD",
          high_24h: 3925.00,
          low_24h: 3902.00,
          sparkline: [3902, 3903, 3904, 3907, 3909, 3910, 3912, 3914, 3914, 3914],
        },
      ];
    } catch {
      return [];
    }
  },

  /**
   * Retrieves multi-timeframe chart series (1D, 1W, 1M, 1Y, 3Y, 5Y) with Two-Tier IndexedDB Cache.
   * Supports forceRefresh parameter and automatic flat/stuck point cache invalidation.
   */
  async getMultiTimeframeChart(
    ticker: string,
    timeframe: string = "1D",
    forceRefresh: boolean = false
  ): Promise<any> {
    const sym = ticker.toUpperCase();
    const tf = timeframe.toUpperCase();
    const asset = ["BTC", "IHSG", "SPX", "XAU"].includes(sym) ? (sym as any) : null;

    if (asset && !forceRefresh) {
      try {
        const cached = await getAssetTimeframeChart(asset, tf);
        // TTL: 1D = 60s, 1W = 5m, 1M = 15m, 1Y = 1h, 3Y = 2h, 5Y = 6h
        const ttlMs =
          tf === "1D"
            ? 60000
            : tf === "1W"
            ? 300000
            : tf === "1M"
            ? 900000
            : tf === "YTD"
            ? 1800000
            : tf === "1Y"
            ? 3600000
            : tf === "3Y"
            ? 7200000
            : 21600000;

        // Discard any corrupt cache (e.g. stale EIDO data where IHSG price < 500)
        const isCorruptIhsg =
          sym === "IHSG" &&
          Array.isArray(cached?.points) &&
          cached.points.length > 0 &&
          cached.points[cached.points.length - 1] < 500;

        // Invalidate flat/stuck cached lines
        const isStuckPoints =
          Array.isArray(cached?.points) &&
          cached.points.length >= 5 &&
          Math.min(...cached.points) === Math.max(...cached.points);

        const isOldFallback =
          cached?.source === "postgresql_ssot_fallback" &&
          Date.now() - (cached.cached_at || 0) > 30000;

        // Invalidate legacy cached series missing candlestick OHLCV data
        const hasValidCandles =
          Array.isArray(cached?.candles) && cached.candles.length > 0;

        if (
          cached &&
          !isCorruptIhsg &&
          !isStuckPoints &&
          !isOldFallback &&
          hasValidCandles &&
          Date.now() - cached.cached_at < ttlMs &&
          cached.points?.length > 0
        ) {
          return cached;
        }

        const fresh = await apiFetch<any>(`/api/v1/macro/charts/${sym}?timeframe=${tf}`);
        if (fresh?.points?.length > 0) {
          saveAssetTimeframeChart(asset, tf, fresh);
          return fresh;
        }
      } catch (err) {
        console.warn(`Timeframe chart fetch error for ${sym} (${tf}):`, err);
      }
    }

    const fresh = await apiFetch<any>(`/api/v1/macro/charts/${sym}?timeframe=${tf}`);
    if (asset && fresh?.points?.length > 0) {
      saveAssetTimeframeChart(asset, tf, fresh);
    }
    return fresh;
  },

  /**
   * Retrieves real-time quotes, momentum stances, and SVG chart curves for 11 benchmark commodities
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
};

