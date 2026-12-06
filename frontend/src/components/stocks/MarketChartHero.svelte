<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { t, language } from '../../lib/i18n';
  import type { MarketBarometerItem, CandleDataPoint, FearGreedBadge } from '../../models/stockGrid.types';
  import { getFearGreedBadgeClass, formatFearGreedText } from '../../lib/utils/format';
  import { advisorRefreshTick } from '../../lib/stores/layoutPreferences';
  import { stockGridService } from '../../services/stockGridService';
  import WorldCommoditiesChartGrid from './WorldCommoditiesChartGrid.svelte';
  import ChartIndicatorSubPanes from './ChartIndicatorSubPanes.svelte';
  import {
    calculateRSI,
    calculateMovingAverageReversals,
    calculateSMCSupportResistance,
    calculateSMABollingerBands,
    buildOverlayLinePath,
    buildOverlayBandFillPath,
    type MAType,
  } from '../../utils/technicalIndicators';
  import { TrendUp, TrendDown, ChartLineUp, ChartBar, Clock, Calendar, CaretRight, ArrowUpRight } from 'phosphor-svelte';

  export let barometerItems: MarketBarometerItem[] = [];
  export let selectedTicker: string = 'IHSG';
  export let compactSpacing: boolean = false;
  export let showCommoditiesGrid: boolean = true;

  const timeframes = ['1D', '1W', '1M', 'YTD', '1Y', '3Y', '5Y'] as const;
  type TimeframeOption = typeof timeframes[number];
  let timeframe: TimeframeOption = '1Y';
  let hasManualTimeframe: boolean = false;

  const INTERVAL_OPTIONS: Record<TimeframeOption, string[]> = {
    '1D': ['1m', '5m', '15m', '30m', '1h'],
    '1W': ['15m', '30m', '1h'],
    '1M': ['1h', '1D'],
    'YTD': ['1h', '1D'],
    '1Y': ['1D', '1W'],
    '3Y': ['1D', '1W'],
    '5Y': ['1W', '1M'],
  };
  const DEFAULT_INTERVAL: Record<TimeframeOption, string> = {
    '1D': '5m',
    '1W': '1h',
    '1M': '1D',
    'YTD': '1D',
    '1Y': '1W',
    '3Y': '1W',
    '5Y': '1M',
  };
  let selectedInterval: string = DEFAULT_INTERVAL[timeframe];
  $: availableIntervals = INTERVAL_OPTIONS[timeframe] || ['5m'];

  function selectTimeframe(tf: TimeframeOption) {
    hasManualTimeframe = true;
    timeframe = tf;
    const opts = INTERVAL_OPTIONS[tf];
    if (!opts.includes(selectedInterval)) {
      selectedInterval = DEFAULT_INTERVAL[tf];
    }
  }

  // Dual-mode chart presentation: Lilin [Candlestick] or Garis [Line & Area]
  let chartType: 'line' | 'candlestick' = 'candlestick';

  // Clean initial price view: keep all technical overlays disabled until user toggles them on
  let showSMC: boolean = false;
  let showSMA: boolean = false;
  let showBB: boolean = false;
  let showRSI: boolean = false;
  let showMAReversal: boolean = false;
  let chartFearGreed: FearGreedBadge | null = null;
  let maType: MAType = 'EMA';
  const maTypes: MAType[] = ['EMA', 'SMA', 'HMA', 'WMA', 'VWMA'];

  let hoverIndex: number | null = null;
  let isPinned: boolean = false;
  let timeframePoints: number[] | null = null;
  let timeframeTimestamps: number[] = [];
  let timeframeCandles: CandleDataPoint[] = [];
  let isRefreshing: boolean = false;
  let isTimeframeLoading: boolean = false;
  let activeReqKey: string = '';
  let heroSyncTimer: ReturnType<typeof setInterval> | null = null;
  let refreshResetTimer: ReturnType<typeof setTimeout> | null = null;

  const INTERVAL_MS: Record<string, number> = {
    '1m': 60_000,
    '5m': 300_000,
    '15m': 900_000,
    '30m': 1_800_000,
    '1h': 3_600_000,
    '1D': 3_600_000,
    '1W': 3_600_000,
    '1M': 3_600_000,
  };

  async function syncHeroChart(silent: boolean = true) {
    if (!activeAsset?.ticker) return;
    const reqKey = `${activeAsset.ticker}_${timeframe}_${selectedInterval}`;
    try {
      const res = await stockGridService.getMultiTimeframeChart(activeAsset.ticker, timeframe, silent, selectedInterval);
      if (activeReqKey === reqKey && res?.points && res.points.length > 0) {
        timeframePoints = res.points;
        timeframeTimestamps = res.timestamps || [];
        timeframeCandles = res.candles || [];
        chartFearGreed = res.fear_greed ?? null;
        if (!silent) {
          hoverIndex = null;
          isPinned = false;
        }
      }
    } catch (e) {
      console.warn("Hero chart sync error:", e);
    }
  }

  function resetHeroSyncTimer(itv: string) {
    if (heroSyncTimer) {
      clearInterval(heroSyncTimer);
      heroSyncTimer = null;
    }
    if (typeof window === 'undefined') return;
    const periodMs = INTERVAL_MS[itv] || 300_000;
    heroSyncTimer = setInterval(() => {
      if (timeframe !== '1D') return;
      if (typeof document !== 'undefined' && document.visibilityState !== 'visible') return;
      syncHeroChart(true);
    }, periodMs);
  }

  $: if (selectedInterval) {
    resetHeroSyncTimer(selectedInterval);
  }

  let chartMounted = false;
  let lastRefreshTick = 0;

  onMount(() => {
    lastRefreshTick = $advisorRefreshTick;
    chartMounted = true;
  });

  $: if (chartMounted && $advisorRefreshTick > lastRefreshTick) {
    lastRefreshTick = $advisorRefreshTick;
    forceRefreshChart();
  }

  onDestroy(() => {
    if (heroSyncTimer) clearInterval(heroSyncTimer);
    if (refreshResetTimer) clearTimeout(refreshResetTimer);
  });

  async function forceRefreshChart() {
    if (isRefreshing || !activeAsset.ticker) return;
    isRefreshing = true;
    try {
      const res = await stockGridService.getMultiTimeframeChart(activeAsset.ticker, timeframe, true, selectedInterval);
      if (res?.points && res.points.length > 0) {
        timeframePoints = res.points;
        timeframeTimestamps = res.timestamps || [];
        timeframeCandles = res.candles || [];
        chartFearGreed = res.fear_greed ?? null;
        hoverIndex = null;
        isPinned = false;
      }
    } catch (e) {
      console.warn("Force refresh error:", e);
    } finally {
      if (refreshResetTimer) clearTimeout(refreshResetTimer);
      refreshResetTimer = setTimeout(() => {
        isRefreshing = false;
      }, 500);
    }
  }

  // Commodity metadata dictionary
  const commodityMeta: Record<string, { name: string; currency: string; defaultPrice: number }> = {
    BRENT: { name: "Minyak Mentah Brent", currency: "USD", defaultPrice: 74.30 },
    WTI: { name: "Minyak Mentah WTI", currency: "USD", defaultPrice: 70.80 },
    CPO: { name: "Minyak Kelapa Sawit CPO", currency: "MYR", defaultPrice: 4890.00 },
    COAL: { name: "Batubara Newcastle", currency: "USD", defaultPrice: 142.50 },
    NICKEL: { name: "Nikel LME", currency: "USD", defaultPrice: 16120.00 },
    COPPER: { name: "Tembaga Grade A", currency: "USD", defaultPrice: 9550.00 },
    TIN: { name: "Timah ICDX LME", currency: "USD", defaultPrice: 31200.00 },
    GOLD: { name: "Emas Fisik Bullion", currency: "USD", defaultPrice: 2742.50 },
    SILVER: { name: "Perak Spot Silver", currency: "USD", defaultPrice: 32.80 },
    NGAS: { name: "Gas Alam Henry Hub", currency: "USD", defaultPrice: 2.75 },
    WHEAT: { name: "Gandum US CBOT", currency: "USD", defaultPrice: 580.00 },
  };

  function getSourceMeta(ticker: string, market?: string): { name: string; portal: string; url: string; hideLink?: boolean } {
    const sym = (ticker || 'IHSG').toUpperCase().trim();

    // 1. CPO: Sesuai arahan pengguna, bursa Malaysia TIDAK ditampilkan sebagai link sumber
    if (sym === 'CPO') {
      return {
        name: 'Bursa Malaysia Derivatives (FCPO Benchmark)',
        portal: 'Bursa Malaysia',
        url: '',
        hideLink: true
      };
    }

    // 2. Indonesian Benchmark (IHSG)
    if (sym === 'IHSG' || sym === '^JKSE') {
      return {
        name: 'Bursa Efek Indonesia (BEI / IDX) via Yahoo Finance v8',
        portal: 'IDX & Yahoo Finance',
        url: 'https://finance.yahoo.com/quote/%5EJKSE'
      };
    }
    // FX Valas USD/IDR (Dolar AS / Rupiah)
    if (sym === 'USD/IDR' || sym === 'USDIDR' || sym === 'IDR=X') {
      return {
        name: 'Kurs Transaksi Valas USD/IDR via Yahoo Finance & Bank Indonesia',
        portal: 'Bank Indonesia & Yahoo Finance',
        url: 'https://finance.yahoo.com/quote/IDR=X'
      };
    }
    if (sym === 'US10Y' || sym === '^TNX') {
      return {
        name: 'US 10-Year Treasury Yield via Yahoo Finance',
        portal: 'US Treasury & Yahoo',
        url: 'https://finance.yahoo.com/quote/%5ETNX'
      };
    }
    // 3. US Benchmarks (S&P 500, NASDAQ)
    if (sym === 'SPX' || sym === '^GSPC') {
      return {
        name: 'S&P Dow Jones Indices via Yahoo Finance v8',
        portal: 'S&P 500 & Yahoo',
        url: 'https://finance.yahoo.com/quote/%5EGSPC'
      };
    }
    if (sym === 'IXIC' || sym === '^IXIC') {
      return {
        name: 'NASDAQ Composite Index via Yahoo Finance v8',
        portal: 'NASDAQ & Yahoo',
        url: 'https://finance.yahoo.com/quote/%5EIXIC'
      };
    }
    // 4. Cryptocurrencies
    if (sym === 'BTC' || sym === 'BTC-USD' || sym === 'BTCUSDT') {
      return {
        name: 'Binance Spot Orderbook & CoinGecko Public API',
        portal: 'Binance & Yahoo',
        url: 'https://finance.yahoo.com/quote/BTC-USD'
      };
    }
    // 5. Precious Metals
    if (sym === 'XAU' || sym === 'GOLD' || sym === 'GC=F') {
      return {
        name: 'CME COMEX Gold Futures & Markets Insider',
        portal: 'CME COMEX & Insider',
        url: 'https://www.cmegroup.com/markets/metals/precious/gold.html'
      };
    }
    if (sym === 'SILVER' || sym === 'SI=F') {
      return {
        name: 'CME COMEX Silver Futures',
        portal: 'CME COMEX',
        url: 'https://www.cmegroup.com/markets/metals/precious/silver.html'
      };
    }
    // 6. Energy & Industrial Commodities
    if (sym === 'BRENT' || sym === 'BZ=F') {
      return {
        name: 'ICE Europe Brent Crude Futures',
        portal: 'ICE & Yahoo',
        url: 'https://finance.yahoo.com/quote/BZ=F'
      };
    }
    if (sym === 'WTI' || sym === 'CL=F') {
      return {
        name: 'NYMEX Light Sweet Crude Oil Futures',
        portal: 'NYMEX & Yahoo',
        url: 'https://finance.yahoo.com/quote/CL=F'
      };
    }
    if (sym === 'COAL') {
      return {
        name: 'ICE Newcastle Coal Futures',
        portal: 'ICE Newcastle',
        url: 'https://markets.businessinsider.com/commodities/coal-price'
      };
    }
    if (sym === 'NICKEL') {
      return {
        name: 'London Metal Exchange (LME Nickel)',
        portal: 'LME London',
        url: 'https://markets.businessinsider.com/commodities/nickel-price'
      };
    }
    if (sym === 'COPPER') {
      return {
        name: 'COMEX / LME Grade A Copper',
        portal: 'COMEX Copper',
        url: 'https://markets.businessinsider.com/commodities/copper-price'
      };
    }
    if (sym === 'TIN') {
      return {
        name: 'Indonesia Commodity & Derivatives Exchange (ICDX) / LME Tin',
        portal: 'ICDX & LME',
        url: 'https://markets.businessinsider.com/commodities/tin-price'
      };
    }
    if (sym === 'NGAS') {
      return {
        name: 'Henry Hub Natural Gas NYMEX',
        portal: 'NYMEX Gas',
        url: 'https://finance.yahoo.com/quote/NG=F'
      };
    }
    if (sym === 'WHEAT') {
      return {
        name: 'Chicago Board of Trade (CBOT) Wheat',
        portal: 'CBOT Wheat',
        url: 'https://finance.yahoo.com/quote/ZW=F'
      };
    }

    // 7. US Tech Stocks
    const usStocks = ['NVDA', 'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA', 'META', 'AMD', 'NFLX', 'INTC', 'BRK.B', 'JPM', 'V'];
    if (usStocks.includes(sym) || market === 'US' || market === 'us') {
      return {
        name: `US Equities NASDAQ/NYSE via Yahoo Finance v8`,
        portal: `NASDAQ: ${sym}`,
        url: `https://finance.yahoo.com/quote/${sym}`
      };
    }

    // 8. Default: Indonesian Equities (IDX)
    return {
      name: `Bursa Efek Indonesia (IDX: ${sym}) via Yahoo Finance v8`,
      portal: `IDX: ${sym}`,
      url: `https://finance.yahoo.com/quote/${sym}.JK`
    };
  }

  function getTradingViewChartUrl(ticker: string, market?: string): string {
    const sym = (ticker || 'IHSG').toUpperCase().trim();
    if (sym === 'USD/IDR' || sym === 'USDIDR' || sym === 'IDR=X') return 'https://www.tradingview.com/chart/?symbol=FX_IDC%3AUSDIDR';
    if (sym === 'US10Y' || sym === '^TNX') return 'https://www.tradingview.com/chart/?symbol=TVC%3AUS10Y';
    if (sym === 'IHSG' || sym === '^JKSE') return 'https://www.tradingview.com/chart/?symbol=IDX%3ACOMPOSITE';
    if (sym === 'SPX' || sym === '^GSPC') return 'https://www.tradingview.com/chart/?symbol=SP%3ASPX';
    if (sym === 'IXIC' || sym === '^IXIC') return 'https://www.tradingview.com/chart/?symbol=NASDAQ%3AIXIC';
    if (sym === 'BTC' || sym === 'BTC-USD' || sym === 'BTCUSDT') return 'https://www.tradingview.com/chart/?symbol=BINANCE%3ABTCUSDT';
    if (sym === 'XAU' || sym === 'GOLD' || sym === 'GC=F') return 'https://www.tradingview.com/chart/?symbol=OANDA%3AXAUUSD';
    if (sym === 'CPO') return 'https://www.tradingview.com/chart/?symbol=MYX%3AFCPO1!';
    if (sym === 'BRENT' || sym === 'BZ=F') return 'https://www.tradingview.com/chart/?symbol=TVC%3ABRENT';
    if (sym === 'WTI' || sym === 'CL=F') return 'https://www.tradingview.com/chart/?symbol=TVC%3AUSOIL';
    if (sym === 'COAL') return 'https://www.tradingview.com/chart/?symbol=ICE%3ANCF1!';
    if (sym === 'NICKEL') return 'https://www.tradingview.com/chart/?symbol=LME%3ANI1!';
    if (sym === 'COPPER') return 'https://www.tradingview.com/chart/?symbol=COMEX%3AHG1!';
    if (sym === 'TIN') return 'https://www.tradingview.com/chart/?symbol=LME%3ASN1!';
    if (sym === 'SILVER' || sym === 'SI=F') return 'https://www.tradingview.com/chart/?symbol=OANDA%3AXAGUSD';
    if (sym === 'NGAS' || sym === 'NG=F') return 'https://www.tradingview.com/chart/?symbol=NYMEX%3ANG1!';
    if (sym === 'WHEAT' || sym === 'ZW=F') return 'https://www.tradingview.com/chart/?symbol=CBOT%3AZW1!';

    const usStocks = ['NVDA', 'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA', 'META', 'AMD', 'NFLX', 'INTC', 'BRK.B', 'JPM', 'V'];
    if (usStocks.includes(sym) || market === 'US' || market === 'us') {
      return `https://www.tradingview.com/chart/?symbol=NASDAQ%3A${sym}`;
    }

    return `https://www.tradingview.com/chart/?symbol=IDX%3A${sym}`;
  }

  $: activeAsset = (() => {
    const found = barometerItems.find((item) => item.ticker.toUpperCase() === selectedTicker?.toUpperCase());
    if (found) return found;

    const sym = selectedTicker?.toUpperCase() || "";
    if (sym === 'USD/IDR' || sym === 'USDIDR' || sym === 'IDR=X') {
      return {
        ticker: 'USD/IDR',
        name: 'Kurs Dolar AS / Rupiah',
        price: 0,
        change_pct: 0.0,
        market: 'MACRO',
        currency: 'IDR',
        high_24h: 0,
        low_24h: 0,
        sparkline: [],
      };
    }
    if (sym === 'US10Y' || sym === '^TNX') {
      return {
        ticker: 'US10Y',
        name: 'US 10Y Treasury Yield',
        price: 0,
        change_pct: 0.0,
        market: 'BONDS',
        currency: '%',
        high_24h: 0,
        low_24h: 0,
        sparkline: [],
      };
    }
    if (commodityMeta[sym]) {
      const meta = commodityMeta[sym];
      return {
        ticker: sym,
        name: meta.name,
        price: meta.defaultPrice,
        change_pct: 0.0,
        market: "COMMODITY",
        currency: meta.currency,
        high_24h: meta.defaultPrice * 1.02,
        low_24h: meta.defaultPrice * 0.98,
        sparkline: [],
      };
    }

    if (selectedTicker && selectedTicker !== "IHSG") {
      return {
        ticker: selectedTicker.toUpperCase(),
        name: selectedTicker.toUpperCase(),
        price: 0,
        change_pct: 0.0,
        market: "STOCK",
        currency: "IDR",
        high_24h: 0,
        low_24h: 0,
        sparkline: [],
      };
    }

    return barometerItems[0] || {
      ticker: "IHSG",
      name: "IHSG Composite",
      price: 0,
      change_pct: 0,
      market: "IDX",
      currency: "IDR",
      high_24h: 0,
      low_24h: 0,
      sparkline: [],
    };
  })();

  function getAssetClassHighlight(ticker: string, market?: string): { label: string; cls: string } {
    const sym = (ticker || 'IHSG').toUpperCase().trim();
    if (sym === 'IHSG' || sym === '^JKSE') {
      return { label: 'IHSG', cls: 'bg-rose-500/15 text-rose-300 border-rose-500/35' };
    }
    if (sym === 'SPX' || sym === '^GSPC') {
      return { label: 'S&P 500', cls: 'bg-blue-500/15 text-blue-300 border-blue-500/35' };
    }
    if (sym === 'IXIC' || sym === '^IXIC') {
      return { label: 'NASDAQ', cls: 'bg-sky-500/15 text-sky-300 border-sky-500/35' };
    }
    if (sym === 'XAU' || sym === 'GOLD' || sym === 'GC=F') {
      return { label: 'Gold', cls: 'bg-amber-500/15 text-amber-300 border-amber-500/35' };
    }
    if (sym === 'US10Y' || sym === '^TNX') {
      return { label: 'US 10Y Bond', cls: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/35' };
    }
    if (sym === 'BTC' || sym === 'BTC-USD' || sym === 'BTCUSDT') {
      return { label: 'Bitcoin', cls: 'bg-amber-500/15 text-amber-300 border-amber-500/35' };
    }
    if (sym === 'USD/IDR' || sym === 'USDIDR' || sym === 'IDR=X') {
      return { label: 'USD/IDR', cls: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35' };
    }
    if (commodityMeta[sym]) {
      return { label: sym === 'SILVER' ? 'Silver' : sym, cls: 'bg-amber-500/15 text-amber-300 border-amber-500/35' };
    }
    return {
      label: sym,
      cls: (market || '').toUpperCase() === 'US'
        ? 'bg-blue-500/15 text-blue-300 border-blue-500/35'
        : 'bg-slate-800/80 text-slate-200 border-white/15',
    };
  }

  function isFiatChartTicker(ticker: string): boolean {
    const sym = (ticker || '').toUpperCase().trim();
    return (
      sym === 'USD/IDR' ||
      sym === 'USDIDR' ||
      sym === 'DXY' ||
      sym === 'DX-Y.NYB' ||
      sym === 'USD' ||
      sym === 'IDR' ||
      sym.endsWith('=X') ||
      sym.startsWith('CASH_')
    );
  }

  $: isFiatChart = isFiatChartTicker(activeAsset.ticker);

  $: assetClassHighlight = getAssetClassHighlight(activeAsset.ticker, activeAsset.market);

  $: srcMeta = getSourceMeta(activeAsset.ticker, activeAsset.market);
  $: tvChartUrl = getTradingViewChartUrl(activeAsset.ticker, activeAsset.market);

  // Fetch timeframe + candle interval chart series whenever selection changes
  $: if (activeAsset.ticker && timeframe && selectedInterval) {
    const reqKey = `${activeAsset.ticker}_${timeframe}_${selectedInterval}`;
    const expectedTf = timeframe.toUpperCase();
    activeReqKey = reqKey;
    timeframePoints = null;
    timeframeTimestamps = [];
    timeframeCandles = [];
    chartFearGreed = null;
    isTimeframeLoading = true;
    hoverIndex = null;
    isPinned = false;

    stockGridService
      .getMultiTimeframeChart(activeAsset.ticker, timeframe, false, selectedInterval)
      .then((res) => {
        const resTf = String(res?.timeframe || expectedTf).toUpperCase();
        if (activeReqKey === reqKey && resTf === expectedTf && res?.points && res.points.length > 0) {
          timeframePoints = res.points;
          timeframeTimestamps = res.timestamps || [];
          timeframeCandles = res.candles || [];
          chartFearGreed = res.fear_greed ?? null;
          hoverIndex = null;
          isPinned = false;
        }
      })
      .catch((e) => {
        console.warn("Timeframe chart fetch error:", e);
      })
      .finally(() => {
        if (activeReqKey === reqKey) {
          isTimeframeLoading = false;
        }
      });
  }

  // Keep displayed price aligned strictly to fetched 1L candle interval (no per-second tick drift).
  $: activePrice = (() => {
    if (timeframePoints && timeframePoints.length > 0) {
      return timeframePoints[timeframePoints.length - 1];
    }
    if (activeAsset.price > 0) return activeAsset.price;
    return 0;
  })();

  $: points = (() => {
    const base =
      timeframePoints && timeframePoints.length > 0
        ? [...timeframePoints]
        : activeAsset.sparkline && activeAsset.sparkline.length > 0
        ? [...activeAsset.sparkline]
        : [];
    return base.length > 0 ? base : [activeAsset.price || 100];
  })();

  $: candles = (() => {
    if (timeframeCandles && timeframeCandles.length > 0) {
      return timeframeCandles.map((c) => ({ ...c }));
    }
    if (points && points.length > 0) {
      return points.map((p, idx) => {
        const prevPrice = idx === 0 ? p : points[idx - 1];
        const open = prevPrice;
        const close = p;
        const high = Math.max(open, close) * 1.0008;
        const low = Math.min(open, close) * 0.9992;
        const ts = timeframeTimestamps && timeframeTimestamps[idx] ? timeframeTimestamps[idx] : Math.floor(Date.now() / 1000);
        return {
          time: ts,
          timestamp: ts,
          open,
          high,
          low,
          close,
          volume: 1000,
        };
      });
    }
    return [];
  })();

  $: activeChange = (() => {
    if (points && points.length >= 2 && points[0] > 0) {
      const startPrice = points[0];
      const currentPrice = points[points.length - 1];
      return Number((((currentPrice - startPrice) / startPrice) * 100).toFixed(2));
    }
    if (timeframe === '1D') {
      return activeAsset.change_pct ?? 0;
    }
    return 0;
  })();

  $: isPositive = activeChange >= 0;
  $: strokeColor = isPositive ? "#10B981" : "#EF4444";
  $: gradientId = `chartGrad_${activeAsset.ticker}`;

  $: overlayCloses = candles.length > 0 ? candles.map((c) => c.close) : points;
  $: smaBbData = calculateSMABollingerBands(overlayCloses, 20, 2.0, 50);

  // Dynamic scale calculation based on active chartType and enabled SMA + BB overlay
  $: minVal = (() => {
    let low =
      chartType === 'candlestick' && candles.length > 0
        ? Math.min(...candles.map((c) => c.low))
        : Math.min(...points);
    if (showBB) {
      for (const v of smaBbData.lower) if (v !== null && v < low) low = v;
    }
    if (showSMA) {
      for (const v of smaBbData.smaLine) if (v !== null && v < low) low = v;
    }
    return low;
  })();

  $: maxVal = (() => {
    let high =
      chartType === 'candlestick' && candles.length > 0
        ? Math.max(...candles.map((c) => c.high))
        : Math.max(...points);
    if (showBB) {
      for (const v of smaBbData.upper) if (v !== null && v > high) high = v;
    }
    if (showSMA) {
      for (const v of smaBbData.smaLine) if (v !== null && v > high) high = v;
    }
    return high;
  })();

  $: range = maxVal - minVal === 0 ? 1 : maxVal - minVal;

  const svgWidth = 1000;
  const svgHeight = 330;
  const paddingLeft = 20;
  const paddingRight = 88; // Space for right-hand price Y-axis labels
  const paddingTop = 25;
  const paddingBottom = 45; // Space for dynamic X-axis labels & tick notches
  const chartHeight = svgHeight - paddingTop - paddingBottom;
  const chartWidth = svgWidth - paddingLeft - paddingRight;
  $: chartBottomY = paddingTop + chartHeight;

  $: coords = points.map((val, idx) => {
    const x = paddingLeft + (idx / Math.max(1, points.length - 1)) * chartWidth;
    const y = paddingTop + chartHeight - ((val - minVal) / range) * chartHeight;
    return { x, y, val, idx };
  });

  $: lastCoord = coords.length > 0 ? coords[coords.length - 1] : null;

  // Candlestick SVG coordinates
  $: candleCoords = (() => {
    if (candles.length === 0) return [];
    const total = candles.length;
    const slotWidth = chartWidth / total;
    const candleWidth = Math.max(2, Math.min(16, slotWidth * 0.7));

    return candles.map((c, idx) => {
      const cx = paddingLeft + (idx + 0.5) * slotWidth;
      const highY = paddingTop + chartHeight - ((c.high - minVal) / range) * chartHeight;
      const lowY = paddingTop + chartHeight - ((c.low - minVal) / range) * chartHeight;
      const openY = paddingTop + chartHeight - ((c.open - minVal) / range) * chartHeight;
      const closeY = paddingTop + chartHeight - ((c.close - minVal) / range) * chartHeight;

      const isBullish = c.close >= c.open;
      const bodyTop = Math.min(openY, closeY);
      const bodyHeight = Math.max(2, Math.abs(closeY - openY));
      const color = isBullish ? '#10B981' : '#EF4444';

      return {
        idx,
        cx,
        slotWidth,
        candleWidth,
        highY,
        lowY,
        openY,
        closeY,
        bodyTop,
        bodyHeight,
        isBullish,
        color,
        raw: c,
      };
    });
  })();

  $: lastCandleCoord = candleCoords.length > 0 ? candleCoords[candleCoords.length - 1] : null;

  $: rsiSeries = calculateRSI(points, 14);
  $: maReversalData = calculateMovingAverageReversals(candles, maType, 21, 10, 252);
  $: smcData = calculateSMCSupportResistance(candles, 10, 10, 14, 0.15);

  function overlayX(idx: number): number {
    if (candles.length <= 1) return paddingLeft;
    if (chartType === 'candlestick') {
      const slot = chartWidth / candles.length;
      return paddingLeft + (idx + 0.5) * slot;
    }
    return paddingLeft + (idx / Math.max(1, candles.length - 1)) * chartWidth;
  }

  function overlayY(priceVal: number): number {
    const rawY = paddingTop + chartHeight - ((priceVal - minVal) / range) * chartHeight;
    return Math.max(paddingTop, Math.min(chartBottomY, rawY));
  }

  $: bbFillPathD = showBB
    ? buildOverlayBandFillPath(
        smaBbData.upper,
        smaBbData.lower,
        (idx) => overlayX(idx),
        (val) => paddingTop + chartHeight - ((val - minVal) / range) * chartHeight
      )
    : '';
  $: bbBasisPathD = showBB
    ? buildOverlayLinePath(
        smaBbData.basis,
        (idx) => overlayX(idx),
        (val) => paddingTop + chartHeight - ((val - minVal) / range) * chartHeight
      )
    : '';
  $: bbUpperPathD = showBB
    ? buildOverlayLinePath(
        smaBbData.upper,
        (idx) => overlayX(idx),
        (val) => paddingTop + chartHeight - ((val - minVal) / range) * chartHeight
      )
    : '';
  $: bbLowerPathD = showBB
    ? buildOverlayLinePath(
        smaBbData.lower,
        (idx) => overlayX(idx),
        (val) => paddingTop + chartHeight - ((val - minVal) / range) * chartHeight
      )
    : '';
  $: sma50PathD = showSMA
    ? buildOverlayLinePath(
        smaBbData.smaLine,
        (idx) => overlayX(idx),
        (val) => paddingTop + chartHeight - ((val - minVal) / range) * chartHeight
      )
    : '';

  $: pathD = (() => {
    if (coords.length === 0) return "";
    let d = `M ${coords[0].x} ${coords[0].y}`;
    for (let i = 1; i < coords.length; i++) {
      const prev = coords[i - 1];
      const curr = coords[i];
      const midX = (prev.x + curr.x) / 2;
      d += ` C ${midX} ${prev.y}, ${midX} ${curr.y}, ${curr.x} ${curr.y}`;
    }
    return d;
  })();

  $: fillD = (() => {
    if (coords.length === 0 || !pathD) return "";
    const bottomY = chartBottomY;
    return `${pathD} L ${coords[coords.length - 1].x} ${bottomY} L ${coords[0].x} ${bottomY} Z`;
  })();

  $: currentHoverPoint = hoverIndex !== null && coords[hoverIndex] ? coords[hoverIndex] : null;
  $: currentHoverCandle = hoverIndex !== null && candleCoords[hoverIndex] ? candleCoords[hoverIndex] : null;

  // Horizontal price reference levels (Y-axis)
  $: yLevels = [
    { ratio: 1.0, val: maxVal, label: $language === 'en' ? "High" : "Tinggi" },
    { ratio: 0.75, val: minVal + range * 0.75, label: "75%" },
    { ratio: 0.50, val: minVal + range * 0.50, label: $language === 'en' ? "Mid" : "Tengah" },
    { ratio: 0.25, val: minVal + range * 0.25, label: "25%" },
    { ratio: 0.0, val: minVal, label: $language === 'en' ? "Low" : "Rendah" },
  ];

  // Dynamic live X-axis ticks (Live client clock & timestamps, zero hardcoded dates)
  $: xTicks = (() => {
    if (!coords || coords.length === 0) return [];
    const ratios = [0.0, 0.25, 0.50, 0.75, 1.0];
    const nowSec = Math.floor(Date.now() / 1000);
    const curYear = new Date().getFullYear();
    const jan1Sec = Math.floor(new Date(curYear, 0, 1).getTime() / 1000);

    return ratios.map((ratio) => {
      const idx = Math.min(coords.length - 1, Math.round(ratio * (coords.length - 1)));
      const x = coords[idx]?.x ?? (paddingLeft + ratio * chartWidth);

      let rawTs = timeframeTimestamps && timeframeTimestamps[idx];
      if (!rawTs) {
        // Dynamic sliding window from client clock: time is running (zero hardcoded strings)
        if (timeframe === '1D') {
          rawTs = nowSec - Math.floor((1 - ratio) * 86400);
        } else if (timeframe === '1W') {
          rawTs = nowSec - Math.floor((1 - ratio) * 7 * 86400);
        } else if (timeframe === '1M') {
          rawTs = nowSec - Math.floor((1 - ratio) * 30 * 86400);
        } else if (timeframe === 'YTD') {
          rawTs = jan1Sec + Math.floor(ratio * (nowSec - jan1Sec));
        } else if (timeframe === '1Y') {
          rawTs = nowSec - Math.floor((1 - ratio) * 365 * 86400);
        } else if (timeframe === '3Y') {
          rawTs = nowSec - Math.floor((1 - ratio) * 3 * 365 * 86400);
        } else {
          rawTs = nowSec - Math.floor((1 - ratio) * 5 * 365 * 86400);
        }
      }

      const d = new Date(rawTs * 1000);
      let label = "";
      if (timeframe === '1D') {
        label = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false });
      } else if (timeframe === '1W' || timeframe === '1M') {
        label = d.toLocaleDateString('id-ID', { day: 'numeric', month: 'short' });
      } else if (timeframe === 'YTD') {
        label = d.toLocaleDateString('id-ID', { month: 'short' });
      } else if (timeframe === '1Y') {
        label = d.toLocaleDateString('id-ID', { month: 'short', year: '2-digit' });
      } else {
        label = d.toLocaleDateString('id-ID', { year: 'numeric' });
      }

      const anchor = ratio === 0.0 ? "start" : ratio === 1.0 ? "end" : "middle";
      return { x, label, anchor };
    });
  })();

  function formatYPrice(val: number, cur: string): string {
    if (cur === "%") {
      return `${val.toFixed(2)}%`;
    }
    if (cur === "IDR") {
      const isWhole = Number.isInteger(val) || Math.round(val) === val;
      return `Rp ${val.toLocaleString("id-ID", {
        minimumFractionDigits: isWhole ? 0 : 2,
        maximumFractionDigits: 2,
      })}`;
    }
    const sym = "$ ";
    return `${sym}${val.toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })}`;
  }

  function formatXCoord(idx: number): string {
    const rawTs = timeframeTimestamps && timeframeTimestamps[idx];
    if (rawTs) {
      const d = new Date(rawTs * 1000);
      if (timeframe === '1D') {
        return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false }) + ' WITA';
      } else if (timeframe === '1W' || timeframe === '1M') {
        const dateStr = d.toLocaleDateString('id-ID', { day: 'numeric', month: 'short' });
        const timeStr = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false });
        return `${dateStr}, ${timeStr} WITA`;
      } else if (timeframe === 'YTD') {
        return d.toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' });
      } else {
        return d.toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' });
      }
    }
    if (timeframe === '1D') {
      return `Pukul 10:${String(idx * 5 % 60).padStart(2, '0')} WITA`;
    }
    return `Sesi #${idx + 1}`;
  }

  function getCandlePeriodShort(tf: TimeframeOption): string {
    return selectedInterval || DEFAULT_INTERVAL[tf] || '5m';
  }

  function getCandlePeriodLabel(tf: TimeframeOption): string {
    const isEn = $language === 'en';
    const itv = getCandlePeriodShort(tf);
    switch (itv) {
      case '1m': return isEn ? '1 Minute' : '1 Menit';
      case '5m': return isEn ? '5 Minutes' : '5 Menit';
      case '15m': return isEn ? '15 Minutes' : '15 Menit';
      case '30m': return isEn ? '30 Minutes' : '30 Menit';
      case '1h': return isEn ? '1 Hour' : '1 Jam';
      case '1D': return isEn ? '1 Day' : '1 Hari';
      case '1W': return isEn ? '1 Week' : '1 Minggu';
      case '1M': return isEn ? '1 Month' : '1 Bulan';
      default: return itv;
    }
  }

  function formatCandleXCoord(idx: number, rawTimestamp?: number): string {
    const rawTs = rawTimestamp || (timeframeTimestamps && timeframeTimestamps[idx]);
    if (!rawTs) {
      if (timeframe === '1D') {
        return $language === 'en'
          ? `10:${String(idx * 5 % 60).padStart(2, '0')} WITA`
          : `Pukul 10:${String(idx * 5 % 60).padStart(2, '0')} WITA`;
      }
      return $language === 'en' ? `Bar #${idx + 1}` : `Batang #${idx + 1}`;
    }
    const d = new Date(rawTs * 1000);
    if (timeframe === '1D') {
      return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false }) + ' WITA';
    }
    if (timeframe === '1W') {
      const dateStr = d.toLocaleDateString('id-ID', { day: 'numeric', month: 'short' });
      const timeStr = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false });
      return `${dateStr}, ${timeStr} WITA`;
    }
    if (timeframe === '1M' || timeframe === 'YTD') {
      return d.toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' });
    }
    if (timeframe === '1Y' || timeframe === '3Y') {
      const dateStr = d.toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' });
      return `Pekan ${dateStr}`;
    }
    return d.toLocaleDateString('id-ID', { month: 'long', year: 'numeric' });
  }

  function handlePointSelect(idx: number) {
    if (hoverIndex === idx && isPinned) {
      isPinned = false;
      hoverIndex = null;
    } else {
      hoverIndex = idx;
      isPinned = true;
    }
  }
