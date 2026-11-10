<script lang="ts">
  import { t } from '../../lib/i18n';
  import type { MarketBarometerItem } from '../../models/stockGrid.types';
  import { isConnected, marketTicks } from '../../controllers/marketStreamController';
  import { stockGridService } from '../../services/stockGridService';
  import WorldCommoditiesChartGrid from './WorldCommoditiesChartGrid.svelte';
  import { TrendUp, TrendDown, ChartLineUp, Clock, Calendar, CaretRight, ArrowClockwise } from 'phosphor-svelte';

  export let barometerItems: MarketBarometerItem[] = [];
  export let selectedTicker: string = 'IHSG';

  const timeframes = ['1D', '1W', '1M', 'YTD', '1Y', '3Y', '5Y'] as const;
  type TimeframeOption = typeof timeframes[number];
  let timeframe: TimeframeOption = '1D';

  let hoverIndex: number | null = null;
  let isPinned: boolean = false;
  let timeframePoints: number[] | null = null;
  let timeframeTimestamps: number[] = [];
  let isRefreshing: boolean = false;
  let isTimeframeLoading: boolean = false;
  let activeReqKey: string = '';

  async function forceRefreshChart() {
    if (isRefreshing || !activeAsset.ticker) return;
    isRefreshing = true;
    try {
      const res = await stockGridService.getMultiTimeframeChart(activeAsset.ticker, timeframe, true);
      if (res?.points && res.points.length > 0) {
        timeframePoints = res.points;
        timeframeTimestamps = res.timestamps || [];
        hoverIndex = null;
        isPinned = false;
      }
    } catch (e) {
      console.warn("Force refresh error:", e);
    } finally {
      setTimeout(() => {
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

  $: activeAsset = (() => {
    const found = barometerItems.find((item) => item.ticker.toUpperCase() === selectedTicker?.toUpperCase());
    if (found) return found;

    const sym = selectedTicker?.toUpperCase() || "";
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
      price: 5110.00,
      change_pct: 0.42,
      market: "IDX",
      currency: "IDR",
      high_24h: 5140.00,
      low_24h: 5085.00,
      sparkline: [5080, 5092, 5088, 5102, 5105, 5110, 5108, 5112, 5110, 5110],
    };
  })();

  // Fetch timeframe chart series when active asset or timeframe changes
  $: if (activeAsset.ticker && timeframe) {
    const reqKey = `${activeAsset.ticker}_${timeframe}`;
    activeReqKey = reqKey;
    isTimeframeLoading = true;
    hoverIndex = null;
    isPinned = false;

    stockGridService
      .getMultiTimeframeChart(activeAsset.ticker, timeframe)
      .then((res) => {
        if (activeReqKey === reqKey && res?.points && res.points.length > 0) {
          timeframePoints = res.points;
          timeframeTimestamps = res.timestamps || [];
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

  // Live price overlays from WebSocket if available
  $: activePrice = $marketTicks[activeAsset.ticker]?.price ?? activeAsset.price;

  // Reactive real-time points array: merges base series with 1s WebSocket ticks
  $: points = (() => {
    let base =
      timeframePoints && timeframePoints.length > 0
        ? [...timeframePoints]
        : activeAsset.sparkline && activeAsset.sparkline.length > 0
        ? [...activeAsset.sparkline]
        : [100, 102, 101, 104, 103, 105];

    const liveTick = $marketTicks[activeAsset.ticker];
    if (liveTick?.price && base.length > 0 && timeframe === '1D') {
      base[base.length - 1] = liveTick.price;
    }
    return base;
  })();

  // Reactive calculation of active change and percentage based on selected timeframe
  $: activeChange = (() => {
    if (timeframe === '1D') {
      return $marketTicks[activeAsset.ticker]?.change_pct ?? activeAsset.change_pct ?? 0;
    }
    if (points && points.length >= 2 && points[0] > 0) {
      const startPrice = points[0];
      const currentPrice = points[points.length - 1];
      return Number((((currentPrice - startPrice) / startPrice) * 100).toFixed(2));
    }
    return 0;
  })();

  $: isPositive = activeChange >= 0;
  $: strokeColor = isPositive ? "#10B981" : "#EF4444";
  $: gradientId = `chartGrad_${activeAsset.ticker}`;

  $: minVal = Math.min(...points);
  $: maxVal = Math.max(...points);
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

  // Horizontal price reference levels (Y-axis)
  $: yLevels = [
    { ratio: 1.0, val: maxVal, label: "Tinggi" },
    { ratio: 0.75, val: minVal + range * 0.75, label: "75%" },
    { ratio: 0.50, val: minVal + range * 0.50, label: "Tengah" },
    { ratio: 0.25, val: minVal + range * 0.25, label: "25%" },
    { ratio: 0.0, val: minVal, label: "Rendah" },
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

<div id="marketHeroChartSection" class="w-full mb-8">
  <!-- Interactive Hero Chart Container (Directly at the Top) -->
  <div class="bg-slate-900/70 border border-slate-800 rounded-2xl p-4 md:p-6 backdrop-blur-md relative overflow-hidden shadow-2xl">
    
    <!-- Unified Top Bar: Asset Icon, Live Price & Dynamic Return (Left) + Timeframe Selector & Refresh (Right) -->
    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4 pb-3 border-b border-slate-800/80">
      <div class="flex items-center gap-3">
        <span class="text-2xl sm:text-3xl select-none">
          {activeAsset.ticker === 'IHSG' ? '🇮🇩' : activeAsset.ticker === 'SPX' ? '🇺🇸' : activeAsset.ticker === 'BTC' ? '₿' : '🪙'}
        </span>
        <div class="flex items-baseline gap-2.5">
          <span class="font-outfit font-extrabold text-2xl md:text-3xl text-white tracking-tight">
            {formatYPrice(activePrice, activeAsset.currency)}
          </span>
          <span
            class={`text-sm font-semibold flex items-center gap-1 px-2.5 py-0.5 rounded-lg ${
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
        </div>
      </div>

      <!-- Timeframe Selector + Force Refresh Action -->
      <div class="flex items-center gap-1.5 self-start sm:self-auto">
        <div class="flex items-center gap-1 bg-slate-950/80 p-1 rounded-xl border border-slate-800/80 overflow-x-auto max-w-full">
          {#each timeframes as tf}
            <button
              type="button"
              on:click={() => (timeframe = tf)}
              class={`px-3 py-1.5 text-xs font-bold rounded-lg transition-all cursor-pointer ${
                timeframe === tf
                  ? "bg-[#E1242E] text-white shadow-sm"
                  : "text-slate-400 hover:text-white hover:bg-slate-800/60"
              }`}
            >
              {tf}
            </button>
          {/each}
        </div>

        <button
          type="button"
          title="Segarkan data grafik"
          aria-label="Segarkan data grafik"
          on:click={forceRefreshChart}
          class="p-2 bg-slate-950/80 hover:bg-slate-800 text-slate-400 hover:text-white rounded-xl border border-slate-800/80 transition-all cursor-pointer flex items-center justify-center"
        >
          <ArrowClockwise size={15} weight="bold" class={isRefreshing ? "animate-spin text-red-400" : ""} />
        </button>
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

        <!-- Dynamic On-Demand X and Y Crosshair (Triggered on Cursor Hover or Click) -->
        {#if currentHoverPoint}
          <g>
            <!-- Vertical Line (Sumbu X: Waktu/Tanggal) -->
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
            <!-- Horizontal Line (Sumbu Y: Tingkat Harga) -->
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
        {:else if lastCoord}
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

        <!-- X-Axis Baseline Grid Line & Dynamic Tick Labels (Live Real-Time Clock) -->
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
      </svg>

      <!-- Floating Rich Coordinate Tooltip (X: Waktu & Y: Harga) -->
      {#if currentHoverPoint}
        {@const deltaBase = points[0] > 0 ? ((currentHoverPoint.val - points[0]) / points[0]) * 100 : 0}
        <div
          class="absolute pointer-events-none bg-slate-950/95 border border-slate-700/90 rounded-xl px-3.5 py-2.5 shadow-2xl text-xs font-mono text-white transition-all backdrop-blur-md z-20"
          style={`left: ${Math.min(Math.max(12, (currentHoverPoint.x / svgWidth) * 100), 82)}%; top: 12%; transform: translate(-50%, 0);`}
        >
          <!-- X Coordinate (Waktu / Tanggal) -->
          <div class="flex items-center gap-1.5 text-[11px] text-slate-400 mb-1">
            <Clock size={12} class="text-[#E1242E]" />
            <span>{formatXCoord(currentHoverPoint.idx)}</span>
          </div>

          <!-- Y Coordinate (Tingkat Harga) -->
          <div class="text-base font-bold text-white tracking-tight flex items-baseline gap-2">
            <span>{formatYPrice(currentHoverPoint.val, activeAsset.currency)}</span>
            <span class={`text-[11px] font-semibold ${deltaBase >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
              {deltaBase >= 0 ? "+" : ""}{deltaBase.toFixed(2)}%
            </span>
          </div>

          <!-- Interaction Hint -->
          <div class="text-[9px] text-slate-500 mt-1 flex items-center gap-1">
            <span>{isPinned ? "📌 Titik Terkunci (Klik untuk lepas)" : "Geser kursor atau klik titik"}</span>
          </div>
        </div>
      {/if}
    </div>

    <!-- Authoritative Data Source Attribution Footer -->
    <div class="mt-3 pt-2.5 border-t border-slate-800/60 flex flex-wrap items-center justify-between gap-2 text-[10px] text-slate-500 font-mono select-none">
      <div class="flex items-center gap-1.5">
        <span class="text-slate-400 font-medium">Source:</span>
        <span>
          {activeAsset.ticker === 'IHSG'
            ? 'Bursa Efek Indonesia (IDX) via Yahoo Finance v8'
            : activeAsset.ticker === 'SPX'
            ? 'S&P Dow Jones Indices via Yahoo Finance v8'
            : activeAsset.ticker === 'BTC'
            ? 'Binance Public REST & CoinGecko v3'
            : 'CME COMEX Gold Futures & Markets Insider'}
        </span>
      </div>
    </div>

  </div>

  <!-- Real-Time World Commodities Visual SVG Grid -->
  {#if activeAsset.ticker === 'XAU'}
    <WorldCommoditiesChartGrid selectedTimeframe={timeframe} />
  {/if}
</div>
