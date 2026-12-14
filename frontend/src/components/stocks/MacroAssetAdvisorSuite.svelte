<script lang="ts">
  import { onMount } from "svelte";
  import { language } from "../../lib/i18n";
  import { formatCleanLabel, formatHealthLabel, formatUiError } from "../../lib/utils/format";
  import {
    apiFetchSWR,
    getSyncCache,
    setSyncCache,
  } from "../../services/apiClient";
  import {
    layoutPrefs,
    advisorRefreshTick,
  } from "../../lib/stores/layoutPreferences";
  import CategorizedNewsSummarySection from "./CategorizedNewsSummarySection.svelte";
  import CyberneticConvictionGauge from "../common/CyberneticConvictionGauge.svelte";
  import GoldAnalysisCtaCard from "./GoldAnalysisCtaCard.svelte";
  import MarketChartHero from "./MarketChartHero.svelte";
  import type { MarketBarometerItem } from "../../models/stockGrid.types";
  import { triggerFloatingMarketAnalysis } from "../../controllers/chatController";
  import {
    ArrowUpRight,
    Bank,
    ChartBar,
    Compass,
    Crown,
    CurrencyDollar,
    FileText,
    Robot,
    Sparkle,
    TrendUp,
    TrendDown,
    X,
  } from "phosphor-svelte";

  export let barometerItems: MarketBarometerItem[] = [];
  export let onSelectInstrument: (ticker: string) => void = () => {};

  let advisorData: any = null;
  let isLoading: boolean = true;
  let isRefreshing: boolean = false;
  let errorMsg: string | null = null;
  let mounted: boolean = false;
  let lastRefreshTick: number = 0;
  let selectedDetailReport: any | null = null;

  const ASSET_LOGOS: Record<string, string> = {
    IDX_EQUITIES: "/assets/logos/idx-logo.webp",
    US_EQUITIES: "/assets/logos/snp500-logo.webp",
    GOLD_SILVER: "/assets/logos/xau.webp",
    BTC_CRYPTO: "/assets/logos/btc.webp",
    // COMMODITIES: '/assets/logos/cme-group.webp',
  };

  const ASSET_ROUTES: Record<string, string> = {
    IDX_EQUITIES: "/markets/idx",
    US_EQUITIES: "/markets/us",
    GOLD_SILVER: "/markets/gold",
    // BONDS: "/markets/macro",
    BTC_CRYPTO: "/markets/crypto",
    // COMMODITIES: "/markets/commodities",
    CASH_USD: "/markets/macro",
    CASH_IDR: "/markets/macro",
  };

  function actionBadgeLabel(action: string, lang: 'id' | 'en' = 'id'): string {
    const norm = String(action || "WAIT_AND_SEE").toUpperCase();
    if (norm === "ACCUMULATION") return "Accumulate";
    if (norm === "BUY") return "Buy / Invest";
    if (norm === "HOLD") return lang === "en" ? "Hold Cash" : "Tahan Kas";
    if (norm === "INVEST") return lang === "en" ? "Invest / Deploy" : "Alihkan ke Aset";
    if (norm === "WAIT_AND_SEE" || norm === "BE_CAREFUL" || norm === "SELL") return "Hold Cash / Sell";
    return formatCleanLabel(norm, "Hold Cash / Sell");
  }

  function actionBadgeClass(action: string): string {
    switch (String(action || "WAIT_AND_SEE").toUpperCase()) {
      case "BUY":
      case "HOLD":
        return "bg-emerald-500/20 text-emerald-300 border-emerald-500/50";
      case "ACCUMULATION":
        return "bg-amber-500/15 text-amber-300 border-amber-500/45";
      case "INVEST":
        return "bg-orange-500/20 text-orange-300 border-orange-500/50";
      case "WAIT_AND_SEE":
      case "BE_CAREFUL":
      case "SELL":
        return "bg-rose-500/20 text-rose-300 border-rose-500/50";
      default:
        return "bg-rose-500/20 text-rose-300 border-rose-500/50";
    }
  }

  function heroHighlightBorderClass(action: string): string {
    switch (String(action || "WAIT_AND_SEE").toUpperCase()) {
      case "BUY":
      case "HOLD":
        return "border-emerald-500/40";
      case "ACCUMULATION":
        return "border-amber-500/40";
      case "INVEST":
        return "border-orange-500/40";
      case "WAIT_AND_SEE":
      case "BE_CAREFUL":
      case "SELL":
        return "border-rose-500/40";
      default:
        return "border-white/15";
    }
  }

  function actionDotClass(action: string): string {
    switch (String(action || "WAIT_AND_SEE").toUpperCase()) {
      case "BUY":
      case "HOLD":
        return "bg-emerald-400";
      case "ACCUMULATION":
        return "bg-amber-400";
      case "INVEST":
        return "bg-orange-400";
      case "WAIT_AND_SEE":
      case "BE_CAREFUL":
      case "SELL":
        return "bg-rose-400";
      default:
        return "bg-rose-400";
    }
  }

  function healthBadgeClass(score?: number | null): string {
    if (score === null || score === undefined)
      return "text-slate-300 border-white/15 bg-slate-800/60";
    if (score >= 62)
      return "text-emerald-300 border-emerald-500/35 bg-emerald-500/15";
    if (score > 50)
      return "text-amber-300 border-amber-500/35 bg-amber-500/15";
    return "text-rose-300 border-rose-500/35 bg-rose-500/15";
  }

  function getWinningHorizon(rep: any): "SHORT_TERM" | "LONG_TERM" {
    if (
      rep?.best_horizon === "SHORT_TERM" ||
      rep?.best_horizon === "LONG_TERM"
    ) {
      return rep.best_horizon;
    }
    return Number(rep?.short_term_score || 0) >=
      Number(rep?.long_term_score || 0)
      ? "SHORT_TERM"
      : "LONG_TERM";
  }

  function horizonLabel(h?: string): string {
    return h === "SHORT_TERM" ? "Short-Term" : "Long-Term";
  }

  function getWinningDecision(rep: any): string {
    if (rep?.best_horizon_decision) return rep.best_horizon_decision;
    return getWinningHorizon(rep) === "SHORT_TERM"
      ? rep?.short_term_decision
      : rep?.long_term_decision;
  }

  function getWinningScore(rep: any): number | null {
    if (
      rep?.best_horizon_score !== undefined &&
      rep?.best_horizon_score !== null
    ) {
      return rep.best_horizon_score;
    }
    const winH = getWinningHorizon(rep);
    return winH === "SHORT_TERM"
      ? (rep?.short_term_score ?? null)
      : (rep?.long_term_score ?? null);
  }

  function openDetailModal(rep: any) {
    selectedDetailReport = rep;
  }

  function closeDetailModal() {
    selectedDetailReport = null;
  }

  function isMetricBearish(direction?: string): boolean {
    const norm = String(direction || "").toUpperCase();
    return (
      norm.includes("BEAR") || norm.includes("PRESSUR") || norm.includes("DOWN")
    );
  }

  $: subGridClass =
    $layoutPrefs.assetColumns === 1
      ? "grid-cols-1"
      : $layoutPrefs.assetColumns === 2
        ? "grid-cols-1 md:grid-cols-2"
        : "grid-cols-1 md:grid-cols-2 xl:grid-cols-3";

  $: allReports = Array.isArray(advisorData?.sub_agent_reports)
    ? advisorData.sub_agent_reports.filter(
        (r: any) => r.asset_class !== "COMMODITIES" && r.asset_class !== "BONDS",
      )
    : [];
  $: primaryFocus = advisorData?.primary_focus_decision;
  $: focusGroup = primaryFocus?.priority_1_group_decision?.chosen_group || "";
  $: focusWinnerClass =
    primaryFocus?.priority_2_subclass_selection?.chosen_asset_class ||
    allReports[0]?.asset_class;
  $: winnerReport =
    allReports.find((r: any) => r.asset_class === focusWinnerClass) ||
    allReports[0] ||
    null;
  $: remainingReports = winnerReport
    ? allReports.filter((r: any) => r.asset_class !== winnerReport.asset_class)
    : allReports;
  $: assetReports = remainingReports.filter(
    (r: any) => (r.asset_group || "ASSETS") === "ASSETS",
  );
  $: fiatReports = remainingReports.filter(
    (r: any) => r.asset_group === "FIAT",
  );
  $: fiatAssetAlt = primaryFocus?.asset_alternative_when_fiat_wins || null;

  const ASSET_CLASS_CHART_TICKER: Record<string, string> = {
    IDX_EQUITIES: "IHSG",
    US_EQUITIES: "SPX",
    GOLD_SILVER: "XAU",
    // BONDS: "US10Y",
    BTC_CRYPTO: "BTC",
    CASH_USD: "USD/IDR",
    CASH_IDR: "USD/IDR",
  };

  $: allAssetGroupReports = allReports.filter(
    (r: any) => (r.asset_group || "ASSETS") === "ASSETS",
  );
  $: allFiatGroupReports = allReports.filter(
    (r: any) => r.asset_group === "FIAT",
  );

  $: resolvedGaugeMode = (
    (focusGroup || winnerReport?.asset_group) === "FIAT" ? "fiat" : "assets"
  ) as "assets" | "fiat";

  $: gaugeTargetScore = getWinningScore(winnerReport) ?? 50;
  $: gaugeTargetDecision = getWinningDecision(winnerReport) || "WAIT_AND_SEE";
  $: gaugeTargetHorizon = getWinningHorizon(winnerReport);
  $: gaugeTargetName =
    $language === "en"
      ? winnerReport?.display_name_en || winnerReport?.asset_class || "Market"
      : winnerReport?.display_name_id || winnerReport?.asset_class || "Pasar";

  $: assetsSellCount = allAssetGroupReports.filter((r: any) => {
    const d = String(getWinningDecision(r) || "").toUpperCase();
    return d === "WAIT_AND_SEE" || d === "BE_CAREFUL" || d === "SELL";
  }).length;
  $: assetsNeutralCount = allAssetGroupReports.filter(
    (r: any) => String(getWinningDecision(r) || "").toUpperCase() === "ACCUMULATION",
  ).length;
  $: assetsBuyCount = allAssetGroupReports.filter(
    (r: any) => String(getWinningDecision(r) || "").toUpperCase() === "BUY",
  ).length;

  $: fiatInvestCount = allFiatGroupReports.filter(
    (r: any) => String(getWinningDecision(r) || "").toUpperCase() === "INVEST",
  ).length;
  $: fiatHoldCount = allFiatGroupReports.filter(
    (r: any) => String(getWinningDecision(r) || "").toUpperCase() === "HOLD",
  ).length;

  $: activeHomeChartTicker =
    ASSET_CLASS_CHART_TICKER[winnerReport?.asset_class || ""] || "IHSG";

  $: if (mounted && $advisorRefreshTick > lastRefreshTick) {
    lastRefreshTick = $advisorRefreshTick;
    loadAdvisor(true);
  }

  const ADVISOR_CACHE_MAX_AGE_MS = 24 * 60 * 60 * 1000;
  const ADVISOR_MIN_REVALIDATE_MS = 60 * 1000;

  function hasRenderableAdvisor(data: any): boolean {
    return Boolean(
      data &&
        data.primary_focus_decision?.priority_1_group_decision &&
        Array.isArray(data.sub_agent_reports) &&
        data.sub_agent_reports.length >= 6,
    );
  }

  async function loadAdvisor(force: boolean = false) {
    if (!force) {
      const cached = getSyncCache<any>(
        "/api/v1/macro/advisor",
        ADVISOR_CACHE_MAX_AGE_MS,
      );
      if (hasRenderableAdvisor(cached)) {
        advisorData = cached;
        isLoading = false;
      }
    }

    if (force) isRefreshing = true;
    else if (!advisorData) isLoading = true;
    errorMsg = null;

    try {
      const url = force
        ? "/api/v1/macro/advisor?force_refresh=true"
        : "/api/v1/macro/advisor";
      const res = await apiFetchSWR<any>(url, {
        forceRefresh: force,
        maxAgeMs: ADVISOR_CACHE_MAX_AGE_MS,
        minRevalidateIntervalMs: ADVISOR_MIN_REVALIDATE_MS,
        onCached: (cached) => {
          if (hasRenderableAdvisor(cached) && !advisorData) {
            advisorData = cached;
            isLoading = false;
          }
        },
      });
      if (hasRenderableAdvisor(res)) {
        advisorData = res;
        if (force) {
          setSyncCache("/api/v1/macro/advisor", res);
        }
      } else if (!advisorData) {
        errorMsg = formatUiError("Advisor snapshot empty", $language);
      }
    } catch (err: unknown) {
      if (!advisorData) {
        errorMsg = formatUiError(err, $language);
      }
    } finally {
      isLoading = false;
      isRefreshing = false;
    }
  }

  onMount(() => {
    lastRefreshTick = $advisorRefreshTick;
    mounted = true;
    loadAdvisor(false);
  });
