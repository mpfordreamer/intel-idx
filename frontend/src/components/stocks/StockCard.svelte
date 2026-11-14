<script lang="ts">
  import { t } from '../../lib/i18n';
  import type { StockCardItem } from '../../models/stockGrid.types';
  import { TrendUp, TrendDown, ShieldCheck, Scales, Sparkle, ChartLineUp, Coin } from 'phosphor-svelte';

  export let stock: StockCardItem;
  export let isSelected: boolean = false;
  export let onSelectStock: (stock: StockCardItem) => void = () => {};
  export let onOpenDetails: (stock: StockCardItem) => void = () => {};
  void onSelectStock;

  $: isPositive = stock.change_24h_pct >= 0;

  // Rule 4: Clean recommendation headline without underscores
  $: cleanRec = (() => {
    if (!stock.recommendation) return "HOLD WATCH";
    return stock.recommendation
      .replace(/_/g, " ")
      .replace(/\[Class:\s*|\]/g, "")
      .trim();
  })();

  // Color mapping for recommendation
  $: recBadgeClass = (() => {
    if (cleanRec.includes("STRONG BUY") || cleanRec.includes("AKUMULASI")) {
      return "bg-emerald-500/15 text-emerald-400 border-emerald-500/30";
    }
    if (cleanRec.includes("BUY")) {
      return "bg-teal-500/15 text-teal-300 border-teal-500/30";
    }
    if (cleanRec.includes("AVOID")) {
      return "bg-rose-500/15 text-rose-400 border-rose-500/30";
    }
    return "bg-amber-500/15 text-amber-300 border-amber-500/30";
  })();

  $: marketBadge = (() => {
    switch (stock.market) {
      case "IDX":
        return "bg-[#E1242E]/20 text-[#E1242E] border-[#E1242E]/40";
      case "US":
        return "bg-blue-500/20 text-blue-400 border-blue-500/40";
      case "BTC":
        return "bg-amber-500/20 text-amber-400 border-amber-500/40";
      case "XAU":
        return "bg-yellow-500/20 text-yellow-300 border-yellow-500/40";
      default:
        return "bg-slate-700 text-slate-300 border-slate-600";
    }
  })();

  // 52-Week Range position percentage
  $: range52wPct = (() => {
    if (!stock.low_52w || !stock.high_52w || stock.high_52w <= stock.low_52w) return null;
    const pct = ((stock.price - stock.low_52w) / (stock.high_52w - stock.low_52w)) * 100;
    return Math.min(100, Math.max(0, pct));
  })();

  $: currPrefix = stock.currency === "IDR" ? "Rp " : "$ ";

  // Trading style badge config with indicator tooltip
  $: tradingStyleConfig = (() => {
    switch (stock.trading_style) {
      case "DAILY_TRADE":
        return {
          label: "DAILY TRADE",
          cls: "bg-rose-500/15 text-rose-400 border-rose-500/30",
          tooltip: "Day Trade (Intraday / <1 minggu): RelVol >= 1.2x, lonjakan harga harian > +1%, di atas EMA20, RSI 45-78, likuiditas > Rp5M.",
        };
      case "SWING_TRADE":
        return {
          label: "SWING TRADE",
          cls: "bg-sky-500/15 text-sky-400 border-sky-500/30",
          tooltip: "Swing Trade (1 minggu - 3 bulan): Harga > EMA20/EMA50/EMA200, EMA20 > EMA50, RSI 45-72, plus penyelarasan rotasi sektor & rezim makro.",
        };
      case "INVESTING":
        return {
          label: "INVESTING",
          cls: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
          tooltip: "Investing (>3 bulan - tahunan): PER < 22x, PBV < 3.5x, ROE >= 12%, DER sehat, margin stabil, plus tailwind sektor & makro.",
        };
      default:
        return null;
    }
  })();

  function formatMetric(val: number | null | undefined, suffix = ""): string {
    return val !== undefined && val !== null ? `${val}${suffix}` : "-";
  }

  function formatGrowth(val: number | null | undefined): string {
    if (val === undefined || val === null) return "-";
    return `${val > 0 ? "+" : ""}${val}%`;
  }

  function growthColor(val: number | null | undefined): string {
    if (val === undefined || val === null) return "text-slate-200";
    if (val > 0) return "text-emerald-400";
    if (val < 0) return "text-rose-400";
    return "text-slate-200";
  }

  $: hasGrowthMetrics =
    (stock.revenue_growth_pct !== undefined && stock.revenue_growth_pct !== null) ||
    (stock.eps_growth_pct !== undefined && stock.eps_growth_pct !== null);

  $: fallbackMetrics = [
    { label: $t("stocks.card.pe"), value: formatMetric(stock.pe_ratio, "x"), color: "text-slate-200" },
    { label: $t("stocks.card.forwardPe"), value: formatMetric(stock.forward_pe, "x"), color: "text-slate-200" },
    { label: $t("stocks.card.peg"), value: formatMetric(stock.peg_ratio), color: "text-slate-200" },
    { label: $t("stocks.card.pbv"), value: formatMetric(stock.pbv_ratio, "x"), color: "text-slate-200" },
    { label: $t("stocks.card.roe"), value: formatMetric(stock.roe_pct, "%"), color: "text-emerald-400" },
    { label: $t("stocks.card.divYield"), value: formatMetric(stock.dividend_yield_pct, "%"), color: "text-teal-300" },
    ...(hasGrowthMetrics
      ? [
          { label: "Rev Grw", value: formatGrowth(stock.revenue_growth_pct), color: growthColor(stock.revenue_growth_pct) },
          { label: "EPS Grw", value: formatGrowth(stock.eps_growth_pct), color: growthColor(stock.eps_growth_pct) },
          { label: $t("stocks.card.der"), value: formatMetric(stock.der_ratio, "x"), color: "text-slate-200" },
        ]
      : []),
  ];
