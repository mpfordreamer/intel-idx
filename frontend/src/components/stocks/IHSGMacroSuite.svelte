<script lang="ts">
  import { onMount } from "svelte";
  import { t, language } from "../../lib/i18n";
  import { apiFetchSWR, getSyncCache } from "../../services/apiClient";
  import {
    TrendUp,
    TrendDown,
    Coins,
    Gauge,
    ArrowUpRight,
    Info,
    ArrowsClockwise,
  } from "phosphor-svelte";

  export let onOpenDetails: (stock: any) => void = () => {};

  interface EvaluatedVariable {
    variable_name: string;
    variable_name_en?: string;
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

  interface MacroSubagentData {
    composite_macro_score: number;
    macro_health_label: string;
    macro_health_label_en?: string;
    stance_badge: "BULLISH" | "SIDEWAYS" | "BEARISH";
    ihsg_direction: string;
    ihsg_direction_en?: string;
    market_index_summary?: string;
    market_index_summary_en?: string;
    summary_conclusion: string;
    summary_conclusion_en?: string;
    evaluated_variables: EvaluatedVariable[];
    leading_sectors: string[];
    leading_sectors_en?: string[];
    risk_factors: string[];
    risk_factors_en?: string[];
    generated_at: string;
  }

  interface TradableStock {
    ticker: string;
    company_name: string;
    relevance_reason: string;
    relevance_reason_en?: string;
    current_price?: number;
    change_pct?: number;
  }

  interface CommodityProxyItem {
    commodity_id: string;
    commodity_name: string;
    commodity_name_en?: string;
    current_price: number;
    price_unit: string;
    change_pct: number;
    catalyst_badge: string;
    is_rallying: boolean;
    tradable_stocks: TradableStock[];
  }

  let isLoading = true;
  let isRefreshing = false;
  let errorMsg: string | null = null;
  let momentumFilter: "bullish" | "bearish" | "all" = "bullish";

  let macroData: MacroSubagentData | null = null;

  let commodityItems: CommodityProxyItem[] = [];

  $: bullishList = commodityItems.filter((c) => c.is_rallying === true || c.change_pct >= 0);
  $: bearishList = commodityItems.filter((c) => c.is_rallying === false && c.change_pct < 0);
  $: filteredCommodities =
    momentumFilter === "bullish"
      ? bullishList
      : momentumFilter === "bearish"
      ? bearishList
      : commodityItems;

  async function loadData(force = false) {
    let hasCachedMacro = false;
    let hasCachedComm = false;

    if (!force) {
      const cachedMacro = getSyncCache<any>("/api/v1/idx/macro-subagent");
      if (cachedMacro && typeof cachedMacro.composite_macro_score === "number") {
        macroData = cachedMacro;
        hasCachedMacro = true;
      }
      const cachedComm = getSyncCache<any>("/api/v1/idx/commodity-proxies");
      if (cachedComm && Array.isArray(cachedComm.commodities) && cachedComm.commodities.length > 0) {
        commodityItems = cachedComm.commodities;
        hasCachedComm = true;
      }
    }

    if (force) {
      isRefreshing = true;
    } else if (!hasCachedMacro || !hasCachedComm) {
      isLoading = true;
    }

    errorMsg = null;
    try {
      const macroUrl = force ? "/api/v1/idx/macro-subagent?force_refresh=true" : "/api/v1/idx/macro-subagent";
      const commUrl = force ? "/api/v1/idx/commodity-proxies?force_refresh=true" : "/api/v1/idx/commodity-proxies";
      const [macroRes, commRes] = await Promise.allSettled([
        apiFetchSWR<any>(macroUrl, { forceRefresh: force }),
        apiFetchSWR<any>(commUrl, { forceRefresh: force }),
      ]);

      if (macroRes.status === "fulfilled" && macroRes.value && typeof macroRes.value.composite_macro_score === "number") {
        macroData = macroRes.value;
      } else if (!macroData) {
        errorMsg = $language === "en" ? "Unable to load IDX macro analysis from server." : "Gagal memuat analisis makro IDX dari server.";
      }

      if (commRes.status === "fulfilled" && commRes.value && Array.isArray(commRes.value.commodities) && commRes.value.commodities.length > 0) {
        commodityItems = commRes.value.commodities;
      }
    } catch (e: any) {
      if (!macroData) {
        errorMsg = e?.message || ($language === "en" ? "Failed to fetch macro data." : "Gagal mengambil data makro.");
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

  onMount(() => {
    loadData();
  });
</script>

<div class="w-full space-y-6 mb-8 font-inter">
  <section class="relative overflow-hidden bg-[#0A0E17] border border-white/5 rounded-2xl p-5 sm:p-6 shadow-xl">
    <div class="relative z-10 flex items-center justify-between gap-3 flex-wrap border-b border-white/5 pb-4 mb-4">
      <div class="flex items-center gap-3">
        <div class="w-9 h-9 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400 shrink-0">
          <Gauge size={18} />
        </div>
        <div>
          <h2 class="section-title-dashboard flex items-center gap-2">
            {$t("stocks.ihsg_ai_analysis")}
          </h2>
          <p class="section-subtitle-dashboard">
            {$t("stocks.ihsg_ai_analysis_sub")}
          </p>
        </div>
      </div>

      <div class="flex items-center gap-2">
        <button
          type="button"
          on:click={() => loadData(true)}
          disabled={isRefreshing || isLoading}
          class="w-9 h-9 rounded-lg bg-slate-800/80 hover:bg-slate-700 text-slate-300 hover:text-white border border-white/5 transition-all flex items-center justify-center cursor-pointer shadow-sm active:scale-95 disabled:opacity-50"
          title={$t("stocks.refresh_ai_tooltip")}
          aria-label={$t("stocks.refresh_ai_tooltip")}
        >
          <ArrowsClockwise size={15} class={isRefreshing ? "animate-spin text-emerald-400" : ""} />
        </button>

        {#if macroData}
          <span
            class={`px-3 py-1 rounded-md text-xs font-mono font-bold tracking-wider border flex items-center gap-1.5 ${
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
      <div class="relative z-10 grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch mb-5">
      <div class="lg:col-span-4 bg-[#060911]/80 border border-white/5 rounded-xl p-4 flex flex-col justify-between">
        <div class="flex items-center justify-between text-xs text-slate-400 mb-2">
          <span class="font-semibold uppercase tracking-wider text-[11px] flex items-center gap-1.5">
            <Gauge size={14} class="text-emerald-400" />
            {$t("stocks.macro_composite_score")}
          </span>
          <span class="font-mono text-slate-300 font-semibold text-[11px]">
            {$t("stocks.composite_eval")}
          </span>
        </div>

        <div class="my-2 flex items-baseline gap-2">
          <span class="text-4xl sm:text-5xl font-extrabold font-outfit text-white tracking-tight">
            {macroData.composite_macro_score}
          </span>
          <span class="text-slate-400 font-mono text-sm">/ 100</span>
        </div>

        <div class="space-y-1.5 pt-2 border-t border-white/5">
          <div class="flex items-center justify-between gap-2">
            <span class="text-xs text-slate-400">{$t("stocks.macro_health_title")}</span>
            <span
              class={`text-xs font-bold font-mono px-2 py-0.5 rounded border ${
                macroData.stance_badge === "BULLISH"
                  ? "text-emerald-400 bg-emerald-500/10 border-emerald-500/20"
                  : macroData.stance_badge === "SIDEWAYS"
                  ? "text-amber-400 bg-amber-500/10 border-amber-500/20"
                  : "text-rose-400 bg-rose-500/10 border-rose-500/20"
              }`}
            >
              {$language === "en" ? macroData.macro_health_label_en || macroData.macro_health_label : macroData.macro_health_label}
            </span>
          </div>
          <div class="flex items-center justify-between gap-2">
            <span class="text-xs text-slate-400">{$t("stocks.index_direction_title")}</span>
            <span class="text-xs font-semibold text-slate-200 text-right">
              {$language === "en" ? macroData.ihsg_direction_en || macroData.ihsg_direction : macroData.ihsg_direction}
            </span>
          </div>
        </div>
      </div>

      <div class="lg:col-span-8 bg-[#060911]/80 border border-white/5 rounded-xl p-4 sm:p-5 flex flex-col justify-between">
        <div>
          <div class="text-xs font-semibold text-slate-400 uppercase tracking-wider flex items-center justify-between gap-1.5 mb-2.5 flex-wrap">
            <span class="flex items-center gap-1.5">
              <Info size={14} class="text-blue-400" />
              {$t("stocks.ai_conclusion_title")}
            </span>
            {#if macroData.market_index_summary || macroData.market_index_summary_en}
              <span class="text-[11px] font-mono text-slate-400 normal-case">
                {$language === "en" ? macroData.market_index_summary_en || macroData.market_index_summary : macroData.market_index_summary}
              </span>
            {/if}
          </div>
          <p class="text-sm md:text-[15px] text-slate-200 leading-relaxed font-normal">
            {$language === "en" ? macroData.summary_conclusion_en || macroData.summary_conclusion : macroData.summary_conclusion}
          </p>
        </div>

        <div class="mt-4 pt-3 border-t border-white/5 flex items-center justify-between flex-wrap gap-2 text-xs">
          <div class="flex items-center gap-1.5 flex-wrap">
            <span class="text-slate-400 text-[11px] font-semibold">{$t("stocks.leading_sectors_title")}</span>
            {#each ($language === "en" && macroData.leading_sectors_en ? macroData.leading_sectors_en : macroData.leading_sectors) as sec}
              <span class="px-2 py-0.5 rounded bg-slate-800/80 text-slate-300 border border-white/5 text-[11px] font-medium">
                {sec}
              </span>
            {/each}
          </div>
          <div class="flex items-center gap-1.5 flex-wrap">
            <span class="text-slate-400 text-[11px] font-semibold">{$t("stocks.risk_factors_title")}</span>
            {#each ($language === "en" && macroData.risk_factors_en ? macroData.risk_factors_en : macroData.risk_factors) as rf}
              <span class="px-2 py-0.5 rounded bg-rose-500/10 text-rose-300 border border-rose-500/20 text-[11px]">
                {rf}
              </span>
            {/each}
          </div>
        </div>
      </div>
    </div>

    {#if macroData.evaluated_variables && macroData.evaluated_variables.length > 0}
      <div class="relative z-10 pt-3 border-t border-white/5">
        <div class="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2.5">
          {#each macroData.evaluated_variables as v}
            <div
              class="bg-[#060911] border border-white/5 rounded-lg p-2.5 flex flex-col justify-between shadow-sm"
              title={$language === "en" ? v.assessment_en || v.assessment : v.assessment}
            >
              <div class="text-[10px] text-slate-400 line-clamp-1 font-medium">
                {$language === "en" ? v.variable_name_en || v.variable_name : v.variable_name}
              </div>
              <div class="mt-1 font-mono font-bold text-xs text-white truncate">
                {v.raw_display}
              </div>
              {#if v.previous_display || v.delta_display}
                <div class="mt-0.5 text-[9px] font-mono text-slate-500 truncate">
                  {v.previous_display ? `vs ${v.previous_display}` : ""} {v.delta_display ? `· ${v.delta_display}` : ""}
                </div>
              {/if}
              <div class="mt-1.5 flex items-center justify-between text-[9px] text-slate-400">
                <span
                  class={v.health_status === "WASPADA"
                    ? "text-rose-400 font-semibold"
                    : v.health_status === "MODERAT"
                    ? "text-amber-300 font-semibold"
                    : "text-emerald-400 font-semibold"}
                >
                  {v.health_status}
                </span>
                <span class="font-mono text-slate-300">+{v.weighted_score}</span>
              </div>
            </div>
          {/each}
        </div>
      </div>
    {/if}
    {:else if isLoading}
      <div class="py-10 text-center text-xs text-slate-400 font-mono">
        {$language === "en" ? "Loading live 7-variable Indonesian macro synthesis..." : "Memuat sintesis 7 variabel makroekonomi Indonesia..."}
      </div>
    {:else}
      <div class="py-8 px-4 rounded-xl bg-[#060911] border border-rose-500/20 text-center space-y-3">
        <p class="text-xs text-rose-300 font-medium">{errorMsg || ($language === "en" ? "No IDX macro snapshot available yet." : "Data makro IDX belum tersedia.")}</p>
        <button
          type="button"
          on:click={() => loadData(true)}
          class="px-4 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-white border border-white/10"
        >
          {$language === "en" ? "Retry Fetch" : "Muat Ulang Data"}
        </button>
      </div>
    {/if}
  </section>

  <section class="bg-[#0A0E17] border border-white/5 rounded-2xl p-5 sm:p-6 shadow-2xl backdrop-blur-md">
    <div class="flex items-start justify-between gap-4 flex-wrap border-b border-white/5 pb-4 mb-5">
      <div>
        <h3 class="section-title-dashboard flex items-center gap-2">
          <Coins size={20} class="text-amber-400" />
          {$t("stocks.commodity_radar")}
        </h3>
        <p class="section-subtitle-dashboard max-w-3xl">
          {$t("stocks.commodity_radar_sub")}
        </p>
      </div>

      <!-- Classification Filter Buttons: Bullish / Bearish / All -->
      <div class="flex items-center gap-1.5 bg-[#060911] p-1 rounded-xl border border-white/5 flex-wrap">
        <button
          type="button"
          on:click={() => (momentumFilter = "bullish")}
          class={`px-3 py-1.5 rounded-lg text-xs font-mono font-bold transition-all cursor-pointer min-h-[36px] flex items-center gap-1.5 ${
            momentumFilter === "bullish"
              ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 shadow-sm"
              : "text-slate-400 hover:text-slate-200 border border-transparent"
          }`}
        >
          <TrendUp size={13} />
          <span>{$t("stocks.filter_bullish")}</span>
          <span class="px-1.5 py-0.5 rounded bg-black/30 text-[10px]">{bullishList.length}</span>
        </button>

        <button
          type="button"
          on:click={() => (momentumFilter = "bearish")}
          class={`px-3 py-1.5 rounded-lg text-xs font-mono font-bold transition-all cursor-pointer min-h-[36px] flex items-center gap-1.5 ${
            momentumFilter === "bearish"
              ? "bg-rose-500/20 text-rose-300 border border-rose-500/40 shadow-sm"
              : "text-slate-400 hover:text-slate-200 border border-transparent"
          }`}
        >
          <TrendDown size={13} />
          <span>{$t("stocks.filter_bearish")}</span>
          <span class="px-1.5 py-0.5 rounded bg-black/30 text-[10px]">{bearishList.length}</span>
        </button>

        <button
          type="button"
          on:click={() => (momentumFilter = "all")}
          class={`px-3 py-1.5 rounded-lg text-xs font-mono font-bold transition-all cursor-pointer min-h-[36px] flex items-center gap-1.5 ${
            momentumFilter === "all"
              ? "bg-slate-700/80 text-white border border-white/15 shadow-sm"
              : "text-slate-400 hover:text-slate-200 border border-transparent"
          }`}
        >
          <span>{$t("stocks.filter_all")}</span>
          <span class="px-1.5 py-0.5 rounded bg-black/30 text-[10px]">{commodityItems.length}</span>
        </button>
      </div>
    </div>

    {#if filteredCommodities.length === 0}
      <div class="p-6 text-center text-sm text-slate-400 bg-[#060911] border border-white/5 rounded-xl">
        {momentumFilter === "bullish"
          ? $t("stocks.no_bullish_commodities")
          : $t("stocks.no_bearish_commodities")}
      </div>
    {:else}
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
        {#each filteredCommodities as comm}
          {@const isBull = comm.is_rallying || comm.change_pct >= 0}
          <div class="bg-[#060911] border border-white/5 rounded-xl p-4 flex flex-col justify-between hover:border-white/10 transition-all shadow-sm group">
            <div>
              <div class="flex items-center justify-between gap-2 mb-2">
                <span
                  class="text-xs sm:text-sm font-bold text-white font-outfit truncate"
                  title={$language === "en" ? comm.commodity_name_en || comm.commodity_name : comm.commodity_name}
                >
                  {$language === "en" ? comm.commodity_name_en || comm.commodity_name : comm.commodity_name}
                </span>

                <span
                  class={`px-2 py-0.5 rounded text-[9px] font-extrabold font-mono border shrink-0 flex items-center gap-1 ${
                    isBull
                      ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                      : "bg-rose-500/15 text-rose-300 border-rose-500/30"
                  }`}
                >
                  {#if isBull}
                    <TrendUp size={10} />
                    <span>{$t("stocks.bullish_momentum_badge")}</span>
                  {:else}
                    <TrendDown size={10} />
                    <span>{$t("stocks.bearish_momentum_badge")}</span>
                  {/if}
                </span>
              </div>

              <div class="flex items-center justify-between gap-2 mt-1 mb-3">
                <div class="flex items-baseline gap-1">
                  <span class="text-lg font-extrabold font-mono text-white">
                    {comm.current_price.toLocaleString("en-US", {
                      minimumFractionDigits: comm.current_price < 10 ? 2 : 1,
                      maximumFractionDigits: 2,
                    })}
                  </span>
                  <span class="text-[10px] text-slate-400 font-mono">
                    {comm.price_unit}
                  </span>
                </div>

                <div class="flex items-center gap-1.5 shrink-0">
                  <span class="px-2 py-0.5 rounded text-[10px] font-bold font-mono bg-amber-500/15 text-amber-300 border border-amber-500/30">
                    {comm.catalyst_badge}
                  </span>

                  <span
                    class={`px-2 py-0.5 rounded text-[10px] font-bold font-mono border ${
                      comm.change_pct >= 0
                        ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                        : "bg-rose-500/15 text-rose-300 border-rose-500/30"
                    }`}
                  >
                    {comm.change_pct >= 0 ? "+" : ""}{comm.change_pct.toFixed(2)}%
                  </span>
                </div>
              </div>
            </div>

            <div class="pt-3 border-t border-white/5">
              <div class="text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-2 flex items-center justify-between">
                <span>{$t("stocks.tradable_bei_stocks")}</span>
                <span class="text-[9px] text-slate-400">{$t("stocks.click_for_detail")}</span>
              </div>

              <div class="flex items-center gap-1.5 flex-wrap">
                {#each comm.tradable_stocks as stock}
                  <button
                    type="button"
                    on:click={() => handleStockClick(stock.ticker, stock.company_name)}
                    class="px-2.5 py-1 rounded-md text-xs font-mono font-bold bg-slate-800/90 hover:bg-[#E1242E] text-slate-200 hover:text-white border border-white/10 hover:border-[#E1242E] transition-all cursor-pointer shadow-sm active:scale-95 min-h-[38px] sm:min-h-[32px] flex items-center gap-1"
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
    {/if}
  </section>
</div>
