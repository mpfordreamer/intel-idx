// macroService.ts — Service Layer for Global Macro, Gold (XAU), and Bitcoin (BTC) (MVC Service)

import { apiFetch } from "./apiClient";
import type { BitcoinIntelligence, GoldIntelligence } from "../models/canonical.types";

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
};

