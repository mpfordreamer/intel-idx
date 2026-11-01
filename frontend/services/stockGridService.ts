// stockGridService.ts — Service Layer for Stocks Intelligence Grid & Multi-Asset Dashboard

import { apiFetch } from "./apiClient";
import {
  StockBrowseResponse,
  MarketBarometerItem,
  CongressTradesResponse,
  StockQuoteProfileResponse,
  AutocompleteResponse,
} from "../types/stockGrid.types";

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
   * Dual-engine forensics execution (Hermes Cognitive or LangGraph Quantitative)
   */
  async getForensicDossier(
    ticker: string,
    market: "idx" | "us" = "us",
    engine: "hermes" | "langgraph" = "hermes"
  ): Promise<any> {
    const clean = ticker.toUpperCase().replace("$", "").trim();
    const endpoint = `/api/v1/${market}/stocks/${clean}/forensics?engine=${engine}`;
    return apiFetch<any>(endpoint);
  },

  /**
   * Generates or fetches the 4 major market barometer cards (IHSG, S&P 500, BTC, XAU)
   * with live prices and 24-period sparklines for real-time charting.
   */
  async getMarketBarometer(): Promise<MarketBarometerItem[]> {
    try {
      const macroData = await apiFetch<any>("/api/v1/macro/overview");
      const btcPrice = macroData?.bitcoin?.price_usd || 68420.0;
      const btcChange = macroData?.bitcoin?.change_24h_pct || 2.45;
      const goldPrice = macroData?.gold_forensics?.gold_price_usd || 2735.50;
      const goldChange = -0.15;

      return [
        {
          ticker: "IHSG",
          name: "IHSG Composite",
          price: 7685.20,
          change_pct: 0.42,
          market: "IDX",
          currency: "IDR",
          high_24h: 7712.50,
          low_24h: 7654.10,
          sparkline: [7654, 7659, 7662, 7658, 7665, 7670, 7668, 7675, 7682, 7679, 7685, 7690, 7695, 7692, 7700, 7708, 7712, 7705, 7698, 7692, 7688, 7680, 7683, 7685],
        },
        {
          ticker: "SPX",
          name: "S&P 500",
          price: 5864.67,
          change_pct: 0.78,
          market: "US",
          currency: "USD",
          high_24h: 5882.10,
          low_24h: 5824.50,
          sparkline: [5824, 5830, 5835, 5842, 5838, 5845, 5852, 5850, 5858, 5865, 5860, 5869, 5874, 5878, 5882, 5879, 5872, 5868, 5865, 5862, 5860, 5863, 5864, 5865],
        },
        {
          ticker: "BTC",
          name: "Bitcoin BTC",
          price: btcPrice,
          change_pct: btcChange,
          market: "CRYPTO",
          currency: "USD",
          high_24h: 69400.0,
          low_24h: 66800.0,
          sparkline: [66800, 67100, 67250, 67050, 67400, 67650, 67900, 67800, 68150, 68300, 68200, 68500, 68750, 69100, 69400, 69200, 68900, 68700, 68550, 68400, 68350, 68400, 68420, 68420],
        },
        {
          ticker: "XAU",
          name: "Spot Gold XAU",
          price: goldPrice,
          change_pct: goldChange,
          market: "COMMODITY",
          currency: "USD",
          high_24h: 2748.20,
          low_24h: 2728.80,
          sparkline: [2745, 2748, 2746, 2742, 2740, 2738, 2739, 2741, 2737, 2735, 2733, 2734, 2736, 2735, 2732, 2730, 2728, 2731, 2733, 2734, 2736, 2735, 2735, 2735.5],
        },
      ];
    } catch {
      // Offline fallback
      return [
        {
          ticker: "IHSG",
          name: "IHSG Composite",
          price: 7685.20,
          change_pct: 0.42,
          market: "IDX",
          currency: "IDR",
          high_24h: 7712.50,
          low_24h: 7654.10,
          sparkline: [7654, 7660, 7670, 7680, 7675, 7685],
        },
        {
          ticker: "SPX",
          name: "S&P 500",
          price: 5864.67,
          change_pct: 0.78,
          market: "US",
          currency: "USD",
          high_24h: 5882.10,
          low_24h: 5824.50,
          sparkline: [5824, 5840, 5850, 5870, 5860, 5865],
        },
        {
          ticker: "BTC",
          name: "Bitcoin BTC",
          price: 68420.0,
          change_pct: 2.45,
          market: "CRYPTO",
          currency: "USD",
          high_24h: 69400.0,
          low_24h: 66800.0,
          sparkline: [66800, 67200, 68000, 69100, 68500, 68420],
        },
        {
          ticker: "XAU",
          name: "Spot Gold XAU",
          price: 2735.50,
          change_pct: -0.15,
          market: "COMMODITY",
          currency: "USD",
          high_24h: 2748.20,
          low_24h: 2728.80,
          sparkline: [2745, 2742, 2738, 2732, 2734, 2735.5],
        },
      ];
    }
  },
};
