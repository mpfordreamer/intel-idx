// macroService.ts — Service Layer for Global Macro, Gold (XAU), and Bitcoin (BTC) (MVC Service)

import { apiFetch } from "./apiClient";
import type { BitcoinIntelligence, GoldIntelligence } from "../models/canonical.types";

export interface MarketSessionItem {
  code: string;
  name: string;
  city: string;
  country: string;
  flag: string;
  hours_wita: string;
  is_open: boolean;
  status_text: string;
  timezone: string;
  as_of_wita: string;
}

export interface CurrencyQuoteItem {
  code: string;
  name: string;
  country: string;
  flag: string;
  symbol: string;
  price: number;
  price_formatted: string;
  change_pct: number;
  change_pct_formatted: string;
  change_value: number;
  direction: "up" | "down" | "flat";
  as_of_wita: string;
  as_of_full: string;
}

export interface TickerStripPayload {
  success: boolean;
  timezone: string;
  updated_at_wita: string;
  sessions_refresh_interval_ms: number;
  currencies_refresh_interval_ms: number;
  sessions: MarketSessionItem[];
  currencies: CurrencyQuoteItem[];
}

export const macroService = {
  async getMacroOverview(): Promise<any> {
    return apiFetch<any>("/api/v1/macro/overview");
  },

  async getMacroNews(): Promise<any> {
    return apiFetch<any>("/api/v1/macro/news");
  },

  async getBitcoinIntelligence(): Promise<BitcoinIntelligence> {
    return apiFetch<BitcoinIntelligence>("/api/v1/btc");
  },

  async getGoldIntelligence(): Promise<GoldIntelligence> {
    return apiFetch<GoldIntelligence>("/api/v1/xau");
  },

  async getTickerStripData(): Promise<TickerStripPayload> {
    return apiFetch<TickerStripPayload>("/api/v1/macro/ticker/strip");
  },

  async getTickerSessions(): Promise<{ success: boolean; timezone: string; sessions: MarketSessionItem[] }> {
    return apiFetch<{ success: boolean; timezone: string; sessions: MarketSessionItem[] }>("/api/v1/macro/ticker/sessions");
  },

  async getTickerCurrencies(): Promise<{ success: boolean; timezone: string; currencies: CurrencyQuoteItem[] }> {
    return apiFetch<{ success: boolean; timezone: string; currencies: CurrencyQuoteItem[] }>("/api/v1/macro/ticker/currencies");
  },
};