</script>

<svelte:window
  on:keydown={(e) =>
    e.key === "Escape" && selectedDetailReport && closeDetailModal()}
/>

<div
  class={`w-full font-inter ${$layoutPrefs.compact ? "space-y-5" : "space-y-7"}`}
>
  {#if errorMsg && !advisorData}
    <div
      class="bg-[#0A0E17] border border-rose-500/30 rounded p-4 flex items-center justify-between gap-3 text-xs text-rose-300"
    >
      <span>{errorMsg}</span>
    </div>
  {:else if isLoading && !advisorData}
    <div class="space-y-5">
      <div class="h-8 w-56 rounded bg-[#0A0E17] animate-pulse"></div>
      <div
        class="h-48 rounded bg-[#0B1220] border border-white/10 animate-pulse"
      ></div>
      <div class={`grid ${subGridClass} gap-3`}>
        {#each Array(5) as _}
          <div
            class="h-48 rounded bg-[#0A0E17] border border-white/10 animate-pulse"
          ></div>
        {/each}
      </div>
    </div>
  {:else if advisorData}
    {#if winnerReport}
      {@const heroAction =
        primaryFocus?.priority_2_subclass_selection?.chosen_action ||
        getWinningDecision(winnerReport)}
      {@const heroScore =
        primaryFocus?.priority_2_subclass_selection?.chosen_score ??
        getWinningScore(winnerReport)}
      {@const heroHorizon =
        primaryFocus?.priority_2_subclass_selection?.chosen_horizon ||
        getWinningHorizon(winnerReport)}
      {@const heroGroup = focusGroup || winnerReport.asset_group || "ASSETS"}
      {@const heroName =
        $language === "en"
          ? primaryFocus?.priority_2_subclass_selection
              ?.chosen_display_name_en || winnerReport.display_name_en
          : primaryFocus?.priority_2_subclass_selection
              ?.chosen_display_name_id || winnerReport.display_name_id}
      {@const heroRoute =
        primaryFocus?.priority_2_subclass_selection?.target_route ||
        winnerReport.target_route ||
        ASSET_ROUTES[winnerReport.asset_class] ||
        "/markets/macro"}
      {@const heroLogo = ASSET_LOGOS[winnerReport.asset_class]}

      <section
        aria-label={$language === "en"
          ? "AI Recommendation"
          : "Rekomendasi AI"}
        class="space-y-4"
      >
        <h2 class="section-title-dashboard flex items-center gap-2">
          <Sparkle size={20} weight="fill" class="text-[#E1242E] shrink-0" />
          <span>
            {$language === "en" ? "AI Recommendation" : "Rekomendasi AI"}
          </span>
        </h2>

        <MarketChartHero
          {barometerItems}
          selectedTicker={activeHomeChartTicker}
          compactSpacing={true}
          showCommoditiesGrid={false}
        >
          <CyberneticConvictionGauge
            slot="right-panel"
            gaugeMode={resolvedGaugeMode}
            convictionScore={gaugeTargetScore}
            actionOverride={gaugeTargetDecision}
            verdictLabel={gaugeTargetDecision}
            bias={gaugeTargetScore >= 52 ? "BULLISH" : "BEARISH"}
            sellCount={resolvedGaugeMode === "fiat" ? fiatInvestCount : assetsSellCount}
            neutralCount={resolvedGaugeMode === "fiat" ? 0 : assetsNeutralCount}
            buyCount={resolvedGaugeMode === "fiat" ? fiatHoldCount : assetsBuyCount}
            activeDesks={resolvedGaugeMode === "fiat" ? allFiatGroupReports.length : allAssetGroupReports.length}
            totalDesks={resolvedGaugeMode === "fiat" ? allFiatGroupReports.length : allAssetGroupReports.length}
            catalystName={`${gaugeTargetName} · ${horizonLabel(gaugeTargetHorizon)}`}
            targetPips={
              winnerReport?.technical_summary?.rsi_14 != null
                ? `RSI ${Number(winnerReport.technical_summary.rsi_14).toFixed(1)} · ${formatCleanLabel(winnerReport.technical_summary.trend_state, "LIVE")}`
                : actionBadgeLabel(gaugeTargetDecision, $language)
            }
            maxWidthClass="max-w-none"
          />
        </MarketChartHero>

        <div
          class={`min-w-0 overflow-hidden bg-[#0B1220] border ${heroHighlightBorderClass(heroAction)} rounded ${$layoutPrefs.compact ? "p-3.5 sm:p-4" : "p-4 sm:p-5"}`}
        >
          <div class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
            <div class="lg:col-span-5 space-y-3">
              <div class="flex items-start justify-between gap-2">
                <div class="flex items-center gap-3 min-w-0">
                  <a
                    href={heroRoute}
                    aria-label={$language === "en"
                      ? `Open ${heroName} page`
                      : `Buka halaman ${heroName}`}
                    title={$language === "en"
                      ? `Open ${heroName} page`
                      : `Buka halaman ${heroName}`}
                    class="shrink-0 hover:opacity-85 transition-opacity cursor-pointer"
                  >
                    {#if heroLogo}
                      <img
                        src={heroLogo}
                        alt={winnerReport.benchmark_ticker}
                        class="w-11 h-11 rounded bg-[#060911] border border-white/15 p-1 object-contain"
                      />
                    {:else if winnerReport.asset_class === "CASH_USD"}
                      <div
                        class="w-11 h-11 rounded bg-[#060911] border border-emerald-500/35 flex items-center justify-center text-emerald-300"
                      >
                        <CurrencyDollar size={22} weight="bold" />
                      </div>
                    {:else if winnerReport.asset_class === "CASH_IDR"}
                      <div
                        class="w-11 h-11 rounded bg-[#060911] border border-rose-500/35 flex items-center justify-center text-sm font-mono font-bold text-rose-300"
                      >
                        Rp
                      </div>
                    {:else}
                      <div
                        class="w-11 h-11 rounded bg-[#060911] border border-white/15 flex items-center justify-center text-sky-400"
                      >
                        <Bank size={22} weight="bold" />
                      </div>
                    {/if}
                  </a>

                  <div class="min-w-0">
                    <div class="flex items-center gap-2">
                      <h3
                        class="text-lg sm:text-xl font-outfit font-extrabold text-white tracking-tight truncate"
                      >
                        {heroName}
                      </h3>
                      <a
                        href={heroRoute}
                        aria-label={$language === "en"
                          ? `Open ${heroName} detail page`
                          : `Lihat halaman ${heroName}`}
                        title={$language === "en"
                          ? `Open ${heroName} detail page`
                          : `Lihat halaman ${heroName}`}
                        class="p-1 rounded bg-[#060911] hover:bg-slate-800 border border-white/15 text-slate-300 hover:text-white transition-colors cursor-pointer shrink-0"
                      >
                        <ArrowUpRight size={13} />
                      </a>
                    </div>
                    <div
                      class="text-xs font-mono text-slate-400 truncate mt-0.5"
                    >
                      {winnerReport.benchmark_ticker}
                    </div>
                  </div>
                </div>
              </div>

              <div class="flex flex-wrap items-center gap-1.5 text-[11px] max-w-full">
                <span
                  class="inline-flex items-center whitespace-nowrap max-w-full truncate px-2 py-0.5 rounded bg-[#060911] border border-white/15 text-slate-200 font-bold uppercase"
                >
                  {heroGroup === "FIAT" ? "Fiat" : ($language === "en" ? "Assets" : "Aset")}
                </span>
                <span
                  class="inline-flex items-center whitespace-nowrap max-w-full truncate px-2 py-0.5 rounded bg-sky-500/15 border border-sky-500/35 text-sky-300 font-semibold"
                >
                  {horizonLabel(heroHorizon)}
                </span>
                <span
                  class={`inline-flex items-center gap-1.5 whitespace-nowrap max-w-full truncate px-2.5 py-0.5 rounded font-bold tracking-wide border ${actionBadgeClass(heroAction)}`}
                >
                  <span
                    class={`w-1.5 h-1.5 rounded-full shrink-0 ${actionDotClass(heroAction)}`}
                  ></span>
                  {actionBadgeLabel(heroAction, $language)}
                </span>
                <span
                  class={`inline-flex items-center gap-1 whitespace-nowrap max-w-full truncate px-2 py-0.5 rounded border font-semibold ${healthBadgeClass(heroScore)}`}
                >
                  <span class="font-mono tabular-nums">
                    {heroScore != null ? `${heroScore}/100` : "-"}
                  </span>
                  · {formatHealthLabel(winnerReport.health_label, $language)}
                </span>
              </div>

              <div
                class="flex items-center justify-between gap-2 flex-wrap pt-1"
              >
                {#if winnerReport.example_instruments?.length > 0}
                  <div class="flex flex-wrap items-center gap-1.5">
                    {#each winnerReport.example_instruments as inst}
                      <button
                        type="button"
                        on:click={() => onSelectInstrument(inst)}
                        class="px-2 py-0.5 rounded bg-[#060911] hover:bg-slate-800 border border-white/10 text-[10px] font-mono text-slate-300 hover:text-white cursor-pointer"
                      >
                        {inst}
                      </button>
                    {/each}
                  </div>
                {/if}
                <button
                  type="button"
                  on:click={() => openDetailModal(winnerReport)}
                  class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[#060911] hover:bg-slate-800 border border-white/10 text-[11px] font-medium text-slate-300 hover:text-white transition-colors cursor-pointer shrink-0 ml-auto"
                >
                  <FileText size={12} />
                  <span>
                    {$language === "en" ? "Read More" : "Selengkapnya"}
                  </span>
                </button>
              </div>
            </div>

            <div
              class="lg:col-span-7 bg-[#060911] border border-white/10 rounded p-3.5 space-y-2.5"
            >
              <div class="text-xs leading-snug text-slate-100 font-medium line-clamp-2">
                {formatCleanLabel(
                  $language === "en"
                    ? primaryFocus?.priority_2_subclass_selection?.subclass_rationale_en ||
                        winnerReport.newbie_action_en ||
                        primaryFocus?.priority_1_group_decision?.group_rationale_en ||
                        winnerReport.reasoning_en
                    : primaryFocus?.priority_2_subclass_selection?.subclass_rationale_id ||
                        winnerReport.newbie_action_id ||
                        primaryFocus?.priority_1_group_decision?.group_rationale_id ||
                        winnerReport.reasoning_id,
                )}
              </div>

              <div
                class="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-2 border-t border-white/10 text-xs"
              >
                <div
                  class="bg-[#0A0E17] border border-white/5 rounded px-2.5 py-1.5"
                >
                  <div class="text-[11px] text-slate-300 font-semibold mb-0.5">
                    1. {$language === "en" ? "Macro" : "Makro"}
                  </div>
                  <div
                    class="text-slate-400 line-clamp-2 leading-snug text-[11px]"
                  >
                    {formatCleanLabel(
                      $language === "en"
                        ? winnerReport.tier_1_macro_en
                        : winnerReport.tier_1_macro_id,
                    )}
                  </div>
                </div>

                <div
                  class="bg-[#0A0E17] border border-white/5 rounded px-2.5 py-1.5"
                >
                  <div class="text-[11px] text-slate-300 font-semibold mb-0.5">
                    2. {$language === "en" ? "Sector" : "Sektor"}
                  </div>
                  <div
                    class="text-slate-400 line-clamp-2 leading-snug text-[11px]"
                  >
                    {formatCleanLabel(
                      $language === "en"
                        ? winnerReport.tier_2_sector_en
                        : winnerReport.tier_2_sector_id,
                    )}
                  </div>
                </div>

                <div
                  class="bg-[#0A0E17] border border-white/5 rounded px-2.5 py-1.5"
                >
                  <div class="text-[11px] text-slate-300 font-semibold mb-0.5">
                    3. {$language === "en" ? "Tech" : "Teknikal"}
                  </div>
                  <div
                    class="text-slate-400 line-clamp-2 leading-snug text-[11px]"
                  >
                    {formatCleanLabel(
                      $language === "en"
                        ? winnerReport.tier_3_instrument_en
                        : winnerReport.tier_3_instrument_id,
                    )}
                  </div>
                </div>
              </div>

              <div
                class="pt-1.5 border-t border-white/5 text-[11px] flex flex-wrap items-center justify-between gap-2 text-slate-300"
              >
                <span>
                  RSI: <strong class="font-mono tabular-nums text-white">
                    {winnerReport.technical_summary
                      ? winnerReport.technical_summary.rsi_14.toFixed(1)
                      : "-"}
                  </strong>
                </span>
                <span>
                  EMA21:
                  <strong
                    class={`font-mono tabular-nums ${winnerReport.technical_summary && winnerReport.technical_summary.ma_distance_pct >= 0 ? "text-amber-300" : "text-emerald-300"}`}
                  >
                    {winnerReport.technical_summary
                      ? `${winnerReport.technical_summary.ma_distance_pct >= 0 ? "+" : ""}${winnerReport.technical_summary.ma_distance_pct.toFixed(2)}%`
                      : "-"}
                  </strong>
                </span>
                <span>
                  SMC: <strong class="text-sky-300 font-semibold">
                    {formatCleanLabel(winnerReport.technical_summary?.smc_bias)}
                  </strong>
                </span>
              </div>
            </div>
          </div>

          {#if heroGroup === "FIAT" && fiatAssetAlt}
            {@const altLogo = ASSET_LOGOS[fiatAssetAlt.asset_class]}
            {@const altName =
              $language === "en"
                ? fiatAssetAlt.display_name_en
                : fiatAssetAlt.display_name_id}
            {@const altRoute =
              fiatAssetAlt.target_route ||
              ASSET_ROUTES[fiatAssetAlt.asset_class] ||
              "/markets/macro"}

            <div class="mt-3.5 pt-3.5 border-t border-white/10">
              <div
                class="min-w-0 overflow-hidden bg-[#060911] border border-white/10 rounded p-3 flex flex-col md:flex-row md:items-center justify-between gap-3"
              >
                <div class="flex items-start gap-3 min-w-0">
                  <a
                    href={altRoute}
                    aria-label={$language === "en"
                      ? `Open ${altName} page`
                      : `Buka halaman ${altName}`}
                    class="shrink-0 hover:opacity-85 transition-opacity cursor-pointer"
                  >
                    {#if altLogo}
                      <img
                        src={altLogo}
                        alt={fiatAssetAlt.benchmark_ticker}
                        class="w-9 h-9 rounded bg-[#0A0E17] border border-white/10 p-0.5 object-contain"
                      />
                    {:else}
                      <div
                        class="w-9 h-9 rounded bg-[#0A0E17] border border-white/10 flex items-center justify-center text-sky-400"
                      >
                        <Bank size={18} weight="bold" />
                      </div>
                    {/if}
                  </a>

                  <div class="min-w-0 space-y-1">
                    <div class="flex flex-wrap items-center gap-1.5">
                      <span
                        class="text-[11px] font-semibold uppercase tracking-wide text-amber-300"
                      >
                        {$language === "en"
                          ? "Best Asset Alternative"
                          : "Alternatif Investasi Aset"}
                      </span>
                      <span class="text-slate-600">·</span>
                      <a
                        href={altRoute}
                        class="inline-flex items-center gap-1 text-xs sm:text-sm font-outfit font-bold text-white hover:underline cursor-pointer"
                      >
                        <span>{altName}</span>
                        <ArrowUpRight size={12} class="text-slate-400" />
                      </a>
                    </div>
                    <div class="text-xs text-slate-300 leading-snug line-clamp-2">
                      {formatCleanLabel(
                        $language === "en"
                          ? fiatAssetAlt.rationale_en
                          : fiatAssetAlt.rationale_id,
                      )}
                    </div>
                  </div>
                </div>

                <div
                  class="flex flex-wrap items-center gap-1.5 text-[10px] min-w-0 max-w-full"
                >
                  <span
                    class="inline-flex items-center whitespace-nowrap max-w-full truncate px-2 py-0.5 rounded bg-sky-500/15 border border-sky-500/35 text-sky-300 font-semibold"
                  >
                    {horizonLabel(fiatAssetAlt.best_horizon)}
                  </span>
                  <span
                    class={`inline-flex items-center gap-1 whitespace-nowrap max-w-full truncate px-2 py-0.5 rounded font-bold tracking-wide border ${actionBadgeClass(fiatAssetAlt.action)}`}
                  >
                    <span
                      class={`w-1.5 h-1.5 rounded-full shrink-0 ${actionDotClass(fiatAssetAlt.action)}`}
                    ></span>
                    {actionBadgeLabel(fiatAssetAlt.action, $language)}
                  </span>
                  <span
                    class={`inline-flex items-center whitespace-nowrap max-w-full truncate px-2 py-0.5 rounded border font-mono tabular-nums font-semibold ${healthBadgeClass(fiatAssetAlt.score)}`}
                  >
                    {fiatAssetAlt.score}/100
                  </span>
                </div>
              </div>
            </div>
          {/if}
        </div>
      </section>
    {/if}

    <section
      aria-label={$language === "en"
        ? "Primary Investment Guide"
        : "Panduan Utama Investasi"}
      class="space-y-3"
    >
      <h2 class="section-title-dashboard flex items-center gap-2">
        <Compass size={20} weight="bold" class="text-sky-400 shrink-0" />
        <span>
          {$language === "en"
            ? "Primary Investment Guide"
            : "Panduan Utama Investasi"}
        </span>
      </h2>

      <div
        class={`bg-[#0A0E17] border border-white/10 rounded space-y-5 ${$layoutPrefs.compact ? "p-3.5" : "p-4 sm:p-5"}`}
      >
        {#each [{ key: "ASSETS", title: "Assets", items: assetReports }, { key: "FIAT", title: "Fiat", items: fiatReports }] as sectionGroup}
          {#if sectionGroup.items.length > 0}
            <div class="space-y-2.5">
              <div
                class="flex items-center justify-between border-b border-white/10 pb-1.5"
              >
                <span
                  class="text-xs font-semibold uppercase tracking-wider text-slate-300"
                >
                  {sectionGroup.title}
                </span>
                <span class="text-[11px] font-mono tabular-nums text-slate-400">
                  {sectionGroup.items.length}
                </span>
              </div>

              <div
                class={`grid ${sectionGroup.key === "FIAT" && $layoutPrefs.assetColumns === 3 ? "grid-cols-1 md:grid-cols-2" : subGridClass} gap-3`}
              >
                {#each sectionGroup.items as rep}
                  {@const winHorizon = getWinningHorizon(rep)}
                  {@const winDecision = getWinningDecision(rep)}
                  {@const winScore = getWinningScore(rep)}
                  {@const logoSrc = ASSET_LOGOS[rep.asset_class]}
                  {@const repName =
                    $language === "en"
                      ? rep.display_name_en
                      : rep.display_name_id}
                  {@const cardRoute =
                    rep.target_route ||
                    ASSET_ROUTES[rep.asset_class] ||
                    "/markets/macro"}

                  <div
                    class={`min-w-0 overflow-hidden bg-[#060911] border border-white/10 rounded flex flex-col justify-between gap-2.5 ${$layoutPrefs.compact ? "p-3" : "p-3.5"}`}
                  >
                    <div class="space-y-2.5 min-w-0">
                      <div class="flex flex-col sm:flex-row sm:items-start justify-between gap-2 min-w-0">
                        <div class="flex items-center gap-2.5 min-w-0">
                          <a
                            href={cardRoute}
                            aria-label={$language === "en"
                              ? `Open ${repName} page`
                              : `Buka halaman ${repName}`}
                            title={$language === "en"
                              ? `Open ${repName} page`
                              : `Buka halaman ${repName}`}
                            class="shrink-0 hover:opacity-85 transition-opacity cursor-pointer"
                          >
                            {#if logoSrc}
                              <img
                                src={logoSrc}
                                alt={rep.benchmark_ticker}
                                class="w-8 h-8 rounded bg-[#0A0E17] border border-white/10 p-0.5 object-contain"
                              />
                            {:else if rep.asset_class === "CASH_USD"}
                              <div
                                class="w-8 h-8 rounded bg-[#0A0E17] border border-emerald-500/30 flex items-center justify-center text-emerald-300"
                              >
                                <CurrencyDollar size={16} weight="bold" />
                              </div>
                            {:else if rep.asset_class === "CASH_IDR"}
                              <div
                                class="w-8 h-8 rounded bg-[#0A0E17] border border-rose-500/30 flex items-center justify-center text-[11px] font-mono font-bold text-rose-300"
                              >
                                Rp
                              </div>
                            {:else}
                              <div
                                class="w-8 h-8 rounded bg-[#0A0E17] border border-white/10 flex items-center justify-center text-sky-400"
                              >
                                <Bank size={16} weight="bold" />
                              </div>
                            {/if}
                          </a>

                          <div class="min-w-0">
                            <div class="flex items-center gap-1.5">
                              <h3
                                class="text-sm font-outfit font-bold text-white truncate"
                              >
                                {repName}
                              </h3>
                              <a
                                href={cardRoute}
                                aria-label={$language === "en"
                                  ? `View ${repName} detail page`
                                  : `Lihat halaman ${repName}`}
                                title={$language === "en"
                                  ? `Open ${repName} page`
                                  : `Buka halaman ${repName}`}
                                class="p-0.5 rounded bg-[#0A0E17] hover:bg-slate-800 border border-white/10 text-slate-400 hover:text-white transition-colors cursor-pointer shrink-0"
                              >
                                <ArrowUpRight size={12} />
                              </a>
                            </div>
                            <div
                              class="text-[10px] font-mono text-slate-400 truncate"
                            >
                              {rep.benchmark_ticker}
                            </div>
                          </div>
                        </div>

                        <div class="flex flex-col items-start sm:items-end gap-1 min-w-0 max-w-full sm:shrink-0">
                          <div class="flex flex-wrap items-center gap-1 max-w-full">
                            <span
                              class="inline-flex items-center whitespace-nowrap max-w-full truncate px-1.5 py-0.5 rounded text-[10px] font-semibold bg-sky-500/15 text-sky-300 border border-sky-500/35"
                            >
                              {horizonLabel(winHorizon)}
                            </span>
                            <span
                              class={`inline-flex items-center gap-1.5 whitespace-nowrap max-w-full truncate px-2 py-0.5 rounded text-[10px] font-bold tracking-wide border ${actionBadgeClass(winDecision)}`}
                            >
                              <span
                                class={`w-1.5 h-1.5 rounded-full shrink-0 ${actionDotClass(winDecision)}`}
                              ></span>
                              {actionBadgeLabel(winDecision, $language)}
                            </span>
                          </div>
                          <span
                            class={`inline-flex items-center gap-1 whitespace-nowrap max-w-full truncate px-1.5 py-0.5 rounded text-[10px] font-semibold border ${healthBadgeClass(winScore)}`}
                          >
                            <span class="font-mono tabular-nums">
                              {winScore != null ? `${winScore}/100` : "-"}
                            </span>
                            · {formatHealthLabel(rep.health_label, $language)}
                          </span>
                        </div>
                      </div>

                      <div
                        class="bg-[#0A0E17] border border-white/10 rounded p-2.5 space-y-2"
                      >
                        <div class="text-xs text-slate-100 leading-snug font-medium line-clamp-2">
                          {formatCleanLabel(
                            $language === "en"
                              ? rep.newbie_action_en || rep.reasoning_en
                              : rep.newbie_action_id || rep.reasoning_id,
                          )}
                        </div>

                        <div
                          class="space-y-1 pt-1.5 border-t border-white/5 text-[11px] leading-snug"
                        >
                          <div class="flex items-start gap-1.5">
                            <span class="font-semibold text-slate-300 shrink-0">
                              1. {$language === "en" ? "Macro" : "Makro"}:
                            </span>
                            <span class="text-slate-400 line-clamp-1">
                              {formatCleanLabel(
                                $language === "en"
                                  ? rep.tier_1_macro_en
                                  : rep.tier_1_macro_id,
                              )}
                            </span>
                          </div>
                          <div class="flex items-start gap-1.5">
                            <span class="font-semibold text-slate-300 shrink-0">
                              2. {$language === "en" ? "Sector" : "Sektor"}:
                            </span>
                            <span class="text-slate-400 line-clamp-1">
                              {formatCleanLabel(
                                $language === "en"
                                  ? rep.tier_2_sector_en
                                  : rep.tier_2_sector_id,
                              )}
                            </span>
                          </div>
                          <div class="flex items-start gap-1.5">
                            <span class="font-semibold text-slate-300 shrink-0">
                              3. {$language === "en" ? "Tech" : "Teknikal"}:
                            </span>
                            <span class="text-slate-400 line-clamp-1">
                              {formatCleanLabel(
                                $language === "en"
                                  ? rep.tier_3_instrument_en
                                  : rep.tier_3_instrument_id,
                              )}
                            </span>
                          </div>
                        </div>

                        <div
                          class="pt-1.5 border-t border-white/5 text-[10px] flex flex-wrap items-center justify-between gap-2 text-slate-300"
                        >
                          <span>
                            RSI: <strong
                              class="font-mono tabular-nums text-white"
                            >
                              {rep.technical_summary
                                ? rep.technical_summary.rsi_14.toFixed(1)
                                : "-"}
                            </strong>
                          </span>
                          <span>
                            EMA21:
                            <strong
                              class={`font-mono tabular-nums ${rep.technical_summary && rep.technical_summary.ma_distance_pct >= 0 ? "text-amber-300" : "text-emerald-300"}`}
                            >
                              {rep.technical_summary
                                ? `${rep.technical_summary.ma_distance_pct >= 0 ? "+" : ""}${rep.technical_summary.ma_distance_pct.toFixed(2)}%`
                                : "-"}
                            </strong>
                          </span>
                          <span>
                            SMC: <strong class="text-sky-300 font-semibold">
                              {formatCleanLabel(
                                rep.technical_summary?.smc_bias,
                              )}
                            </strong>
                          </span>
                        </div>
                      </div>
                    </div>

                    <div
                      class="flex items-center justify-between gap-2 pt-2 border-t border-white/10"
                    >
                      <div class="flex flex-wrap gap-1">
                        {#each rep.example_instruments || [] as inst}
                          <button
                            type="button"
                            on:click={() => onSelectInstrument(inst)}
                            class="px-1.5 py-0.5 rounded bg-[#0A0E17] hover:bg-slate-800 border border-white/10 text-[10px] font-mono text-slate-300 hover:text-white cursor-pointer"
                          >
                            {inst}
                          </button>
                        {/each}
                      </div>

                      <button
                        type="button"
                        on:click={() => openDetailModal(rep)}
                        class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[#0A0E17] hover:bg-slate-800 border border-white/10 text-[11px] font-medium text-slate-300 hover:text-white transition-colors cursor-pointer shrink-0"
                      >
                        <FileText size={12} />
                        <span>
                          {$language === "en" ? "Read More" : "Selengkapnya"}
                        </span>
                      </button>
                    </div>
                  </div>
                {/each}
              </div>
            </div>
          {/if}
        {/each}
      </div>
    </section>

    {#if advisorData.fx_saving_verdict}
      {@const fxv = advisorData.fx_saving_verdict}
      <section
        aria-label={$language === "en"
          ? "Cash Liquidity Guide"
          : "Panduan Simpan Kas USD vs Rupiah"}
        class="space-y-3"
      >
        <h2 class="section-title-dashboard flex items-center gap-2">
          <CurrencyDollar size={20} weight="bold" class="text-emerald-400 shrink-0" />
          <span>
            {$language === "en"
              ? "Cash Liquidity: USD vs IDR"
              : "Panduan Simpan Kas: USD vs Rupiah"}
          </span>
        </h2>

        <div
          class={`bg-[#0A0E17] border border-white/10 rounded flex flex-col md:flex-row md:items-center justify-between gap-3 ${$layoutPrefs.compact ? "p-3.5" : "p-4"}`}
        >
          <div class="space-y-1.5 min-w-0">
            <div class="flex items-center gap-2 flex-wrap">
              <span
                class={`px-2 py-0.5 rounded text-[10px] font-bold border ${
                  fxv.preferred_currency === "USD"
                    ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                    : fxv.preferred_currency === "IDR"
                      ? "border-cyan-500/40 bg-cyan-500/15 text-cyan-300"
                      : "border-slate-500/40 bg-slate-700/40 text-slate-200"
                }`}
              >
                {formatCleanLabel(fxv.preferred_currency)}
              </span>
              <h3 class="text-sm font-outfit font-bold text-white">
                {formatCleanLabel(
                  $language === "en" ? fxv.headline_en : fxv.headline_id,
                )}
              </h3>
            </div>
            <div class="text-xs text-slate-300 leading-snug line-clamp-2">
              {formatCleanLabel(
                $language === "en" ? fxv.summary_en : fxv.summary_id,
              )}
            </div>
          </div>

          <div
            class="grid grid-cols-3 md:grid-cols-1 gap-2 shrink-0 text-[11px] bg-[#060911] border border-white/10 rounded p-2.5 min-w-[200px]"
          >
            <div class="flex items-center justify-between gap-2">
              <span class="text-slate-400 font-medium">USD/IDR</span>
              <span class="font-mono tabular-nums text-white font-bold">
                {fxv.usd_idr_display}
              </span>
            </div>
            <div class="flex items-center justify-between gap-2">
              <span class="text-slate-400 font-medium">DXY</span>
              <span class="font-mono tabular-nums text-slate-200 font-semibold">
                {fxv.dxy_display}
              </span>
            </div>
            <div class="flex items-center justify-between gap-2">
              <span class="text-slate-400 font-medium">Spread</span>
              <span class="font-mono tabular-nums text-amber-300 font-semibold">
                {fxv.rate_spread_display}
              </span>
            </div>
          </div>
        </div>
      </section>
    {/if}

    {#if advisorData.current_vs_forecast?.length > 0}
      <section
        aria-label={$language === "en"
          ? "Key Macro Indicators"
          : "Indikator Makro Utama"}
        class="space-y-3"
      >
        <h2 class="section-title-dashboard flex items-center gap-2">
          <ChartBar size={20} weight="bold" class="text-amber-400 shrink-0" />
          <span>
            {$language === "en"
              ? "Key Macro Indicators"
              : "Indikator Makro Utama"}
          </span>
        </h2>

        <div class="grid grid-cols-2 lg:grid-cols-5 gap-3">
          {#each advisorData.current_vs_forecast as item}
            {@const bearish = isMetricBearish(item.direction)}
            <div
              class={`bg-[#0A0E17] border border-white/10 rounded ${$layoutPrefs.compact ? "p-3" : "p-3.5"}`}
            >
              <div class="flex items-center justify-between gap-2 mb-1">
                <div class="text-[11px] font-semibold text-slate-300 truncate">
                  {$language === "en" ? item.label_en : item.label_id}
                </div>
                {#if bearish}
                  <span
                    aria-label="Bearish"
                    title="Bearish"
                    class="w-5 h-5 rounded bg-rose-500/15 border border-rose-500/35 text-rose-400 flex items-center justify-center shrink-0"
                  >
                    <TrendDown size={12} weight="bold" />
                  </span>
                {:else}
                  <span
                    aria-label="Bullish"
                    title="Bullish"
                    class="w-5 h-5 rounded bg-emerald-500/15 border border-emerald-500/35 text-emerald-400 flex items-center justify-center shrink-0"
                  >
                    <TrendUp size={12} weight="bold" />
                  </span>
                {/if}
              </div>
              <div
                class="text-xs sm:text-sm font-mono font-bold text-white tabular-nums truncate"
              >
                {item.current_display}
              </div>
              <div
                class="text-[10px] font-mono text-amber-300 tabular-nums truncate mt-0.5"
              >
                {item.forecast_display}
              </div>
            </div>
          {/each}
        </div>
      </section>
    {/if}

    <section
      aria-label={$language === "en" ? "Cross-Market AI Workspace" : "Ruang Analisis AI Lintas Pasar"}
      class="space-y-3"
    >
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h2 class="section-title-dashboard flex items-center gap-2">
          <Sparkle size={20} weight="fill" class="text-[#E1242E] shrink-0" />
          <span>{$language === "en" ? "Cross-Market AI Analysis Workspace" : "Ruang Analisis AI Lintas Pasar"}</span>
        </h2>
        <span class="text-xs font-mono text-slate-400">IHSG · S&amp;P 500 · BTC · FX · XAU</span>
      </div>

      <div class="bg-[#0A0E17] rounded-xl p-4 sm:p-5 space-y-4">
        <div class="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
          <div class="space-y-1">
            <h3 class="text-base font-semibold text-white">
              {$language === "en"
                ? "Analyze All Asset Classes in One Prompt"
                : "Analisa Semua Pasar dalam Satu Ruang AI"}
            </h3>
            <p class="text-sm text-slate-300 leading-relaxed">
              {$language === "en"
                ? "Compare IDX equities, Wall Street, Bitcoin, Macro FX, and Gold simultaneously with direct streaming in Floating AI."
                : "Bandingkan saham BEI, Wall Street, Bitcoin, Makro Kurs, dan Emas sekaligus dengan jawaban langsung di Tanya Market AI."}
            </p>
          </div>
          <button
            type="button"
            on:click={() => triggerFloatingMarketAnalysis(
              $language === "en"
                ? "Analyze and compare all markets right now: IHSG, US S&P 500, Crypto BTC, Macro USD/IDR, and Spot Gold XAU. Highlight the strongest risk-reward asset class and what to watch next."
                : "Analisa dan bandingkan semua market saat ini: IHSG, US S&P 500, Crypto BTC, Makro USD/IDR, dan Emas XAU. Jelaskan kelas aset terkuat dan apa yang perlu dipantau berikutnya.",
              null,
              "all"
            )}
            class="terminal-lamp-border inline-flex rounded-lg cursor-pointer shrink-0 group"
          >
            <span class="terminal-lamp-inner inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-[6.5px] bg-[#09090B] group-hover:bg-[#141418] text-white text-sm font-semibold transition-colors min-h-[40px]">
              <Sparkle size={16} weight="fill" class="text-[#E1242E] shrink-0" />
              <span>{$language === "en" ? "Analyze All Markets" : "Analisa Semua Market"}</span>
            </span>
          </button>
        </div>

        <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2.5 pt-2 border-t border-white/5">
          <button
            type="button"
            on:click={() => triggerFloatingMarketAnalysis(
              $language === "en"
                ? "Analyze IHSG today, foreign flow, and top Indonesian equity sectors."
                : "Analisa kondisi IHSG hari ini, arus dana asing, dan sektor saham BEI yang menarik.",
              null,
              "idx"
            )}
            class="flex items-center justify-between gap-2 px-3 py-2.5 rounded-lg bg-[#060911] hover:bg-slate-900 text-left text-xs font-semibold text-slate-200 hover:text-white transition-colors cursor-pointer min-h-[40px]"
          >
            <span>IHSG · BEI</span>
            <ArrowUpRight size={14} class="text-red-400 shrink-0" />
          </button>
          <button
            type="button"
            on:click={() => triggerFloatingMarketAnalysis(
              $language === "en"
                ? "Analyze Wall Street S&P 500, NASDAQ rotation, and Fed policy impact."
                : "Analisa rotasi pasar AS S&P 500, NASDAQ, dan dampak kebijakan The Fed.",
              null,
              "us"
            )}
            class="flex items-center justify-between gap-2 px-3 py-2.5 rounded-lg bg-[#060911] hover:bg-slate-900 text-left text-xs font-semibold text-slate-200 hover:text-white transition-colors cursor-pointer min-h-[40px]"
          >
            <span>S&amp;P 500 · US</span>
            <ArrowUpRight size={14} class="text-sky-400 shrink-0" />
          </button>
          <button
            type="button"
            on:click={() => triggerFloatingMarketAnalysis(
              $language === "en"
                ? "Analyze Bitcoin BTC trend, global liquidity, and crypto risk sentiment."
                : "Analisa tren Bitcoin BTC, likuiditas global, dan sentimen risiko kripto.",
              "BTC",
              "btc"
            )}
            class="flex items-center justify-between gap-2 px-3 py-2.5 rounded-lg bg-[#060911] hover:bg-slate-900 text-left text-xs font-semibold text-slate-200 hover:text-white transition-colors cursor-pointer min-h-[40px]"
          >
            <span>Crypto · BTC</span>
            <ArrowUpRight size={14} class="text-amber-400 shrink-0" />
          </button>
          <button
            type="button"
            on:click={() => triggerFloatingMarketAnalysis(
              $language === "en"
                ? "Analyze US 10Y Treasury, DXY, BI Rate, and USD/IDR exchange rate outlook."
                : "Analisa US 10Y Treasury, DXY, BI Rate, dan prospek kurs USD/IDR.",
              null,
              "macro"
            )}
            class="flex items-center justify-between gap-2 px-3 py-2.5 rounded-lg bg-[#060911] hover:bg-slate-900 text-left text-xs font-semibold text-slate-200 hover:text-white transition-colors cursor-pointer min-h-[40px]"
          >
            <span>{$language === "en" ? "Macro · FX" : "Makro · Kurs"}</span>
            <ArrowUpRight size={14} class="text-emerald-400 shrink-0" />
          </button>
          <button
            type="button"
            on:click={() => triggerFloatingMarketAnalysis(
              $language === "en"
                ? "Analyze Spot Gold XAU/USD, real yields, and commodities momentum."
                : "Analisa Emas Spot XAU/USD, imbal hasil riil, dan momentum komoditas.",
              "XAU",
              "xau"
            )}
            class="col-span-2 sm:col-span-1 flex items-center justify-between gap-2 px-3 py-2.5 rounded-lg bg-[#060911] hover:bg-slate-900 text-left text-xs font-semibold text-slate-200 hover:text-white transition-colors cursor-pointer min-h-[40px]"
          >
            <span>Gold · XAU</span>
            <ArrowUpRight size={14} class="text-amber-300 shrink-0" />
          </button>
        </div>
      </div>
    </section>

    <section
      aria-label="AI Trader Expert Feature"
      class="space-y-3"
    >
      <h2 class="section-title-dashboard flex items-center gap-2">
        <Crown size={20} weight="fill" class="text-amber-400 shrink-0" />
        <span>AI Trader Expert Feature</span>
      </h2>
      <GoldAnalysisCtaCard />
    </section>

    <CategorizedNewsSummarySection
      digests={advisorData.categorized_news_digests || []}
      {isLoading}
      gridColumns={$layoutPrefs.newsColumns}
      compact={$layoutPrefs.compact}
      embeddedMode={true}
    />
  {/if}
</div>

{#if selectedDetailReport}
  {@const rep = selectedDetailReport}
  {@const winHorizon = getWinningHorizon(rep)}
  {@const winDecision = getWinningDecision(rep)}
  {@const winScore = getWinningScore(rep)}
  {@const logoSrc = ASSET_LOGOS[rep.asset_class]}
  {@const repName =
    $language === "en" ? rep.display_name_en : rep.display_name_id}
  {@const cardRoute =
    rep.target_route ||
    ASSET_ROUTES[rep.asset_class] ||
    "/markets/macro"}

  <div
    class="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-black/85 font-inter"
    on:click={closeDetailModal}
    role="presentation"
  >
    <div
      class="bg-[#060911] border border-white/15 rounded w-full max-w-2xl max-h-[88vh] overflow-y-auto p-4 sm:p-5 space-y-3 shadow-2xl"
      role="dialog"
      aria-modal="true"
      aria-label={repName}
      tabindex="-1"
      on:click|stopPropagation
      on:keydown|stopPropagation
    >
      <div class="flex items-start justify-between gap-3">
        <div class="flex items-center gap-2.5 min-w-0">
          <a
            href={cardRoute}
            aria-label={$language === "en"
              ? `Open ${repName} page`
              : `Buka halaman ${repName}`}
            title={$language === "en"
              ? `Open ${repName} page`
              : `Buka halaman ${repName}`}
            class="shrink-0 hover:opacity-85 transition-opacity cursor-pointer"
          >
            {#if logoSrc}
              <img
                src={logoSrc}
                alt={rep.benchmark_ticker}
                class="w-9 h-9 rounded bg-[#0A0E17] border border-white/10 p-0.5 object-contain"
              />
            {:else if rep.asset_class === "CASH_USD"}
              <div
                class="w-9 h-9 rounded bg-[#0A0E17] border border-emerald-500/30 flex items-center justify-center text-emerald-300"
              >
                <CurrencyDollar size={18} weight="bold" />
              </div>
            {:else if rep.asset_class === "CASH_IDR"}
              <div
                class="w-9 h-9 rounded bg-[#0A0E17] border border-rose-500/30 flex items-center justify-center text-xs font-mono font-bold text-rose-300"
              >
                Rp
              </div>
            {:else}
              <div
                class="w-9 h-9 rounded bg-[#0A0E17] border border-white/10 flex items-center justify-center text-sky-400"
              >
                <Bank size={18} weight="bold" />
              </div>
            {/if}
          </a>

          <div class="min-w-0">
            <div class="flex items-center gap-1.5">
              <h3
                class="text-base sm:text-lg font-outfit font-bold text-white truncate"
              >
                {repName}
              </h3>
              <a
                href={cardRoute}
                aria-label={$language === "en"
                  ? `Open ${repName} page`
                  : `Buka halaman ${repName}`}
                title={$language === "en"
                  ? `Open ${repName} page`
                  : `Buka halaman ${repName}`}
                class="p-0.5 rounded bg-[#0A0E17] hover:bg-slate-800 border border-white/10 text-slate-400 hover:text-white transition-colors cursor-pointer shrink-0"
              >
                <ArrowUpRight size={13} />
              </a>
            </div>
            <div class="text-xs font-mono text-slate-400 truncate">
              {rep.benchmark_ticker}
            </div>
          </div>
        </div>

        <div class="flex items-start gap-2 shrink-0">
          <div class="flex flex-col items-end gap-1">
            <div class="flex items-center gap-1">
              <span
                class="px-1.5 py-0.5 rounded text-[10px] font-semibold bg-sky-500/15 text-sky-300 border border-sky-500/35"
              >
                {horizonLabel(winHorizon)}
              </span>
              <span
                class={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[10px] font-bold tracking-wide border ${actionBadgeClass(winDecision)}`}
              >
                <span
                  class={`w-1.5 h-1.5 rounded-full ${actionDotClass(winDecision)}`}
                ></span>
                {actionBadgeLabel(winDecision, $language)}
              </span>
            </div>
            <span
              class={`px-1.5 py-0.5 rounded text-[10px] font-semibold border ${healthBadgeClass(winScore)}`}
            >
              <span class="font-mono tabular-nums">
                {winScore != null ? `${winScore}/100` : "-"}
              </span>
              · {formatHealthLabel(rep.health_label, $language)}
            </span>
          </div>

          <button
            type="button"
            on:click={closeDetailModal}
            aria-label={$language === "en" ? "Close" : "Tutup"}
            class="w-7 h-7 rounded flex items-center justify-center bg-[#0A0E17] hover:bg-slate-800 border border-white/10 text-slate-400 hover:text-white transition-colors cursor-pointer"
          >
            <X size={14} />
          </button>
        </div>
      </div>

      <div class="bg-[#0A0E17] border border-white/10 rounded p-3 space-y-2.5">
        <p
          class="text-xs sm:text-[13px] text-slate-100 leading-relaxed font-medium"
        >
          {formatCleanLabel(
            $language === "en"
              ? rep.newbie_action_en || rep.reasoning_en
              : rep.newbie_action_id || rep.reasoning_id,
          )}
        </p>

        {#if rep.current_signal_id || rep.current_signal_en || rep.forecast_outlook_id || rep.forecast_outlook_en}
          <div
            class="space-y-1.5 pt-1.5 border-t border-white/5 text-xs leading-relaxed text-slate-300"
          >
            {#if $language === "en" ? rep.current_signal_en : rep.current_signal_id}
              <p>
                <strong class="text-white">
                  {$language === "en" ? "Signal:" : "Sinyal:"}
                </strong>
                {formatCleanLabel(
                  $language === "en"
                    ? rep.current_signal_en
                    : rep.current_signal_id,
                )}
              </p>
            {/if}
            {#if $language === "en" ? rep.forecast_outlook_en : rep.forecast_outlook_id}
              <p class="text-slate-200">
                <strong class="text-emerald-300">
                  {$language === "en"
                    ? "Advisor Outlook:"
                    : "Pandangan Penasihat:"}
                </strong>
                {formatCleanLabel(
                  $language === "en"
                    ? rep.forecast_outlook_en
                    : rep.forecast_outlook_id,
                )}
              </p>
            {/if}
          </div>
        {/if}

        <div
          class="space-y-2 pt-2 border-t border-white/5 text-xs leading-relaxed"
        >
          <div>
            <span class="font-semibold text-slate-200">
              1. {$language === "en" ? "Macro" : "Makro"}:
            </span>
            <span class="text-slate-300">
              {formatCleanLabel(
                $language === "en" ? rep.tier_1_macro_en : rep.tier_1_macro_id,
              )}
            </span>
          </div>
          <div>
            <span class="font-semibold text-slate-200">
              2. {$language === "en" ? "Sector" : "Sektor"}:
            </span>
            <span class="text-slate-300">
              {formatCleanLabel(
                $language === "en"
                  ? rep.tier_2_sector_en
                  : rep.tier_2_sector_id,
              )}
            </span>
          </div>
          <div>
            <span class="font-semibold text-slate-200">
              3. {$language === "en" ? "Tech" : "Teknikal"}:
            </span>
            <span class="text-slate-300">
              {formatCleanLabel(
                $language === "en"
                  ? rep.tier_3_instrument_en
                  : rep.tier_3_instrument_id,
              )}
            </span>
          </div>
        </div>

        <div
          class="pt-2 border-t border-white/5 text-xs flex flex-wrap items-center justify-between gap-2 text-slate-300"
        >
          <span>
            RSI: <strong class="font-mono tabular-nums text-white">
              {rep.technical_summary
                ? rep.technical_summary.rsi_14.toFixed(1)
                : "-"}
            </strong>
          </span>
          <span>
            EMA21:
            <strong
              class={`font-mono tabular-nums ${rep.technical_summary && rep.technical_summary.ma_distance_pct >= 0 ? "text-amber-300" : "text-emerald-300"}`}
            >
              {rep.technical_summary
                ? `${rep.technical_summary.ma_distance_pct >= 0 ? "+" : ""}${rep.technical_summary.ma_distance_pct.toFixed(2)}%`
                : "-"}
            </strong>
          </span>
          <span>
            SMC: <strong class="text-sky-300 font-semibold">
              {formatCleanLabel(rep.technical_summary?.smc_bias)}
            </strong>
          </span>
        </div>

        {#if rep.leading_drivers?.length > 0 || rep.risk_factors?.length > 0}
          <div
            class="pt-2 border-t border-white/5 text-xs text-slate-300 space-y-1"
          >
            {#if rep.leading_drivers?.length > 0}
              <div>
                <span class="text-emerald-400 font-bold">+</span>
                {(rep.leading_drivers || [])
                  .map((x: string) => formatCleanLabel(x))
                  .join(" · ")}
              </div>
            {/if}
            {#if rep.risk_factors?.length > 0}
              <div>
                <span class="text-rose-400 font-bold">-</span>
                {(rep.risk_factors || [])
                  .map((x: string) => formatCleanLabel(x))
                  .join(" · ")}
              </div>
            {/if}
          </div>
        {/if}
      </div>

      <div
        class="flex items-center justify-between gap-2 pt-2 border-t border-white/10"
      >
        <div class="flex flex-wrap gap-1.5">
          {#each rep.example_instruments || [] as inst}
            <button
              type="button"
              on:click={() => {
                closeDetailModal();
                onSelectInstrument(inst);
              }}
              class="px-2 py-0.5 rounded bg-[#0A0E17] hover:bg-slate-800 border border-white/10 text-[11px] font-mono text-slate-300 hover:text-white cursor-pointer"
            >
              {inst}
            </button>
          {/each}
        </div>
        <button
          type="button"
          on:click={closeDetailModal}
          class="px-3 py-1 rounded bg-[#0A0E17] hover:bg-slate-800 border border-white/10 text-xs font-medium text-slate-300 hover:text-white cursor-pointer"
        >
          {$language === "en" ? "Close" : "Tutup"}
        </button>
      </div>
    </div>
  </div>
{/if}
