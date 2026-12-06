<script lang="ts">
  import { onMount } from "svelte";
  import { t, language } from "../../lib/i18n";
  import { advisorRefreshTick } from "../../lib/stores/layoutPreferences";
  import { formatCleanLabel, formatHealthLabel } from "../../lib/utils/format";
  import { apiFetchSWR, getSyncCache, setSyncCache } from "../../services/apiClient";
  import CyberneticConvictionGauge from "../common/CyberneticConvictionGauge.svelte";
  import { Gauge, Info, Coins } from "phosphor-svelte";

  export let market: string = "idx";
  export let externalMacroData: any = null;
  export let accentColor: "emerald" | "blue" | "amber" = "emerald";
  export let standalone: boolean = false;

  let advisorData: any = null;
  let extraAssetData: any = null;
  let isSubLoading = false;

  const MARKET_TO_SUBAGENT: Record<string, string> = {
    idx: "IDX_EQUITIES",
    us: "US_EQUITIES",
    congress: "US_EQUITIES",
    xau: "GOLD_SILVER",
    btc: "BTC_CRYPTO",
    all: "GOLD_SILVER",
    macro: "CASH_USD",
  };

  async function syncSubAgentData(force = false) {
    if (!force) {
      const cachedAdv = getSyncCache<any>("/api/v1/macro/advisor", 24 * 60 * 60 * 1000);
      if (cachedAdv?.sub_agent_reports) advisorData = cachedAdv;
    }

    const extraEndpoint =
      market === "btc" ? "/api/v1/btc" : market === "xau" || market === "all" ? "/api/v1/xau" : null;
    if (!force && extraEndpoint) {
      const cachedExtra = getSyncCache<any>(extraEndpoint);
      if (cachedExtra) extraAssetData = cachedExtra;
    }

    isSubLoading = !advisorData && (!extraEndpoint || !extraAssetData);
    try {
      const advisorUrl = force ? "/api/v1/macro/advisor?force_refresh=true" : "/api/v1/macro/advisor";
      const reqs: Promise<any>[] = [
        apiFetchSWR<any>(advisorUrl, force ? { forceRefresh: true } : undefined),
      ];
      if (extraEndpoint) {
        reqs.push(apiFetchSWR<any>(extraEndpoint, force ? { forceRefresh: true } : undefined));
      }
      const results = await Promise.allSettled(reqs);
      if (results[0]?.status === "fulfilled" && results[0].value?.sub_agent_reports) {
        advisorData = results[0].value;
        if (force) setSyncCache("/api/v1/macro/advisor", results[0].value);
      }
      if (extraEndpoint && results[1]?.status === "fulfilled" && results[1].value) {
        extraAssetData = results[1].value;
      }
    } finally {
      isSubLoading = false;
    }
  }

  let lastSyncedMarket = "";
  let lastRefreshTick = 0;

  onMount(() => {
    lastSyncedMarket = market;
    lastRefreshTick = $advisorRefreshTick;
    syncSubAgentData();
  });

  $: if (typeof window !== "undefined" && market && market !== lastSyncedMarket) {
    lastSyncedMarket = market;
    extraAssetData = null;
    syncSubAgentData();
  }

  $: if (typeof window !== "undefined" && $advisorRefreshTick > lastRefreshTick) {
    lastRefreshTick = $advisorRefreshTick;
    syncSubAgentData(true);
  }

  $: subAgentClass = MARKET_TO_SUBAGENT[market] || "";
  $: subAgentReport =
    Array.isArray(advisorData?.sub_agent_reports) && subAgentClass
      ? advisorData.sub_agent_reports.find((r: any) => r.asset_class === subAgentClass) || null
      : null;

  $: activeSubReport =
    subAgentReport || (market === "btc" && extraAssetData?.sub_agent_summary ? extraAssetData.sub_agent_summary : null);

  $: primaryFocus = advisorData?.primary_focus_decision || null;
  $: p1 = primaryFocus?.priority_1_group_decision || null;

  $: resolvedScore = (() => {
    if (typeof activeSubReport?.best_horizon_score === "number") {
      return Math.round(activeSubReport.best_horizon_score);
    }
    if (typeof externalMacroData?.composite_macro_score === "number") {
      return Math.round(externalMacroData.composite_macro_score);
    }
    return null;
  })();

  $: isFiatMacro = market === "macro";

  $: subAgentAction = (() => {
    if (typeof resolvedScore === "number") {
      if (isFiatMacro) return resolvedScore >= 52 ? "HOLD" : "INVEST";
      if (resolvedScore >= 62) return "BUY";
      if (resolvedScore > 50) return "ACCUMULATION";
      return "HOLD";
    }
    if (activeSubReport?.best_horizon_decision) return String(activeSubReport.best_horizon_decision);
    if (extraAssetData?.recommendation) return String(extraAssetData.recommendation);
    return "";
  })();

  $: isInvestVerdict = typeof resolvedScore === "number"
    ? (isFiatMacro ? resolvedScore >= 52 : resolvedScore >= 62)
    : false;

  $: gaugeScore = resolvedScore;

  $: shortScore = typeof activeSubReport?.short_term_score === "number"
    ? Math.round(activeSubReport.short_term_score)
    : (typeof p1?.assets_upside_opportunity_score === "number" ? Math.round(p1.assets_upside_opportunity_score) : 0);

  $: longScore = typeof activeSubReport?.long_term_score === "number"
    ? Math.round(activeSubReport.long_term_score)
    : (typeof p1?.fiat_safety_carry_score === "number" ? Math.round(p1.fiat_safety_carry_score) : 0);

  $: metricPairLabels = activeSubReport
    ? (["Short-Term", "Long-Term"] as [string, string])
    : ($language === "en" ? (["Assets", "Fiat"] as [string, string]) : (["Aset", "Fiat"] as [string, string]));

  $: healthLabel = (() => {
    if (externalMacroData) {
      return $language === "en"
        ? externalMacroData.macro_health_label_en || externalMacroData.macro_health_label
        : externalMacroData.macro_health_label;
    }
    if (activeSubReport?.health_label) return formatHealthLabel(activeSubReport.health_label, $language);
    if (extraAssetData?.safe_haven_regime) return formatCleanLabel(extraAssetData.safe_haven_regime);
    if (extraAssetData?.halving_phase_label) return extraAssetData.halving_phase_label;
    return "";
  })();

  $: directionLabel = (() => {
    if (externalMacroData) {
      return $language === "en"
        ? externalMacroData.wall_street_direction_en ||
            externalMacroData.wall_street_direction ||
            externalMacroData.sp500_direction ||
            externalMacroData.ihsg_direction_en ||
            externalMacroData.ihsg_direction
        : externalMacroData.wall_street_direction ||
            externalMacroData.sp500_direction ||
            externalMacroData.ihsg_direction;
    }
    if (activeSubReport?.best_horizon) {
      const h = activeSubReport.best_horizon === "SHORT_TERM" ? "Short-Term" : "Long-Term";
      if (isFiatMacro && typeof resolvedScore === "number") {
        const fiatAction = resolvedScore >= 52
          ? ($language === "en" ? "Hold Cash" : "Tahan Kas")
          : ($language === "en" ? "Spend / Invest" : "Alihkan ke Aset");
        return `${h} · ${fiatAction}`;
      }
      return `${h} · ${subAgentAction === "BUY" ? "Buy / Invest" : subAgentAction === "ACCUMULATION" ? "Accumulate" : "Hold Cash / Sell"}`;
    }
    if (extraAssetData?.recommendation) return formatCleanLabel(extraAssetData.recommendation);
    return "";
  })();

  $: aiExplanation = (() => {
    const primaryText = externalMacroData
      ? ($language === "en"
          ? externalMacroData.summary_conclusion_en || externalMacroData.summary_conclusion
          : externalMacroData.summary_conclusion) || ""
      : "";
    const subText = subAgentReport
      ? formatCleanLabel(
          $language === "en"
            ? subAgentReport.forecast_outlook_en || subAgentReport.newbie_action_en || subAgentReport.reasoning_en
            : subAgentReport.forecast_outlook_id || subAgentReport.newbie_action_id || subAgentReport.reasoning_id
        )
      : "";
    const assetThesis = !externalMacroData && extraAssetData?.thesis ? String(extraAssetData.thesis) : "";
    const groupRationale = !externalMacroData && !activeSubReport && p1
      ? formatCleanLabel($language === "en" ? p1.group_rationale_en : p1.group_rationale_id)
      : "";

    const primary = primaryText || assetThesis || subText || groupRationale;
    const secondary = primary && subText && subText !== primary && !primary.includes(subText) ? subText : "";
    return { primary, secondary };
  })();

  $: leadingSectors = externalMacroData
    ? ($language === "en" && externalMacroData.leading_sectors_en ? externalMacroData.leading_sectors_en : externalMacroData.leading_sectors) || []
    : (subAgentReport?.leading_drivers || []);

  $: riskFactors = externalMacroData
    ? ($language === "en" && externalMacroData.risk_factors_en ? externalMacroData.risk_factors_en : externalMacroData.risk_factors) || []
    : (subAgentReport?.risk_factors || []);

  $: agentTitle = (() => {
    if (activeSubReport) {
      return $language === "en" ? activeSubReport.display_name_en : activeSubReport.display_name_id;
    }
    if (market === "btc") return "Bitcoin (BTC)";
    if (market === "xau" || market === "all") return $language === "en" ? "Commodities & Gold" : "Komoditas & Emas";
    if (market === "macro") return $language === "en" ? "USD/IDR & Macro" : "USD/IDR & Makro";
    return "Sub AI Agent";
  })();

  type StatusTone = "green" | "yellow" | "red";

  const STATUS_STYLE_MAP: Record<
    StatusTone,
    { scoreText: string; barFill: string; badge: string; icon: string }
  > = {
    green: {
      scoreText: "text-emerald-400 drop-shadow-[0_0_16px_rgba(16,185,129,0.4)]",
      barFill: "bg-emerald-500 shadow-[0_0_12px_rgba(16,185,129,0.45)]",
      badge: "text-emerald-300 bg-emerald-500/15 border-emerald-500/30 shadow-[0_0_12px_rgba(16,185,129,0.2)]",
      icon: "text-emerald-400",
    },
    yellow: {
      scoreText: "text-amber-400 drop-shadow-[0_0_16px_rgba(245,158,11,0.4)]",
      barFill: "bg-amber-400 shadow-[0_0_12px_rgba(245,158,11,0.45)]",
      badge: "text-amber-300 bg-amber-500/15 border-amber-500/30 shadow-[0_0_12px_rgba(245,158,11,0.2)]",
      icon: "text-amber-400",
    },
    red: {
      scoreText: "text-rose-400 drop-shadow-[0_0_16px_rgba(244,63,94,0.45)]",
      barFill: "bg-rose-500 shadow-[0_0_12px_rgba(244,63,94,0.45)]",
      badge: "text-rose-300 bg-rose-500/15 border-rose-500/30 shadow-[0_0_12px_rgba(244,63,94,0.22)]",
      icon: "text-rose-400",
    },
  };

  $: statusTone = ((): StatusTone => {
    if (typeof resolvedScore === "number") {
      if (isFiatMacro) return resolvedScore >= 52 ? "green" : "yellow";
      if (resolvedScore >= 62) return "green";
      if (resolvedScore > 50) return "yellow";
      return "red";
    }
    const stanceNorm = String(externalMacroData?.stance_badge || subAgentAction || "").toUpperCase();
    if (stanceNorm === "BULLISH") return "green";
    if (stanceNorm === "BEARISH") return "red";
    return "yellow";
  })();

  $: statusStyle = STATUS_STYLE_MAP[statusTone];

  $: liveBreakdown = (() => {
    const isEn = $language === "en";
    if (activeSubReport) {
      return [
        { label: isEn ? "Macro" : "Makro", value: activeSubReport.tier_1_score },
        { label: market === "btc" ? (isEn ? "Cycle" : "Siklus") : (isEn ? "Sector" : "Sektor"), value: activeSubReport.tier_2_score },
        { label: isEn ? "Tech" : "Teknikal", value: activeSubReport.tier_3_score },
        { label: "Upside", value: activeSubReport.upside_opportunity_score },
      ].filter((item) => typeof item.value === "number");
    }
    return [];
  })();

  function scoreValueToneClass(v: number): string {
    if (v >= 62) return "text-emerald-400";
    if (v > 50) return "text-amber-400";
    return "text-rose-400";
  }

  // Keep prop accepted for caller compatibility.
  $: void accentColor;
