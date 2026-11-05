// stockGrid.types.ts — TypeScript Interfaces for Stocks Intelligence Grid & Multi-Asset System (MVC Model)

export type MarketType = "all" | "idx" | "us" | "btc" | "xau" | "congress";

export interface CustomMetric {
  label: string;
  value: string;
  color?: string;
}

export interface StockCardItem {
  ticker: string;
  company_name: string;
  market: "IDX" | "US" | "BTC" | "XAU";
  sector: string;
  sub_industry: string;
  price: number;
  change_24h_pct: number;
  change_value?: number | null;
  currency: string;
  pe_ratio: number | null;
  forward_pe?: number | null;
  peg_ratio: number | null;
  pbv_ratio?: number | null;
  roe_pct?: number | null;
  der_ratio?: number | null;
  net_margin_pct?: number | null;
  dividend_yield_pct?: number | null;
  market_cap: string;
  moat: string;
  recommendation: string;
  congress_trades_count: number;
  conglomerate: string | null;
  high_52w: number | null;
  low_52w: number | null;
  sparkline_points?: number[] | null;
  custom_metrics?: CustomMetric[] | null;
}

export interface StockBrowseResponse {
  status: string;
  market?: string;
  market_filter?: string;
  total_count?: number;
  total_items?: number;
  page: number;
  limit: number;
  total_pages: number;
  items?: StockCardItem[];
  rows?: StockCardItem[];
}

export interface MarketBarometerItem {
  ticker: string;
  name: string;
  price: number;
  change_pct: number;
  market: string;
  currency: string;
  high_24h: number;
  low_24h: number;
  sparkline: number[];
}

export interface CongressTrade {
  representative: string;
  chamber: string;
  party: string;
  state: string;
  transaction_date: string;
  disclosure_date: string;
  ticker: string;
  asset_description: string;
  transaction_type: string;
  amount_range: string;
  commentary: string;
}

export interface CongressTradesResponse {
  ticker: string;
  total: number;
  source?: string;
  trades: CongressTrade[];
  message?: string;
}

export interface FinnhubQuote {
  c: number; // Current price
  d: number; // Change
  dp: number; // Percent change
  h: number; // High price of day
  l: number; // Low price of day
  o: number; // Open price of day
  pc: number; // Previous close
  t: number; // Timestamp
}

export interface FinnhubCompanyProfile {
  country?: string;
  currency?: string;
  exchange?: string;
  ipo?: string;
  marketCapitalization?: number;
  name?: string;
  phone?: string;
  shareOutstanding?: number;
  ticker?: string;
  weburl?: string;
  logo?: string;
  finnhubIndustry?: string;
}

export interface FinnhubBasicMetrics {
  "10DayAverageTradingVolume"?: number;
  "52WeekHigh"?: number;
  "52WeekLow"?: number;
  "52WeekPriceReturnDaily"?: number;
  beta?: number;
  peNormalizedAnnual?: number;
  dividendYieldIndicatedAnnual?: number;
  roiTTM?: number;
}

export interface StockQuoteProfileResponse {
  status: string;
  ticker: string;
  quote: FinnhubQuote;
  profile: FinnhubCompanyProfile;
  metrics: FinnhubBasicMetrics;
}

export interface AutocompleteSuggestion {
  symbol: string;
  name: string;
  market: string;
  sector: string;
}

export interface AutocompleteResponse {
  status: string;
  query: string;
  suggestions: AutocompleteSuggestion[];
}

export interface CommodityChartItem {
  ticker: string;
  name: string;
  symbol: string;
  category: string;
  unit: string;
  price: number;
  change_pct: number;
  change_value: number;
  momentum: string;
  status_type: "bullish" | "moderate_bullish" | "neutral" | "moderate_bearish" | "bearish";
  emoji: string;
  currency: string;
  high_24h: number;
  low_24h: number;
  points: number[];
  timestamps: number[];
  source?: string;
}

export interface CommoditiesChartsResponse {
  status: string;
  timeframe: string;
  timestamp: string;
  total: number;
  commodities: CommodityChartItem[];
}

