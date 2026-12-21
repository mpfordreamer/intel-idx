// stockGrid.types.ts — TypeScript Interfaces for Stocks Intelligence Grid & Multi-Asset System (MVC Model)

export type MarketType = "home" | "all" | "idx" | "us" | "btc" | "xau" | "congress" | "macro";

export interface CustomMetric {
  label: string;
  value: string;
  color?: string;
}

// Hermes AI Trading Style Classification
export type TradingStyle = "DAILY_TRADE" | "SWING_TRADE" | "INVESTING";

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
  // Hermes AI-enriched fields
  trading_style?: TradingStyle | null;
  is_jumbo_dividend?: boolean | null;
  primary_catalyst?: string | null;
  hermes_reasoning?: string | null;
  revenue_growth_pct?: number | null;
  eps_growth_pct?: number | null;
  perf_w_pct?: number | null;
  perf_1m_pct?: number | null;
  perf_3m_pct?: number | null;
  confidence_score?: number | null;
  quant_score?: number | null;
  hermes_score?: number | null;
  rl_calibrated_score?: number | null;
  applied_rl_weight?: number | null;
  sticky_retained?: boolean | null;
  active_rl_lessons_count?: number | null;
}

export interface HermesAIStocksResponse {
  success?: boolean;
  is_pre_market?: boolean;
  pre_market_note?: string;
  total_recommended?: number;
  total_selected?: number;
  macro_regime?: string;
  macro_context?: string;
  commodity_signal?: string;
  commodity_context?: string;
  ihsg_coverage?: number;
  ihsg_context?: string;
  idx_news_sources?: string[];
  idx_news_headlines?: string[];
  fundamental_scanner_count?: number;
  rl_applied_weight?: number | null;
  rl_sample_count?: number | null;
  sticky_investing_count?: number | null;
  stocks?: StockCardItem[];
  cognitive_reasoning?: string;
  hermes_thinking?: string;
  timestamp?: string;
  generated_at?: string;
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

export interface FearGreedBadge {
  score: number;
  zone: 'fear' | 'neutral' | 'greed';
  label_en: string;
  label_id: string;
  source?: string;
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
  fear_greed?: FearGreedBadge | null;
}

export interface CommoditiesChartsResponse {
  status: string;
  timeframe: string;
  timestamp: string;
  total: number;
  commodities: CommodityChartItem[];
}

export interface CandleDataPoint {
  time: number;
  timestamp?: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number | null;
  end_time?: number;
  source_bar_count?: number;
}

export interface ChartVolumePoint {
  time: number;
  volume: number | null;
  end_time?: number;
  source_bar_count?: number;
}

export type MarketDataAvailability = 'available' | 'partial' | 'stale' | 'unavailable';
export type ChartMarket = 'index' | 'forex' | 'idx' | 'us';
export type VolumeKind = 'traded' | 'tick' | 'reported' | 'unavailable';
export interface ChartVolumeMetadata {
  kind: VolumeKind;
  unit: string | null;
  source: string | null;
  reason: string | null;
}

export interface TimeframeChartResponse {
  status: string;
  ticker: string;
  timeframe: string;
  points: number[];
  timestamps: number[];
  candles?: CandleDataPoint[];
  volume_points?: ChartVolumePoint[];
  current_price: number | null;
  min_val: number | null;
  max_val: number | null;
  currency: string;
  source: string;
  market?: ChartMarket;
  as_of?: number | null;
  availability?: MarketDataAvailability;
  session_status?: 'open' | 'closed' | 'unknown';
  reason?: string | null;
  volume_kind?: VolumeKind;
  volume_unit?: string | null;
  volume_source?: string | null;
  volume_reason?: string | null;
  aggregated_for_display?: boolean;
  fear_greed?: FearGreedBadge | null;
}

export interface ChartInstrumentDescriptor {
  symbol: string;
  market: ChartMarket;
  name: string;
  currency: string;
  precision?: number;
  price?: number | null;
  change_pct?: number | null;
  source?: string;
  as_of?: number | null;
}

export type PerformancePeriod = 'd1' | 'w1' | 'm1' | 'm3' | 'ytd' | 'y1';
export type PerformanceReturns = Record<PerformancePeriod, number | null>;
export interface MarketSeriesPoint { time: number; close: number }
export interface MarketUniverseCoverage {
  universe: string;
  expected: number | null;
  received: number;
  complete: boolean;
  missing_symbols: string[];
}
export interface MarketRowProvenance {
  timezone?: string | null;
  source: string;
  as_of: number | null;
  history_as_of: number | null;
  availability: MarketDataAvailability;
  session_status: 'open' | 'closed' | 'unknown';
  reason?: string | null;
}
export interface IndexPerformanceRow extends MarketRowProvenance {
  symbol: string;
  provider_symbol: string;
  name: string;
  market: 'index';
  region: string;
  currency: string;
  price: number | null;
  returns: PerformanceReturns;
  missing_periods: Partial<Record<PerformancePeriod, string>>;
  sma50: number | null;
  sma200: number | null;
  trend: 'strong_up' | 'up' | 'strong_down' | 'down' | 'sideways' | 'unavailable';
}
export interface ForexPerformanceRow extends MarketRowProvenance {
  symbol: string;
  provider_symbol: string;
  name: string;
  market: 'forex';
  currency: string;
  base_currency: string;
  quote_currency: string;
  precision: number;
  price: number | null;
  returns: PerformanceReturns;
  missing_periods: Partial<Record<PerformancePeriod, string>>;
  sparkline: MarketSeriesPoint[];
  range52w: { low: number; high: number; position_pct: number | null } | null;
}
export interface MarketMoverRow extends MarketRowProvenance {
  symbol: string;
  name: string;
  market: 'idx' | 'us' | 'all' | 'macro';
  exchange: string;
  currency: string;
  precision?: number | null;
  price: number;
  change_pct: number;
  volume: number | null;
  sparkline: MarketSeriesPoint[];
}
export interface MarketOverviewEnvelope {
  source: string;
  fetched_at: number;
  as_of: number | null;
  availability: MarketDataAvailability;
  error: string | null;
  coverage: MarketUniverseCoverage;
}
export interface IndexOverviewResponse extends MarketOverviewEnvelope { rows: IndexPerformanceRow[] }
export interface ForexOverviewResponse extends MarketOverviewEnvelope { rows: ForexPerformanceRow[] }
export interface StockMoversResponse extends MarketOverviewEnvelope {
  market: 'idx' | 'us' | 'all' | 'macro';
  gainers: MarketMoverRow[];
  losers: MarketMoverRow[];
}
export interface MarketPanelState<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
}

