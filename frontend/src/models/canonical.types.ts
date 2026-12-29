// canonical.types.ts — TypeScript schemas mirroring FastAPI Canonical Clean 14 (MVC Model)

export interface SectorItem {
  sector_key: string;
  display_name: string;
  sentiment: "BULLISH" | "NETRAL" | "BEARISH";
  recommendation: "OVERWEIGHT" | "NEUTRAL" | "UNDERWEIGHT";
  catalysts: string[];
}

export interface IDXStockDetail {
  ticker: string;
  company_name: string;
  sector: string;
  sub_sector: string;
  market_cap_tier: string;
  current_price: number;
  piotroski_f_score: number;
  altman_z_score: number;
  altman_zone: "SAFE_ZONE" | "GREY_ZONE" | "DISTRESS_ZONE";
  graham_number: number;
  margin_of_safety_pct: number;
  recommendation: "STRONG BUY AKUMULASI" | "BUY" | "HOLD WATCH" | "AVOID";
  thesis: string;
  social_text: string;
}

export interface USStockItem {
  ticker: string;
  company_name: string;
  sector: string;
  current_price: number;
  forward_pe: number;
  peg_ratio: number;
  fcf_yield_pct: number;
  sp500_constituent: boolean;
  recommendation: "STRONG BUY AKUMULASI" | "BUY" | "HOLD WATCH" | "AVOID";
  thesis: string;
  social_text: string;
}

export interface BitcoinIntelligence {
  status: string;
  asset: string;
  price_usd: number;
  recommendation: "STRONG BUY AKUMULASI" | "BUY" | "HOLD WATCH" | "AVOID";
  halving_cycle: {
    cycle_number: number;
    days_since_halving: number;
    phase_label: string;
    days_until_next_halving: number;
  };
  institutional_flows: {
    rolling_7d_net_inflow_million_usd: number;
    flow_status: string;
    benchmark_etfs: string[];
  };
  technical_smc: {
    pivot_point: number;
    support_floors: number[];
    resistance_ceilings?: number[];
    order_block?: string;
    invalidation_level?: number;
  };
  social_text?: string;
}

export interface GoldIntelligence {
  status: string;
  asset: string;
  spot_price_usd: number;
  change_24h_pct: number;
  recommendation: "STRONG BUY AKUMULASI" | "BUY" | "HOLD WATCH" | "AVOID";
  macro_drivers: {
    us_10y_tips_real_yield_pct: number | null;
    dxy_dollar_index: number | null;
    central_bank_net_accumulation_tonnes: number | null;
    regime: string;
  };
  us_etf_picks: Array<{
    ticker: string;
    name: string;
    asset_class: string;
    expense_ratio_pct: number;
    recommendation: "STRONG BUY AKUMULASI" | "BUY" | "HOLD WATCH" | "AVOID";
    thesis: string;
  }>;
  social_text?: string;
}

export interface ChatMessagePayload {
  session_id?: string;
  message: string;
  persona?: string;
  ticker?: string;
  include_scraped_context?: boolean;
  scope?: 'market' | 'landing';
  market_context?: string;
  is_initial_briefing?: boolean;
  history?: Array<{ role: 'user' | 'assistant'; content: string }>;
}

export interface ChatHistoryResponse {
  status: string;
  session_id: string;
  ttl_minutes: number;
  messages: Array<{
    role: 'user' | 'assistant';
    content: string;
    persona?: string | null;
    created_at?: string | null;
  }>;
}

export interface ChatResponseData {
  success: boolean;
  session_id: string;
  routed_persona: string;
  persona_name: string;
  reply: string;
  social_text: string;
  antislop_verified: boolean;
}

export interface WAHASessionStatus {
  status: string;
  session_id: string;
  state: "WORKING" | "SCAN_QR_CODE" | "STARTING" | "OFFLINE" | string;
  me?: {
    id: string;
    pushName?: string;
  };
}

export interface WAHAQrResponse {
  status: string;
  session_id: string;
  connected: boolean;
  state: string;
  qr_image_url?: string | null;
  message: string;
}

export interface MacroOverview {
  gold_xauusd?: {
    spot_price_usd?: number | string;
    recommendation?: string;
  };
  bitcoin_btcusd?: {
    spot_price_usd?: number;
    recommendation?: string;
  };
  sectors?: SectorItem[];
}
