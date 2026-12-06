<script lang="ts">
  import { onMount } from "svelte";
  import { t, language } from "../../lib/i18n";
  import { advisorRefreshTick } from "../../lib/stores/layoutPreferences";
  import { formatCleanLabel, formatUiError } from "../../lib/utils/format";
  import { apiFetchSWR, getSyncCache } from "../../services/apiClient";
  import SubAgentVerdictSection from "./SubAgentVerdictSection.svelte";
  import {
    Gauge,
    ArrowUpRight,
    Buildings,
  } from "phosphor-svelte";

  export let onOpenDetails: (stock: any) => void = () => {};

  interface USMacroIndicatorItem {
    indicator_name: string;
    indicator_name_en?: string;
    raw_display: string;
    previous_display?: string;
    delta_display?: string;
    weight: number;
    individual_score: number;
    weighted_score: number;
    health_status: "PRIMA" | "SEHAT" | "MODERAT" | "WASPADA";
    assessment: string;
    assessment_en?: string;
  }

  interface USTradableStockProxy {
    ticker: string;
    company_name: string;
    relevance_reason: string;
    relevance_reason_en?: string;
    current_price?: number;
    change_pct?: number;
  }

  interface USSectorProxyItem {
    theme_id?: string;
    theme_name?: string;
    theme_name_en?: string;
    sector_id?: string;
    sector_name?: string;
    current_etf_proxy?: string;
    catalyst_badge: string;
    momentum_pct?: number;
    is_positive?: boolean;
    tradable_stocks: USTradableStockProxy[];
  }

  interface USMacroSubagentData {
    composite_macro_score: number;
    macro_health_label: string;
    macro_health_label_en?: string;
    stance_badge: "BULLISH" | "SIDEWAYS" | "BEARISH";
    wall_street_direction?: string;
    wall_street_direction_en?: string;
    sp500_direction?: string;
    market_index_summary?: string;
    market_index_summary_en?: string;
    summary_conclusion: string;
    summary_conclusion_en?: string;
    evaluated_indicators: USMacroIndicatorItem[];
    leading_sectors: string[];
    leading_sectors_en?: string[];
    risk_factors: string[];
    risk_factors_en?: string[];
    sector_proxies?: USSectorProxyItem[];
    thematic_proxies?: USSectorProxyItem[];
    generated_at: string;
  }

  let isLoading = true;
  let isRefreshing = false;
  let errorMsg: string | null = null;

  let macroData: USMacroSubagentData | null = null;

  async function loadData(force = false) {
    let hasCached = false;
    if (!force) {
      const cached = getSyncCache<any>("/api/v1/us/macro-subagent");
      if (cached && typeof cached.composite_macro_score === "number") {
        macroData = cached;
        hasCached = true;
      }
    }

    if (force) {
      isRefreshing = true;
    } else if (!hasCached) {
      isLoading = true;
    }

    errorMsg = null;
    try {
      const url = force
        ? "/api/v1/us/macro-subagent?force_refresh=true"
        : "/api/v1/us/macro-subagent";
      const data = await apiFetchSWR<any>(url, { forceRefresh: force });
      if (data && typeof data.composite_macro_score === "number") {
        macroData = data;
      } else if (!macroData) {
        errorMsg = $language === "en" ? "Unable to load Wall Street macro analysis." : "Gagal memuat analisis makro Wall Street.";
      }
    } catch (e: any) {
      if (!macroData) {
        errorMsg = formatUiError(e, $language);
      }
    } finally {
      isLoading = false;
      isRefreshing = false;
    }
  }

  function handleStockClick(ticker: string, companyName: string) {
    if (typeof onOpenDetails === "function") {
      onOpenDetails({
        ticker: ticker.toUpperCase(),
        name: companyName,
        company_name: companyName,
      });
    }
  }

  let lastRefreshTick = 0;

  onMount(() => {
    lastRefreshTick = $advisorRefreshTick;
    loadData();
  });

  $: if (typeof window !== "undefined" && $advisorRefreshTick > lastRefreshTick) {
    lastRefreshTick = $advisorRefreshTick;
    loadData(true);
  }
