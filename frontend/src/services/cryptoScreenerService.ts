// cryptoScreenerService.ts — Frontend Service for WhaleAlpha Crypto Radar & Screener
import { apiFetch } from "./apiClient";

export interface WhaleCardItem {
  id: string;
  name: string;
  chain: string;
  address: string;
  full_address: string;
  verified: boolean;
  win_rate_pct: number;
  wins_count: number;
  losses_count: number;
  max_drawdown_pct: number;
  drawdown_status: string;
  growth_90d_pct: number;
  growth_subtitle: string;
  sharpe_ratio: number;
  profit_factor: number;
  calmar_ratio: number;
  sortino_ratio: number;
  consistency_score: number;
  alpha_score: number;
  strategy_type: string;
  description: string;
  anti_wash_trading_verified: boolean;
}

export interface LiveWhaleSignal {
  id: string;
  whale_name: string;
  action: "BUY" | "SELL";
  amount_usd: number;
  asset: string;
  chain: string;
  win_rate_pct: number;
  max_drawdown_pct: number;
  time_ago: string;
  timestamp: number;
}

export interface MonthlyPnLItem {
  month: string;
  return_pct: number;
}

export interface ClosedTradeItem {
  type: "BUY" | "SELL";
  asset: string;
  entry_price: string;
  position_size: string;
  pnl_realized_pct: number;
  time: string;
  tx_hash: string;
}

export interface WhaleDetailResponse {
  whale: WhaleCardItem;
  equity_growth_curve: number[];
  btc_benchmark_curve: number[];
  eth_benchmark_curve: number[];
  underwater_drawdown_curve: number[];
  timestamps: string[];
  monthly_pnl: MonthlyPnLItem[];
  closed_trades: ClosedTradeItem[];
}

export interface CryptoScreenerResponse {
  total_whales: number;
  live_radar_status: string;
  avg_win_rate_pct: number;
  max_drawdown_threshold: number;
  filters_applied: Record<string, any>;
  whales: WhaleCardItem[];
  live_signals: LiveWhaleSignal[];
}

export interface ScreenerFilterParams {
  min_win_rate?: number;
  max_drawdown?: number;
  chain?: string;
  strategy?: string;
  search?: string;
  anti_wash_trading?: boolean;
}

export const cryptoScreenerService = {
  async getScreener(params: ScreenerFilterParams = {}): Promise<CryptoScreenerResponse> {
    const q = new URLSearchParams();
    if (params.min_win_rate !== undefined) q.append("min_win_rate", params.min_win_rate.toString());
    if (params.max_drawdown !== undefined) q.append("max_drawdown", params.max_drawdown.toString());
    if (params.chain && params.chain !== "Semua Jaringan") q.append("chain", params.chain);
    if (params.strategy && params.strategy !== "Semua Strategi") q.append("strategy", params.strategy);
    if (params.search && params.search.trim()) q.append("search", params.search.trim());
    if (params.anti_wash_trading !== undefined) q.append("anti_wash_trading", params.anti_wash_trading.toString());

    const qs = q.toString();
    return await apiFetch<CryptoScreenerResponse>(`/api/v1/crypto/screener${qs ? `?${qs}` : ""}`);
  },

  async getWhaleDetail(whaleId: string): Promise<WhaleDetailResponse> {
    return await apiFetch<WhaleDetailResponse>(`/api/v1/crypto/screener/${encodeURIComponent(whaleId)}`);
  },

  async getLiveSignals(): Promise<LiveWhaleSignal[]> {
    return await apiFetch<LiveWhaleSignal[]>("/api/v1/crypto/signals");
  },
};

