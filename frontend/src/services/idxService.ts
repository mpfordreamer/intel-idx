// idxService.ts — Service Layer for IDX / Indonesia Stock Exchange (MVC Service)

import { apiFetch } from "./apiClient";
import type { IDXStockDetail, SectorItem } from "../models/canonical.types";

export const idxService = {
  async getSectors(): Promise<{ recommendations: SectorItem[] }> {
    return apiFetch<{ recommendations: SectorItem[] }>("/api/v1/idx/sectors");
  },

  async getStockDetail(ticker: string): Promise<IDXStockDetail> {
    const clean = ticker.toUpperCase().replace("$", "").trim();
    return apiFetch<IDXStockDetail>(`/api/v1/idx/stocks/${clean}`);
  },

  async searchStocks(
    query?: string,
    view?: "stats" | "conglomerates",
    limit = 20
  ): Promise<any> {
    const params = new URLSearchParams();
    if (query) params.append("q", query);
    if (view) params.append("view", view);
    params.append("limit", limit.toString());
    return apiFetch<any>(`/api/v1/idx/stocks?${params.toString()}`);
  },

  async getNews(limit = 15): Promise<any> {
    return apiFetch<any>(`/api/v1/idx/news?limit=${limit}`);
  },
};