</script>

{#if resolvedScore !== null || aiExplanation.primary}
  <div class={standalone ? "min-w-0 overflow-hidden bg-[#0A0E17] border border-white/5 rounded p-4 sm:p-6 shadow-xl mb-8 font-inter" : "min-w-0"}>
    {#if standalone && (market === "all" || market === "xau" || market === "macro")}
      <div class="relative z-10 flex items-center justify-between gap-3 flex-wrap border-b border-white/5 pb-4 mb-4">
        <h2 class="section-title-dashboard flex items-center gap-2 min-w-0">
          <Coins size={20} class={market === "macro" ? "text-emerald-400 shrink-0" : "text-amber-400 shrink-0"} />
          <span class="truncate">
            {market === "macro"
              ? ($language === "en" ? "USD/IDR & Macro AI Analysis" : "Analisis AI USD/IDR & Makro")
              : ($language === 'en' ? "Gold (XAU) AI Analysis" : "Analisis AI Emas (XAU)")}
          </span>
        </h2>
        {#if resolvedScore !== null}
          <span class={`inline-flex items-center whitespace-nowrap max-w-full px-3 py-1 rounded text-xs font-mono font-bold tracking-wider border ${statusStyle.badge}`}>
            {#if isFiatMacro}
              {resolvedScore >= 52
                ? ($language === "en" ? "HOLD CASH" : "TAHAN KAS")
                : ($language === "en" ? "SPEND / INVEST" : "ALIHKAN KE ASET")}
            {:else}
              {resolvedScore >= 62 ? "BUY / INVEST" : resolvedScore > 50 ? "ACCUMULATE" : "HOLD CASH / SELL"}
            {/if}
          </span>
        {/if}
      </div>
    {/if}

    <!-- Row 1: 2-Grid (Left = Skor Komposit AI · Evaluasi Komposit AI, Right = Hold/Invest Gauge) -->
    <div class="relative z-10 grid grid-cols-1 lg:grid-cols-2 gap-5 items-stretch mb-5">
      <div class="bg-[#060911]/80 border border-white/5 rounded p-4 sm:p-5 flex flex-col justify-between gap-4">
        <div>
          <div class="flex items-center justify-between text-xs text-slate-400 mb-3">
            <span class="font-semibold uppercase tracking-wider text-[11px] flex items-center gap-1.5">
              <Gauge size={14} class={statusStyle.icon} />
              {$t("stocks.macro_composite_score")}
            </span>
            <span class="font-mono text-slate-300 font-semibold text-[11px]">
              {$t("stocks.composite_eval")}
            </span>
          </div>

          <div class="flex items-baseline gap-2 mb-3">
            <span class={`text-4xl sm:text-5xl font-extrabold font-outfit tracking-tight tabular-nums ${statusStyle.scoreText}`}>
              {resolvedScore ?? "-"}
            </span>
            <span class="text-slate-400 font-mono text-sm">/ 100</span>
          </div>

          <div class="w-full h-2 rounded-full bg-white/5 overflow-hidden">
            <div
              class={`h-full rounded-full transition-all duration-500 ${statusStyle.barFill}`}
              style={`width: ${Math.max(0, Math.min(100, resolvedScore ?? 0))}%`}
            ></div>
          </div>
        </div>

        {#if liveBreakdown.length > 0}
          <div class={`grid gap-2 ${liveBreakdown.length >= 4 ? "grid-cols-2 sm:grid-cols-4" : "grid-cols-2"}`}>
            {#each liveBreakdown as item}
              <div class="rounded bg-white/[0.03] border border-white/5 px-3 py-2 flex items-center justify-between sm:flex-col sm:items-start gap-0.5">
                <span class="text-[11px] text-slate-400 font-medium">{item.label}</span>
                <span class={`text-sm font-bold font-mono tabular-nums ${scoreValueToneClass(Math.round(item.value))}`}>
                  {Math.round(item.value)}
                </span>
              </div>
            {/each}
          </div>
        {/if}

        <div class="space-y-2 pt-3 border-t border-white/5">
          {#if healthLabel}
            <div class="flex flex-wrap items-center justify-between gap-2 min-w-0">
              <span class="text-xs text-slate-400">{$t("stocks.macro_health_title")}</span>
              <span class={`inline-flex items-center whitespace-nowrap max-w-full truncate text-xs font-bold font-mono px-2.5 py-0.5 rounded border ${statusStyle.badge}`}>
                {healthLabel}
              </span>
            </div>
          {/if}
          {#if directionLabel}
            <div class="flex items-center justify-between gap-2">
              <span class="text-xs text-slate-400">
                {market === "us" || market === "congress"
                  ? $t("stocks.sp500_direction_title")
                  : $t("stocks.index_direction_title")}
              </span>
              <span class="text-xs font-semibold text-slate-200 text-right">{directionLabel}</span>
            </div>
          {/if}
        </div>
      </div>

      {#if gaugeScore !== null}
        <CyberneticConvictionGauge
          gaugeMode={isFiatMacro ? "fiat" : "hold_invest"}
          convictionScore={gaugeScore}
          actionOverride={isFiatMacro ? (isInvestVerdict ? "HOLD" : "INVEST") : (isInvestVerdict ? "INVEST" : "HOLD")}
          verdictLabel={subAgentAction}
          bias={isInvestVerdict ? "BUY" : "NEUTRAL"}
          sellCount={shortScore}
          buyCount={longScore}
          metricLabels={metricPairLabels}
          activeDesks={isFiatMacro ? 1 : (isInvestVerdict ? 1 : 0)}
          totalDesks={1}
          unitLabel="Sub AI"
          catalystName={agentTitle}
          targetPips={isFiatMacro
            ? (gaugeScore >= 52
                ? ($language === "en" ? "Hold Cash" : "Tahan Kas")
                : ($language === "en" ? "Spend / Invest" : "Alihkan ke Aset"))
            : (subAgentAction ? formatCleanLabel(subAgentAction) : "-")}
          maxWidthClass="max-w-none"
          cardClass="bg-[#060911]/80 border border-white/5 rounded p-4 h-full justify-between"
        />
      {:else}
        <div class="bg-[#060911]/80 border border-white/5 rounded p-4 sm:p-5 flex items-center justify-center text-xs font-mono text-slate-400">
          {$language === "en" ? "Syncing Sub AI Agent verdict..." : "Menyinkronkan sinyal Sub AI Agent..."}
        </div>
      {/if}
    </div>

    <!-- Row 2: 1-Grid Wide AI Autonomous Conclusion (Zero Static Data) -->
    {#if aiExplanation.primary}
      <div class="relative z-10 w-full bg-[#060911]/80 border border-white/5 rounded p-4 sm:p-5 mb-5 flex flex-col justify-between">
        <div>
          <div class="text-xs font-semibold text-slate-400 uppercase tracking-wider flex items-center justify-between gap-1.5 mb-2.5 flex-wrap">
            <span class="flex items-center gap-1.5">
              <Info size={14} class="text-blue-400" />
              {$t("stocks.ai_conclusion_title")}
            </span>
            {#if externalMacroData?.market_index_summary || externalMacroData?.market_index_summary_en}
              <span class="text-[11px] font-mono text-slate-400 normal-case">
                {$language === "en"
                  ? externalMacroData.market_index_summary_en || externalMacroData.market_index_summary
                  : externalMacroData.market_index_summary}
              </span>
            {/if}
          </div>
          <p class="text-sm md:text-[15px] text-slate-200 leading-relaxed font-normal">
            {aiExplanation.primary}
          </p>
          {#if aiExplanation.secondary}
            <p class="text-xs sm:text-sm text-slate-300 leading-relaxed mt-2">
              {aiExplanation.secondary}
            </p>
          {/if}
        </div>

        {#if leadingSectors.length > 0 || riskFactors.length > 0}
          <div class="mt-4 pt-3 border-t border-white/5 flex items-center justify-between flex-wrap gap-2 text-xs">
            {#if leadingSectors.length > 0}
              <div class="flex items-center gap-1.5 flex-wrap">
                <span class="text-slate-400 text-[11px] font-semibold">{$t("stocks.leading_sectors_title")}</span>
                {#each leadingSectors as sec}
                  <span class="px-2 py-0.5 rounded bg-slate-800/80 text-slate-300 border border-white/5 text-[11px] font-medium">
                    {sec}
                  </span>
                {/each}
              </div>
            {/if}
            {#if riskFactors.length > 0}
              <div class="flex items-center gap-1.5 flex-wrap">
                <span class="text-slate-400 text-[11px] font-semibold">{$t("stocks.risk_factors_title")}</span>
                {#each riskFactors as rf}
                  <span class="px-2 py-0.5 rounded bg-rose-500/10 text-rose-300 border border-rose-500/20 text-[11px]">
                    {rf}
                  </span>
                {/each}
              </div>
            {/if}
          </div>
        {/if}
      </div>
    {/if}
  </div>
{:else if standalone && isSubLoading}
  <div class="bg-[#0A0E17] border border-white/5 rounded p-5 sm:p-6 mb-8 grid grid-cols-1 lg:grid-cols-2 gap-5">
    <div class="h-44 rounded bg-[#060911] animate-pulse"></div>
    <div class="h-44 rounded bg-[#060911] animate-pulse"></div>
  </div>
{/if}