</script>

<div class="w-full space-y-6 mb-8 font-inter">
  <section class="relative overflow-hidden bg-[#0A0E17] border border-white/5 rounded p-5 sm:p-6 shadow-xl">
    <div class="relative z-10 flex items-center justify-between gap-3 flex-wrap border-b border-white/5 pb-4 mb-4 min-w-0">
      <div class="flex items-center gap-3 min-w-0">
        <div class="w-9 h-9 rounded bg-blue-500/10 border border-blue-500/20 flex items-center justify-center text-blue-400 shrink-0">
          <Gauge size={18} />
        </div>
        <div class="min-w-0">
          <h2 class="section-title-dashboard flex items-center gap-2 truncate">
            {$t("stocks.us_ai_analysis")}
          </h2>
        </div>
      </div>

      <div class="flex items-center gap-2 max-w-full">
        {#if macroData}
          <span
            class={`px-3 py-1 rounded text-xs font-mono font-bold tracking-wider border inline-flex items-center gap-1.5 whitespace-nowrap max-w-full truncate ${
              macroData.stance_badge === "BULLISH"
                ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                : macroData.stance_badge === "SIDEWAYS"
                ? "bg-amber-500/15 text-amber-300 border-amber-500/30"
                : "bg-rose-500/15 text-rose-300 border-rose-500/30"
            }`}
          >
            {macroData.stance_badge}
          </span>
        {/if}
      </div>
    </div>

    {#if macroData}
      <SubAgentVerdictSection market="us" externalMacroData={macroData} accentColor="blue" />

    {#if macroData.evaluated_indicators && macroData.evaluated_indicators.length > 0}
      <div class="relative z-10 pt-3 border-t border-white/5">
        <div class="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2.5">
          {#each macroData.evaluated_indicators as ind}
            <div
              class="bg-[#060911] border border-white/5 rounded p-2.5 flex flex-col justify-between shadow-sm"
              title={$language === "en" ? ind.assessment_en || ind.assessment : ind.assessment}
            >
              <div class="text-[10px] text-slate-400 line-clamp-1 font-medium">
                {$language === "en" ? ind.indicator_name_en || ind.indicator_name : ind.indicator_name}
              </div>
              <div class="mt-1 font-mono font-bold text-xs text-white truncate">
                {ind.raw_display}
              </div>
              {#if ind.previous_display || ind.delta_display}
                <div class="mt-0.5 text-[9px] font-mono text-slate-500 truncate">
                  {ind.previous_display ? `vs ${ind.previous_display}` : ""} {ind.delta_display ? `· ${ind.delta_display}` : ""}
                </div>
              {/if}
              <div class="mt-1.5 flex items-center justify-between text-[9px] text-slate-400">
                <span
                  class={ind.health_status === "WASPADA"
                    ? "text-rose-400 font-semibold"
                    : ind.health_status === "MODERAT"
                    ? "text-amber-300 font-semibold"
                    : "text-blue-400 font-semibold"}
                >
                  {formatCleanLabel(ind.health_status)}
                </span>
                <span class="font-mono text-slate-300">+{ind.weighted_score}</span>
              </div>
            </div>
          {/each}
        </div>
      </div>
    {/if}
    {:else if isLoading}
      <div class="py-10 text-center text-xs text-slate-400 font-mono">
        {$language === "en" ? "Loading live Wall Street macro synthesis..." : "Memuat sintesis makroekonomi Wall Street..."}
      </div>
    {:else}
      <div class="py-8 px-4 rounded bg-[#060911] border border-rose-500/20 text-center space-y-3">
        <p class="text-xs text-rose-300 font-medium">{errorMsg || ($language === "en" ? "No Wall Street macro snapshot available yet." : "Data makro Wall Street belum tersedia.")}</p>
        <button
          type="button"
          on:click={() => loadData(true)}
          class="px-4 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-white border border-white/10"
        >
          {$language === "en" ? "Retry Fetch" : "Muat Ulang Data"}
        </button>
      </div>
    {/if}
  </section>

  {#if macroData}
  <section class="bg-[#0A0E17] border border-white/5 rounded p-5 sm:p-6 shadow-xl">
    <div class="flex items-start justify-between gap-4 flex-wrap border-b border-white/5 pb-4 mb-5">
      <div>
        <h3 class="section-title-dashboard flex items-center gap-2">
          <Buildings size={20} class="text-blue-400" />
          {$t("stocks.us_sector_radar")}
        </h3>
      </div>
      <div class="flex items-center gap-2">
        <span class="px-2.5 py-1 rounded text-xs font-mono font-semibold bg-slate-800/80 text-slate-300 border border-white/5">
          {$t("stocks.us_sector_radar_badge")}
        </span>
      </div>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
      {#each (macroData.sector_proxies || macroData.thematic_proxies || []) as sector}
        {@const sName = $language === "en"
          ? sector.theme_name_en || sector.theme_name || sector.sector_name
          : sector.theme_name || sector.sector_name}
        <div class="min-w-0 overflow-hidden bg-[#060911] border border-white/5 rounded p-4 flex flex-col justify-between hover:border-white/10 transition-all shadow-sm group">
          <div class="min-w-0">
            <div class="flex items-center justify-between gap-2 mb-2 min-w-0">
              <span class="text-xs sm:text-sm font-bold text-white font-outfit truncate" title={sName}>
                {sName}
              </span>
            </div>

            <div class="flex flex-wrap items-center justify-between gap-2 mt-1 mb-3 min-w-0">
              {#if sector.current_etf_proxy}
                <span class="inline-flex items-center whitespace-nowrap max-w-full truncate text-xs font-mono font-bold text-slate-300 px-2 py-0.5 rounded bg-slate-800/80 border border-white/5">
                  {sector.current_etf_proxy}
                </span>
              {:else if typeof sector.momentum_pct === "number"}
                <span
                  class={`inline-flex items-center whitespace-nowrap max-w-full px-2 py-0.5 rounded text-[10px] font-bold font-mono border ${
                    sector.momentum_pct >= 0
                      ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                      : "bg-rose-500/15 text-rose-300 border-rose-500/30"
                  }`}
                >
                  {sector.momentum_pct >= 0 ? "+" : ""}{sector.momentum_pct.toFixed(2)}%
                </span>
              {/if}

              <div class="flex flex-wrap items-center gap-1.5 min-w-0 max-w-full">
                <span class="inline-flex items-center whitespace-nowrap max-w-full truncate px-2 py-0.5 rounded text-[10px] font-bold font-mono bg-blue-500/15 text-blue-300 border border-blue-500/30">
                  {sector.catalyst_badge}
                </span>
              </div>
            </div>
          </div>

          <div class="pt-3 border-t border-white/5">
            <div class="text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-2 flex items-center justify-between">
              <span>{$t("stocks.us_tradable_stocks")}</span>
              <span class="text-[9px] text-slate-400">{$t("stocks.click_for_detail")}</span>
            </div>

            <div class="flex items-center gap-1.5 flex-wrap">
              {#each sector.tradable_stocks as stock}
                <button
                  type="button"
                  on:click={() => handleStockClick(stock.ticker, stock.company_name)}
                  class="px-2.5 py-1 rounded text-xs font-mono font-bold bg-slate-800/90 hover:bg-blue-600 text-slate-200 hover:text-white border border-white/10 hover:border-blue-500 transition-all cursor-pointer shadow-sm active:scale-95 min-h-[38px] sm:min-h-[32px] flex items-center gap-1"
                  title={`${stock.ticker} - ${stock.company_name}: ${
                    $language === "en" ? stock.relevance_reason_en || stock.relevance_reason : stock.relevance_reason
                  }`}
                >
                  <span>${stock.ticker}</span>
                  <ArrowUpRight size={11} class="opacity-60 group-hover:opacity-100" />
                </button>
              {/each}
            </div>
          </div>
        </div>
      {/each}
    </div>
  </section>
  {/if}
</div>
