// usStockService.ts — Service Layer for Wall Street S&P 500 & US Stocks (MVC Service)

import { apiFetch } from "./apiClient";
import type { USStockItem } from "../models/canonical.types";

export const usStockService = {
  async getStockDetail(ticker: string): Promise<USStockItem> {
    const clean = ticker.toUpperCase().replace("$", "").trim();
    return apiFetch<USStockItem>(`/api/v1/us/stocks/${clean}`);
  },

  async searchStocks(query?: string, sector?: string, limit = 50): Promise<any> {
    const params = new URLSearchParams();
    if (query) params.append("q", query);
    if (sector) params.append("sector", sector);
    params.append("limit", limit.toString());
    return apiFetch<any>(`/api/v1/us/stocks?${params.toString()}`);
  },

  async getNews(limit = 15): Promise<any> {
    return apiFetch<any>(`/api/v1/us/news?limit=${limit}`);
  },
};