</script>

<div id="marketHeroChartSection" class={compactSpacing ? "w-full" : "w-full mb-8"}>
  <div class={$$slots['right-panel'] ? "grid grid-cols-1 xl:grid-cols-12 gap-5 items-start" : ""}>
    <div
      class={$$slots['right-panel']
        ? "xl:col-span-8 min-w-0 bg-[#0A0E17] border border-white/10 rounded p-4 md:p-5 relative overflow-hidden shadow-2xl"
        : "bg-[#0A0E17] border border-white/10 rounded p-4 md:p-5 relative overflow-hidden shadow-2xl"}
    >
    
    <!-- Unified Top Bar: Asset Icon, Live Price & Dynamic Return (Left) + Timeframe Selector & Refresh (Right) -->
    <div class="flex flex-wrap items-center justify-between gap-3 mb-4 pb-3 border-b border-white/5">
      <div class="flex items-center gap-2.5 sm:gap-3 flex-wrap min-w-0 w-full sm:w-auto">
        <span class="text-2xl sm:text-3xl select-none shrink-0">
          {activeAsset.ticker === 'IHSG' ? '🇮🇩' : activeAsset.ticker === 'SPX' ? '🇺🇸' : activeAsset.ticker === 'BTC' ? '₿' : activeAsset.ticker === 'US10Y' ? '🏦' : (activeAsset.ticker === 'USD/IDR' || activeAsset.ticker === 'USDIDR' ? '💵' : '🪙')}
        </span>
        <span class={`inline-flex items-center text-xs font-mono font-bold px-2.5 py-1 rounded border whitespace-nowrap shrink-0 max-w-full ${assetClassHighlight.cls}`}>
          {assetClassHighlight.label}
        </span>
        <div class="flex flex-wrap items-center gap-2 min-w-0 max-w-full">
          <span class="font-outfit font-extrabold text-2xl md:text-3xl text-white tracking-tight whitespace-nowrap">
            {formatYPrice(activePrice, activeAsset.currency)}
          </span>
          <span
            class={`text-xs sm:text-sm font-semibold inline-flex items-center gap-1 px-2.5 py-0.5 rounded whitespace-nowrap shrink-0 max-w-full ${
              isPositive
                ? "text-emerald-400 bg-emerald-500/10 border border-emerald-500/20"
                : "text-rose-400 bg-rose-500/10 border border-rose-500/20"
            }`}
          >
            {#if isPositive}
              <TrendUp size={14} weight="bold" />
              +{activeChange.toFixed(2)}%
            {:else}
              <TrendDown size={14} weight="bold" />
              {activeChange.toFixed(2)}%
            {/if}
          </span>
          {#if chartFearGreed && !isFiatChart}
            <span
              title={$language === 'en' ? 'Market Sentiment' : 'Sentimen Pasar'}
              class={`inline-flex items-center text-[11px] font-mono font-semibold px-2.5 py-0.5 rounded border whitespace-nowrap shrink-0 max-w-full ${getFearGreedBadgeClass(chartFearGreed.zone)}`}
            >
              {formatFearGreedText(chartFearGreed)}
            </span>
          {/if}
        </div>
      </div>

      <!-- Timeframe Selector + Chart Type Switcher + Force Refresh Action -->
      <div class="w-full sm:w-auto flex flex-wrap items-center justify-start sm:justify-end gap-2 sm:ml-auto">
        <!-- Dual-Mode Switcher: Ikon Murni -->
        <div class="flex items-center bg-slate-950/80 p-1 rounded border border-white/5">
          <button
            type="button"
            title={$language === 'en' ? 'Candlestick chart' : 'Grafik candlestick'}
            aria-label={$language === 'en' ? 'Candlestick chart' : 'Grafik candlestick'}
            on:click={() => (chartType = 'candlestick')}
            class={`p-2 rounded transition-all cursor-pointer flex items-center justify-center ${
              chartType === 'candlestick'
                ? "bg-[#E1242E] text-white shadow-sm"
                : "text-slate-400 hover:text-white hover:bg-slate-800/60"
            }`}
          >
            <ChartBar size={15} weight="bold" />
          </button>
          <button
            type="button"
            title={$language === 'en' ? 'Line area chart' : 'Grafik garis area'}
            aria-label={$language === 'en' ? 'Line area chart' : 'Grafik garis area'}
            on:click={() => (chartType = 'line')}
            class={`p-2 rounded transition-all cursor-pointer flex items-center justify-center ${
              chartType === 'line'
                ? "bg-[#E1242E] text-white shadow-sm"
                : "text-slate-400 hover:text-white hover:bg-slate-800/60"
            }`}
          >
            <ChartLineUp size={15} weight="bold" />
          </button>
        </div>

        <!-- Dropdown Durasi 1 Batang Candle (1L) -->
        <label class="flex items-center gap-1 px-2.5 py-1.5 rounded bg-slate-950/80 border border-white/5 text-[11px] font-mono text-slate-300 select-none cursor-pointer">
          <span class="text-slate-500 font-semibold">1L:</span>
          <select
            bind:value={selectedInterval}
            aria-label={$language === 'en' ? 'Candle interval duration' : 'Durasi per batang candle'}
            class="bg-transparent text-amber-400 font-bold focus:outline-none cursor-pointer pr-1"
          >
            {#each availableIntervals as opt}
              <option value={opt} class="bg-[#0A0E17] text-white">{opt}</option>
            {/each}
          </select>
        </label>

        <div class="flex items-center gap-1 bg-slate-950/80 p-1 rounded border border-white/5 overflow-x-auto max-w-full">
          {#each timeframes as tf}
            <button
              type="button"
              on:click={() => selectTimeframe(tf)}
              class={`px-3 py-1.5 text-xs font-bold rounded transition-all cursor-pointer ${
                timeframe === tf
                  ? "bg-[#E1242E] text-white shadow-sm"
                  : "text-slate-400 hover:text-white hover:bg-slate-800/60"
              }`}
            >
              {tf}
            </button>
          {/each}
        </div>
      </div>
    </div>

    <!-- SVG Clean Canvas (No Static X-Axis Clutter, Dynamic X & Y on Hover/Click) -->
    <div class="relative w-full h-72 sm:h-80 md:h-[340px] select-none">
      <svg
        role="img"
        aria-label={`Grafik Pergerakan ${activeAsset.name}`}
        viewBox={`0 0 ${svgWidth} ${svgHeight}`}
        class="w-full h-full overflow-visible"
        on:mouseleave={() => { if (!isPinned) hoverIndex = null; }}
      >
        <defs>
          <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color={strokeColor} stop-opacity="0.32" />
            <stop offset="100%" stop-color={strokeColor} stop-opacity="0.0" />
          </linearGradient>
        </defs>

        <!-- Y-Axis Reference Horizontal Grid Lines & Price Labels -->
        {#each yLevels as lvl}
          {@const lineY = paddingTop + (1.0 - lvl.ratio) * chartHeight}
          <line
            x1={paddingLeft}
            y1={lineY}
            x2={svgWidth - paddingRight}
            y2={lineY}
            stroke="#334155"
            stroke-dasharray="3 4"
            stroke-opacity="0.35"
          />
          <text
            x={svgWidth - paddingRight + 10}
            y={lineY + 4.5}
            fill="#CBD5E1"
            font-size="13"
            font-weight="600"
            font-family="monospace"
            text-anchor="start"
            class="select-none fill-slate-300 font-semibold"
          >
            {formatYPrice(lvl.val, activeAsset.currency)}
          </text>
        {/each}

        {#if showSMC && candles.length >= 8}
          <!-- MindRisk SMC High-Probability Institutional S&R & Liquidity Pools -->
          <g class="pointer-events-none">
            {#each smcData.liquidityBoxes as bx}
              {@const bxX = overlayX(bx.left)}
              {@const bxW = Math.max(4, overlayX(bx.right) - bxX)}
              {@const bxTopY = overlayY(bx.top)}
              {@const bxBotY = overlayY(bx.bottom)}
              <rect
                x={bxX}
                y={Math.min(bxTopY, bxBotY)}
                width={bxW}
                height={Math.max(2, Math.abs(bxBotY - bxTopY))}
                fill={bx.isBsl
                  ? bx.isFresh
                    ? 'rgba(239, 68, 68, 0.16)'
                    : 'rgba(239, 68, 68, 0.04)'
                  : bx.isFresh
                  ? 'rgba(59, 130, 246, 0.16)'
                  : 'rgba(59, 130, 246, 0.04)'}
                stroke={bx.isBsl ? '#EF4444' : '#3B82F6'}
                stroke-opacity={bx.isFresh ? 0.85 : 0.25}
                stroke-width="1"
                stroke-dasharray={bx.isFresh ? undefined : '3 3'}
              />
            {/each}
            {#each smcData.srLines as ln}
              {@const ly = overlayY(ln.level)}
              <line
                x1={overlayX(ln.x1)}
                y1={ly}
                x2={overlayX(ln.x2)}
                y2={ly}
                stroke={ln.isSupport ? '#10B981' : '#EF4444'}
                stroke-opacity={ln.isFresh ? 0.9 : 0.28}
                stroke-width={ln.isFresh ? 2 : 1}
                stroke-dasharray={ln.isFresh ? undefined : '4 3'}
              />
            {/each}
          </g>
        {/if}

        {#if showBB || showSMA}
          <g class="pointer-events-none">
            {#if showBB}
              {#if bbFillPathD}
                <path d={bbFillPathD} fill="rgba(59, 130, 246, 0.08)" />
              {/if}
              {#if bbUpperPathD}
                <path d={bbUpperPathD} fill="none" stroke="#EF4444" stroke-width="1" stroke-linecap="round" />
              {/if}
              {#if bbLowerPathD}
                <path d={bbLowerPathD} fill="none" stroke="#22C55E" stroke-width="1" stroke-linecap="round" />
              {/if}
              {#if bbBasisPathD}
                <path d={bbBasisPathD} fill="none" stroke="#3B82F6" stroke-width="1" stroke-linecap="round" />
              {/if}
            {/if}
            {#if showSMA && sma50PathD}
              <path d={sma50PathD} fill="none" stroke="#F97316" stroke-width="2" stroke-linecap="round" />
            {/if}
          </g>
        {/if}

        {#if chartType === 'candlestick'}
          <!-- Native Candlestick Rendering: Wicks and Bodies -->
          <g class={`transition-opacity duration-200 ${isTimeframeLoading ? 'opacity-40 animate-pulse' : 'opacity-100'}`}>
            {#each candleCoords as c}
              <!-- Upper and lower wick -->
              <line
                x1={c.cx}
                y1={c.highY}
                x2={c.cx}
                y2={c.lowY}
                stroke={c.color}
                stroke-width="1.5"
                stroke-linecap="round"
              />
              <!-- Candlestick real body -->
              <rect
                x={c.cx - c.candleWidth / 2}
                y={c.bodyTop}
                width={c.candleWidth}
                height={c.bodyHeight}
                fill={c.color}
                stroke={c.color}
                stroke-width="1"
                rx="1"
              />
            {/each}
          </g>
        {:else}
          <!-- Gradient Area Fill under Curve -->
          {#if fillD}
            <path
              d={fillD}
              fill={`url(#${gradientId})`}
              class={`transition-all duration-300 ${isTimeframeLoading ? 'opacity-30' : 'opacity-100'}`}
            />
          {/if}

          <!-- Main Smooth Sparkline Stroke -->
          {#if pathD}
            <path
              d={pathD}
              fill="none"
              stroke={strokeColor}
              stroke-width="2.5"
              stroke-linecap="round"
              stroke-linejoin="round"
              class={`transition-all duration-300 ${isTimeframeLoading ? 'opacity-40 animate-pulse' : 'opacity-100'}`}
            />
          {/if}
        {/if}

        <!-- Dynamic On-Demand X and Y Crosshair -->
        {#if chartType === 'candlestick' && currentHoverCandle}
          <g>
            <!-- Vertical Line: Sumbu X Waktu / Tanggal -->
            <line
              x1={currentHoverCandle.cx}
              y1={paddingTop}
              x2={currentHoverCandle.cx}
              y2={paddingTop + chartHeight}
              stroke="#94A3B8"
              stroke-width="1.5"
              stroke-dasharray="3 3"
              stroke-opacity="0.8"
            />
            <!-- Horizontal Line: Sumbu Y Tingkat Harga Close -->
            <line
              x1={paddingLeft}
              y1={currentHoverCandle.closeY}
              x2={svgWidth - paddingRight}
              y2={currentHoverCandle.closeY}
              stroke="#94A3B8"
              stroke-width="1.5"
              stroke-dasharray="3 3"
              stroke-opacity="0.8"
            />
            <!-- Highlight Coordinate Marker Dot -->
            <circle
              cx={currentHoverCandle.cx}
              cy={currentHoverCandle.closeY}
              r="6"
              fill={currentHoverCandle.color}
              opacity="0.5"
            />
            <circle
              cx={currentHoverCandle.cx}
              cy={currentHoverCandle.closeY}
              r="4"
              fill="#FFFFFF"
              stroke={currentHoverCandle.color}
              stroke-width="2.5"
            />
          </g>
        {:else if chartType === 'line' && currentHoverPoint}
          <g>
            <!-- Vertical Line: Sumbu X Waktu / Tanggal -->
            <line
              x1={currentHoverPoint.x}
              y1={paddingTop}
              x2={currentHoverPoint.x}
              y2={paddingTop + chartHeight}
              stroke="#94A3B8"
              stroke-width="1.5"
              stroke-dasharray="3 3"
              stroke-opacity="0.8"
            />
            <!-- Horizontal Line: Sumbu Y Tingkat Harga -->
            <line
              x1={paddingLeft}
              y1={currentHoverPoint.y}
              x2={svgWidth - paddingRight}
              y2={currentHoverPoint.y}
              stroke="#94A3B8"
              stroke-width="1.5"
              stroke-dasharray="3 3"
              stroke-opacity="0.8"
            />
            <!-- Highlight Coordinate Marker Dot -->
            <circle
              cx={currentHoverPoint.x}
              cy={currentHoverPoint.y}
              r="6"
              fill={strokeColor}
              opacity="0.5"
            />
            <circle
              cx={currentHoverPoint.x}
              cy={currentHoverPoint.y}
              r="4"
              fill="#FFFFFF"
              stroke={strokeColor}
              stroke-width="2.5"
            />
          </g>
        {:else if chartType === 'candlestick' && lastCandleCoord}
          <!-- Real-Time Pulsing Head on Current Candle -->
          <g class="transition-all duration-300">
            <circle
              cx={lastCandleCoord.cx}
              cy={lastCandleCoord.closeY}
              r="7"
              fill={lastCandleCoord.color}
              opacity="0.4"
              class="animate-ping"
            />
            <circle
              cx={lastCandleCoord.cx}
              cy={lastCandleCoord.closeY}
              r="4.5"
              fill="#FFFFFF"
              stroke={lastCandleCoord.color}
              stroke-width="2.5"
            />
          </g>
        {:else if chartType === 'line' && lastCoord}
          <!-- Real-Time Pulsing Head on Current Market Price -->
          <g class="transition-all duration-300">
            <circle
              cx={lastCoord.x}
              cy={lastCoord.y}
              r="7"
              fill={strokeColor}
              opacity="0.4"
              class="animate-ping"
            />
            <circle
              cx={lastCoord.x}
              cy={lastCoord.y}
              r="4.5"
              fill="#FFFFFF"
              stroke={strokeColor}
              stroke-width="2.5"
            />
          </g>
        {/if}

        <!-- X-Axis Baseline Grid Line & Dynamic Tick Labels [Live Real-Time Clock] -->
        <line
          x1={paddingLeft}
          y1={chartBottomY}
          x2={svgWidth - paddingRight}
          y2={chartBottomY}
          stroke="#334155"
          stroke-opacity="0.6"
          stroke-width="1"
        />

        {#each xTicks as tick}
          <!-- Tick notch -->
          <line
            x1={tick.x}
            y1={chartBottomY}
            x2={tick.x}
            y2={chartBottomY + 4}
            stroke="#475569"
            stroke-width="1.5"
          />
          <!-- Dynamic Time Label -->
          <text
            x={tick.x}
            y={chartBottomY + 18}
            fill="#94A3B8"
            font-size="11"
            font-weight="600"
            font-family="monospace"
            text-anchor={tick.anchor}
            class="select-none fill-slate-400 font-semibold text-[11px]"
          >
            {tick.label}
          </text>
        {/each}

        <!-- Invisible Interactive Hitbox Strips for Hover & Click -->
        {#if chartType === 'candlestick'}
          {#each candleCoords as c, idx}
            <rect
              role="presentation"
              x={c.cx - c.slotWidth / 2}
              y={paddingTop}
              width={c.slotWidth}
              height={chartHeight}
              fill="transparent"
              class="cursor-crosshair"
              on:mouseenter={() => { if (!isPinned) hoverIndex = idx; }}
              on:click={() => handlePointSelect(idx)}
            />
          {/each}
        {:else}
          {#each coords as pt, idx}
            {@const colW = chartWidth / coords.length}
            <rect
              role="presentation"
              x={pt.x - colW / 2}
              y={paddingTop}
              width={colW}
              height={chartHeight}
              fill="transparent"
              class="cursor-crosshair"
              on:mouseenter={() => { if (!isPinned) hoverIndex = idx; }}
              on:click={() => handlePointSelect(idx)}
            />
          {/each}
        {/if}
      </svg>

      <!-- Floating Rich Coordinate Tooltip -->
      {#if chartType === 'candlestick' && currentHoverCandle}
        {@const c = currentHoverCandle}
        {@const barChange = c.raw.open > 0 ? ((c.raw.close - c.raw.open) / c.raw.open) * 100 : 0}
        <div
          class="absolute pointer-events-none bg-slate-950/95 border border-slate-700/90 rounded px-3.5 py-2.5 shadow-2xl text-xs font-mono text-white transition-all backdrop-blur-md z-20 min-w-[210px]"
          style={`left: ${Math.min(Math.max(14, (c.cx / svgWidth) * 100), 80)}%; top: 10%; transform: translate(-50%, 0);`}
        >
          <!-- Time Header -->
          <div class="flex items-center justify-between text-[11px] text-slate-400 mb-2 pb-1.5 border-b border-slate-800">
            <div class="flex items-center gap-1.5">
              <Clock size={12} class="text-[#E1242E]" />
              <span>{formatCandleXCoord(c.idx, c.raw.time)}</span>
            </div>
            <div class="flex items-center gap-1.5">
              <span class="text-[9px] font-mono px-1.5 py-0.2 rounded bg-slate-800 text-amber-400 border border-slate-700/60 font-semibold">
                1L: {selectedInterval}
              </span>
              <span class={`font-bold px-1.5 py-0.2 rounded text-[10px] ${barChange >= 0 ? 'bg-emerald-500/10 text-emerald-400' : 'bg-rose-500/10 text-rose-400'}`}>
                {barChange >= 0 ? '+' : ''}{barChange.toFixed(2)}%
              </span>
            </div>
          </div>

          <!-- 4-Grid OHLC breakdown -->
          <div class="grid grid-cols-2 gap-x-3 gap-y-1 text-[11px] mb-1.5">
            <div class="flex items-center justify-between">
              <span class="text-slate-500 font-semibold">Open:</span>
              <span class="text-slate-200 font-bold">{formatYPrice(c.raw.open, activeAsset.currency)}</span>
            </div>
            <div class="flex items-center justify-between">
              <span class="text-slate-500 font-semibold">High:</span>
              <span class="text-emerald-400 font-bold">{formatYPrice(c.raw.high, activeAsset.currency)}</span>
            </div>
            <div class="flex items-center justify-between">
              <span class="text-slate-500 font-semibold">Low:</span>
              <span class="text-rose-400 font-bold">{formatYPrice(c.raw.low, activeAsset.currency)}</span>
            </div>
            <div class="flex items-center justify-between">
              <span class="text-slate-500 font-semibold">Close:</span>
              <span class="text-white font-bold">{formatYPrice(c.raw.close, activeAsset.currency)}</span>
            </div>
          </div>

          {#if c.raw.volume && c.raw.volume > 0}
            <div class="flex items-center justify-between text-[10px] text-slate-400 pt-1 border-t border-slate-800/80">
              <span class="text-slate-500">Vol:</span>
              <span>{c.raw.volume.toLocaleString('id-ID')}</span>
            </div>
          {/if}

          <!-- Interaction Hint -->
          <div class="text-[9px] text-slate-500 mt-1.5 flex items-center gap-1">
            <span>{isPinned ? ($language === 'en' ? "📌 Candle Locked [Click to release]" : "📌 Batang Terkunci [Klik untuk lepas]") : ($language === 'en' ? "Hover or click candle" : "Geser kursor atau klik batang")}</span>
          </div>
        </div>
      {:else if chartType === 'line' && currentHoverPoint}
        {@const deltaBase = points[0] > 0 ? ((currentHoverPoint.val - points[0]) / points[0]) * 100 : 0}
        <div
          class="absolute pointer-events-none bg-slate-950/95 border border-slate-700/90 rounded px-3.5 py-2.5 shadow-2xl text-xs font-mono text-white transition-all backdrop-blur-md z-20"
          style={`left: ${Math.min(Math.max(12, (currentHoverPoint.x / svgWidth) * 100), 82)}%; top: 12%; transform: translate(-50%, 0);`}
        >
          <!-- X Coordinate: Waktu / Tanggal -->
          <div class="flex items-center gap-1.5 text-[11px] text-slate-400 mb-1">
            <Clock size={12} class="text-[#E1242E]" />
            <span>{formatXCoord(currentHoverPoint.idx)}</span>
          </div>

          <!-- Y Coordinate: Tingkat Harga -->
          <div class="text-base font-bold text-white tracking-tight flex items-baseline gap-2">
            <span>{formatYPrice(currentHoverPoint.val, activeAsset.currency)}</span>
            <span class={`text-[11px] font-semibold ${deltaBase >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
              {deltaBase >= 0 ? "+" : ""}{deltaBase.toFixed(2)}%
            </span>
          </div>

          <!-- Interaction Hint -->
          <div class="text-[9px] text-slate-500 mt-1 flex items-center gap-1">
            <span>{isPinned ? ($language === 'en' ? "📌 Point Locked [Click to release]" : "📌 Titik Terkunci [Klik untuk lepas]") : ($language === 'en' ? "Hover or click point" : "Geser kursor atau klik titik")}</span>
          </div>
        </div>
      {/if}

      <!-- Solo Floating TradingView Button (20% Larger & Hugging Chart Curve) -->
      <a
        href={tvChartUrl}
        target="_blank"
        rel="noopener noreferrer"
        title={$language === 'en' ? `Open Live ${activeAsset.ticker} Chart on TradingView` : `Buka Live Chart ${activeAsset.ticker} di TradingView`}
        class="absolute bottom-9 left-1.5 sm:bottom-10 sm:left-2 z-30 w-[53px] h-[53px] sm:w-[58px] sm:h-[58px] rounded-full bg-slate-950/90 hover:bg-slate-900 border border-slate-700/80 hover:border-blue-400 shadow-2xl backdrop-blur-md flex items-center justify-center transition-all duration-200 hover:scale-105 active:scale-95 no-underline cursor-pointer p-1.5 select-none group"
      >
        <img
          src="/assets/logos/tradingview-logo.webp"
          alt="TradingView Chart"
          class="w-full h-full object-contain filter drop-shadow-sm select-none pointer-events-none group-hover:scale-105 transition-transform"
        />
      </a>
    </div>

    <!-- Compact Technical Indicator Toggle Bar + Stacked Sub-Panes Below Price Chart -->
    <div class="mt-2 pt-2.5 border-t border-white/5 flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono">
      <div class="flex flex-wrap items-center gap-1.5">
        <span class="text-slate-500 mr-1">{$language === 'en' ? 'Indicators:' : 'Indikator:'}</span>
        <button
          type="button"
          on:click={() => (showSMC = !showSMC)}
          class={`px-2.5 py-1 rounded border transition-all cursor-pointer ${
            showSMC
              ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30 font-semibold'
              : 'bg-slate-950/70 text-slate-500 border-white/5 hover:text-slate-300'
          }`}
        >
          SMC S&amp;R
        </button>
        <button
          type="button"
          on:click={() => (showSMA = !showSMA)}
          class={`px-2.5 py-1 rounded border transition-all cursor-pointer ${
            showSMA
              ? 'bg-orange-500/10 text-orange-300 border-orange-500/30 font-semibold'
              : 'bg-slate-950/70 text-slate-500 border-white/5 hover:text-slate-300'
          }`}
        >
          SMA
        </button>
        <button
          type="button"
          on:click={() => (showBB = !showBB)}
          class={`px-2.5 py-1 rounded border transition-all cursor-pointer ${
            showBB
              ? 'bg-blue-500/10 text-blue-300 border-blue-500/30 font-semibold'
              : 'bg-slate-950/70 text-slate-500 border-white/5 hover:text-slate-300'
          }`}
        >
          BB
        </button>
        <button
          type="button"
          on:click={() => (showRSI = !showRSI)}
          class={`px-2.5 py-1 rounded border transition-all cursor-pointer ${
            showRSI
              ? 'bg-sky-500/10 text-sky-300 border-sky-500/30 font-semibold'
              : 'bg-slate-950/70 text-slate-500 border-white/5 hover:text-slate-300'
          }`}
        >
          RSI (14)
        </button>
        <button
          type="button"
          on:click={() => (showMAReversal = !showMAReversal)}
          class={`px-2.5 py-1 rounded border transition-all cursor-pointer ${
            showMAReversal
              ? 'bg-amber-500/10 text-amber-300 border-amber-500/30 font-semibold'
              : 'bg-slate-950/70 text-slate-500 border-white/5 hover:text-slate-300'
          }`}
        >
          MA Reversals
        </button>
      </div>

      <div class="flex flex-wrap items-center gap-3">
        {#if showBB || showSMA}
          <div class="flex flex-wrap items-center gap-2.5 text-[10px] text-slate-400">
            {#if showBB}
              <span class="inline-flex items-center gap-1"><span class="w-2.5 h-2.5 bg-blue-500 shrink-0"></span><span>BB 20</span></span>
              <span class="inline-flex items-center gap-1"><span class="w-2.5 h-2.5 bg-red-500 shrink-0"></span><span>Upper</span></span>
              <span class="inline-flex items-center gap-1"><span class="w-2.5 h-2.5 bg-green-500 shrink-0"></span><span>Lower</span></span>
            {/if}
            {#if showSMA}
              <span class="inline-flex items-center gap-1"><span class="w-2.5 h-2.5 bg-orange-500 shrink-0"></span><span>SMA 50</span></span>
            {/if}
          </div>
        {/if}

        {#if showMAReversal}
          <div class="flex items-center gap-1 bg-slate-950/80 px-2 py-1 rounded border border-white/5">
            <span class="text-slate-500 text-[10px]">MA (21):</span>
            {#each maTypes as mt}
              <button
                type="button"
                on:click={() => (maType = mt)}
                class={`px-1.5 py-0.5 rounded text-[10px] cursor-pointer transition-colors ${
                  maType === mt ? 'bg-slate-800 text-amber-300 font-bold' : 'text-slate-500 hover:text-slate-300'
                }`}
              >
                {mt}
              </button>
            {/each}
          </div>
        {/if}
      </div>
    </div>

    {#if !$$slots['right-panel']}
      <ChartIndicatorSubPanes
        {showRSI}
        {showMAReversal}
        {rsiSeries}
        maReversal={maReversalData}
        totalBars={candles.length}
        {chartType}
        {hoverIndex}
        {svgWidth}
        {paddingLeft}
        {paddingRight}
        {chartWidth}
      />
    {/if}

    <!-- Authoritative Data Source Attribution Footer (Clickable Text Link) -->
    <div class="mt-3 pt-2.5 border-t border-white/5 flex flex-wrap items-center justify-between gap-2 text-[10px] text-slate-500 font-mono select-none">
      <div class="flex items-center gap-1.5">
        <span class="text-slate-400 font-medium">{$language === 'en' ? 'Source:' : 'Sumber:'}</span>
        {#if !srcMeta.hideLink && srcMeta.url}
          <a
            href={srcMeta.url}
            target="_blank"
            rel="noopener noreferrer"
            class="text-slate-300 hover:text-amber-400 font-semibold transition-colors inline-flex items-center gap-1 hover:underline"
            title={$language === 'en' ? `Open official ${srcMeta.portal} portal` : `Buka portal resmi ${srcMeta.portal}`}
          >
            <span>{srcMeta.name}</span>
            <ArrowUpRight size={11} class="text-slate-400" />
          </a>
        {:else}
          <span class="text-slate-300 font-semibold">{srcMeta.name}</span>
        {/if}
      </div>
      <div class="flex items-center gap-2">
        <span class="text-emerald-400/90 font-bold">1L: {selectedInterval} · {timeframe}</span>
      </div>
    </div>

    </div>

    {#if $$slots['right-panel']}
      <div class="xl:col-span-4 w-full">
        <slot name="right-panel" />
      </div>
    {/if}
  </div>

  {#if $$slots['right-panel'] && (showRSI || showMAReversal) && candles.length >= 3}
    <div class="mt-4 bg-[#0A0E17] border border-white/10 rounded px-4 pb-4 pt-1 shadow-xl">
      <ChartIndicatorSubPanes
        {showRSI}
        {showMAReversal}
        {rsiSeries}
        maReversal={maReversalData}
        totalBars={candles.length}
        {chartType}
        {hoverIndex}
        {svgWidth}
        {paddingLeft}
        {paddingRight}
        {chartWidth}
      />
    </div>
  {/if}

  {#if $$slots['below-chart']}
    <div class="mt-8">
      <slot name="below-chart" />
    </div>
  {/if}

  <!-- Real-Time World Commodities Visual SVG Grid -->
  {#if showCommoditiesGrid && activeAsset.ticker === 'XAU'}
    <WorldCommoditiesChartGrid selectedTimeframe={hasManualTimeframe ? timeframe : '1D'} />
  {/if}
</div>