</script>

<div
  role="button"
  tabindex="0"
  on:click={() => onOpenDetails(stock)}
  on:keydown={(e) => (e.key === 'Enter' || e.key === ' ') && onOpenDetails(stock)}
  class="bg-slate-900/60 hover:bg-slate-900/90 border rounded-2xl p-4 md:p-5 flex flex-col justify-between transition-all duration-300 hover:-translate-y-1 hover:shadow-2xl hover:shadow-[#E1242E]/10 group backdrop-blur-sm relative shadow-md cursor-pointer {isSelected ? 'border-[#E1242E] ring-2 ring-[#E1242E] bg-slate-900/95' : 'border-slate-800 hover:border-[#E1242E]/70'}"
>
  <!-- Top Header: Ticker, Badges & 24h Change -->
  <div>
    <div class="flex items-start justify-between gap-2 mb-2">
      <div class="flex items-center gap-2 flex-wrap">
        <span class="font-outfit font-extrabold text-lg text-white tracking-tight group-hover:text-[#E1242E] transition-colors">
          {stock.ticker}
        </span>
        <span
          class={`text-[10px] font-bold px-2 py-0.5 rounded border uppercase tracking-wider ${marketBadge}`}
        >
          {stock.market}
        </span>
      </div>

      <span
        class={`text-xs font-semibold flex items-center gap-0.5 px-2 py-0.5 rounded ${
          isPositive
            ? "text-emerald-400 bg-emerald-500/10"
            : "text-rose-400 bg-rose-500/10"
        }`}
      >
        {#if isPositive}
          <TrendUp size={12} />
          +{stock.change_24h_pct.toFixed(2)}%
        {:else}
          <TrendDown size={12} />
          {stock.change_24h_pct.toFixed(2)}%
        {/if}
      </span>
    </div>

    <!-- Company Name & Sector -->
    <div class="mb-2">
      <h4 class="text-xs md:text-sm font-semibold text-slate-200 truncate">
        {stock.company_name}
      </h4>
      <p class="text-[11px] text-slate-500 truncate mt-0.5">
        {stock.sector}
      </p>
    </div>

    <!-- Congress Trades Pill -->

    {#if stock.congress_trades_count > 0}
      <div class="mb-2 inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-purple-500/15 border border-purple-500/30 text-[10px] text-purple-300 font-medium">
        <Scales size={12} />
        <span>{stock.congress_trades_count} Transaksi Kongres AS</span>
      </div>
    {/if}

    <!-- Hermes AI: Trading Style & Jumbo Dividen Badges -->
    {#if tradingStyleConfig || stock.is_jumbo_dividend}
      <div class="flex flex-wrap items-center gap-1.5 mb-2">
        {#if tradingStyleConfig}
          <div
            title={tradingStyleConfig.tooltip}
            class={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md border text-[10px] font-bold tracking-wider ${tradingStyleConfig.cls}`}
          >
            <ChartLineUp size={12} class="shrink-0" />
            <span>{tradingStyleConfig.label}</span>
          </div>
        {/if}

        {#if stock.is_jumbo_dividend}
          <div class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-yellow-500/15 border border-yellow-500/30 text-[10px] text-yellow-300 font-bold">
            <Coin size={12} class="shrink-0" />
            <span>Jumbo Dividen</span>
          </div>
        {/if}
      </div>
    {/if}

    <!-- Real-Time Price Display -->
    <div class="py-2 border-y border-slate-800/80 mb-3">
      <div class="flex justify-between items-baseline mb-0.5">
        <span class="text-[10px] text-slate-500 uppercase tracking-wider">
          Harga Real-Time
        </span>
        <span class="text-[10px] text-slate-400 font-mono">
          MC: {stock.market_cap || "-"}
        </span>
      </div>
      <div class="font-mono font-bold text-lg md:text-xl text-white">
        {currPrefix}
        {stock.price.toLocaleString("en-US", {
          minimumFractionDigits: stock.price < 100 ? 2 : 0,
          maximumFractionDigits: 2,
        })}
      </div>
    </div>

    <!-- 52-Week Range Progress Bar -->
    {#if range52wPct !== null && stock.low_52w && stock.high_52w}
      <div class="mb-3 bg-slate-950/40 p-2 rounded-lg border border-slate-800/60">
        <div class="flex justify-between items-center text-[10px] text-slate-400 font-mono mb-1">
          <span>{currPrefix}{stock.low_52w.toLocaleString()}</span>
          <span class="text-[9px] text-slate-500 uppercase font-sans tracking-wide">
            {$t("stocks.card.range52w")}
          </span>
          <span>{currPrefix}{stock.high_52w.toLocaleString()}</span>
        </div>
        <div class="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden relative">
          <div
            class="bg-gradient-to-r from-teal-500 via-blue-500 to-[#E1242E] h-full rounded-full transition-all duration-500"
            style={`width: ${range52wPct}%;`}
          ></div>
        </div>
      </div>
    {/if}

    <!-- Fundamental & Institutional Metrics Grid (6 Key Metrics, Database-Driven) -->
    {#if stock.custom_metrics && stock.custom_metrics.length > 0}
      <div class="grid grid-cols-3 gap-1.5 text-xs mb-3">
        {#each stock.custom_metrics as metric}
          <div class="bg-slate-800/40 p-1.5 rounded-md border border-slate-800/80 text-center">
            <div class="text-[9px] text-slate-500 uppercase font-medium truncate" title={metric.label}>
              {metric.label}
            </div>
            <div class="font-mono font-semibold text-slate-200 text-[11px] mt-0.5 truncate" title={metric.value}>
              {metric.value}
            </div>
          </div>
        {/each}
      </div>
    {:else}
      <div class="grid grid-cols-3 gap-1.5 text-xs mb-3">
        {#each fallbackMetrics as metric}
          <div class="bg-slate-800/40 p-1.5 rounded-md border border-slate-800/80 text-center">
            <div class="text-[9px] text-slate-500 uppercase font-medium truncate" title={metric.label}>
              {metric.label}
            </div>
            <div class={`font-mono font-semibold text-[11px] mt-0.5 truncate ${metric.color}`}>
              {metric.value}
            </div>
          </div>
        {/each}
      </div>
    {/if}

    <!-- Economic Moat -->
    {#if stock.moat}
      <div class="flex items-center gap-1.5 text-[11px] text-slate-400 mb-3">
        <ShieldCheck size={14} class="text-emerald-400 shrink-0" />
        <span class="truncate">{stock.moat.replace(/_/g, " ")}</span>
      </div>
    {/if}
  </div>

  <!-- Footer: Rule 4 Recommendation & Modal CTA -->
  <div class="pt-2 border-t border-slate-800/60 mt-auto">
    <div class="mb-2.5">
      <div
        class={`text-xs font-bold px-2.5 py-1.5 rounded-lg border flex items-center justify-center gap-1.5 ${recBadgeClass}`}
      >
        <Sparkle size={13} class="shrink-0" />
        <span class="truncate">🎯 Rekomendasi : {cleanRec}</span>
      </div>
    </div>

    <button
      type="button"
      on:click|stopPropagation={() => onOpenDetails(stock)}
      class="w-full py-2 px-3 rounded-xl bg-slate-800 hover:bg-[#E1242E] text-slate-200 hover:text-white text-xs font-semibold transition-all border border-slate-700/80 hover:border-[#E1242E] text-center cursor-pointer"
    >
      {$t("stocks.card.details")}
    </button>
  </div>
</div>