export interface BrokerRowItem {
  symbol: string;
  broker_code: string;
  broker_name: string;
  broker_group: string;
  board: string;
  investor_type: string;
  last_7d_nets: number[];
  buy_val: number;
  buy_lot: number;
  buy_freq: number;
  buy_avg: number;
  sell_val: number;
  sell_lot: number;
  sell_freq: number;
  sell_avg: number;
  net_val: number;
  net_lot: number;
  last_price?: number | null;
  price_diff_pct?: number | null;
  quadrant?: "BOUGHT_LOW" | "UNDERWATER" | "SOLD_LOW" | "SOLD_HIGH" | null;
  source: string;
}

export interface BandarDetectorSummary {
  overall_status: string;
  top_1_net: number;
  top_1_status: string;
  top_3_net: number;
  top_3_status: string;
  top_5_net: number;
  top_5_status: string;
  top_10_net: number;
  top_10_status: string;
  bcr_pct: number;
  foreign_net_val: number;
  domestic_net_val: number;
  avg_buy_top3?: number | null;
  avg_sell_top3?: number | null;
  price_vs_avg_pct?: number | null;
}

export interface QuadrantCounts {
  bought_low: number;
  underwater: number;
  sold_low: number;
  sold_high: number;
}

export interface BrokerAnalysisResponse {
  status: string;
  availability_status: "LIVE_SCRAPED" | "DB_CACHED" | "USER_IMPORTED" | "AUTH_REQUIRED_OR_UNCONFIGURED";
  message: string;
  trade_date: string;
  available_dates: string[];
  broker_code?: string | null;
  broker_name: string;
  symbol?: string | null;
  view_mode: "activity" | "transaction" | "stock";
  filters: Record<string, any>;
  top_buyers: BrokerRowItem[];
  top_sellers: BrokerRowItem[];
  quadrant_points: BrokerRowItem[];
  quadrant_counts: QuadrantCounts;
  bandar_detector?: BandarDetectorSummary | null;
  ai_narrative: string;
  saved_count: number;
  source: string;
  social_text: string;
  formatted_social_text: string;
}

export interface SavedBrokerBookmarkItem {
  id: number;
  title: string;
  trade_date: string;
  broker_code?: string | null;
  symbol?: string | null;
  view_mode: string;
  notes?: string;
  created_at?: string | null;
}


