<script lang="ts">
  import { onDestroy } from 'svelte';
  import { t } from '../../lib/i18n';
  import type { StockCardItem, CongressTrade, StockQuoteProfileResponse } from '../../models/stockGrid.types';
  import { stockGridService } from '../../services/stockGridService';
  import {
    X,
    Sparkle,
    Scales,
    ChartBar,
    Cpu,
    ArrowSquareOut,
    Spinner,
    TrendUp,
    TrendDown,
    ShieldCheck,
    Buildings,
  } from 'phosphor-svelte';

  export let stock: StockCardItem | null = null;
  export let onClose: () => void = () => {};

  let activeTab: "forensic" | "congress" | "financials" = "forensic";
  const engine = "hermes";

  let forensicData: any = null;
  let forensicLoading = false;

  let congressTrades: CongressTrade[] = [];
  let congressLoading = false;

  let finnhubData: StockQuoteProfileResponse | null = null;
  let finnhubLoading = false;

  let fundamentalData: any = null;
  let fundamentalLoading = false;

  let lastStockKey = "";
  let forensicAbort: AbortController | null = null;
  let forensicReqId = 0;
  let congressReqId = 0;
  let financialReqId = 0;

  onDestroy(() => {
    if (forensicAbort) forensicAbort.abort();
  });

  // Reset modal state cleanly when user opens a different stock card
  $: {
    const nextKey = stock ? `${stock.market}:${stock.ticker}` : "";
    if (nextKey !== lastStockKey) {
      lastStockKey = nextKey;
      activeTab = "forensic";
      forensicData = null;
      congressTrades = [];
      finnhubData = null;
      fundamentalData = null;
      if (forensicAbort) {
        forensicAbort.abort();
        forensicAbort = null;
      }
    }
  }

  // Load Forensics (kunci pemanggilan di balik layar secara eksklusif ke Hermes Engine)
  $: if (stock) {
    const reqId = ++forensicReqId;
    if (forensicAbort) forensicAbort.abort();
    const controller = new AbortController();
    forensicAbort = controller;

    forensicLoading = true;
    forensicData = null;
    const marketParam = stock.market === "IDX" ? "idx" : "us";
    stockGridService
      .getForensicDossier(stock.ticker, marketParam, "hermes", controller.signal)
      .then((res) => {
        if (reqId !== forensicReqId) return;
        forensicData = res;
        forensicLoading = false;
      })
      .catch(() => {
        if (reqId !== forensicReqId) return;
        forensicLoading = false;
      });
  }

  // Derived properties for Tab 1: Analisis AI
  $: cleanRecommendation = stock?.recommendation
    ? stock.recommendation.replace(/^🎯\s*Rekomendasi\s*:\s*/i, "").replace(/_/g, " ").trim()
    : (forensicData?.recommendation
      ? forensicData.recommendation.replace(/^🎯\s*Rekomendasi\s*:\s*/i, "").replace(/_/g, " ").trim()
      : "HOLD WATCH");

  $: primaryCatalyst = stock?.primary_catalyst ||
    (stock?.market === "IDX"
      ? "Didorong oleh momentum akumulasi institusional dan katalis pemulihan ekonomi domestik."
      : "Katalis fundamental didukung ekspansi pasar global dan tren rotasi likuiditas institusional.");

  $: strategicReasoning = stock?.hermes_reasoning ||
    forensicData?.thesis ||
    fundamentalData?.ai_thesis ||
    "Emiten ini memiliki stabilitas operasional teruji dengan struktur modal yang solid dan daya tahan parit ekonomi (economic moat) jangka menengah-panjang.";

  $: isIdxStock = stock?.market === "IDX";
  $: currPrefix = stock?.currency === "MYR" ? "MYR " : (isIdxStock ? "Rp " : "$ ");

  $: supportLevel = stock
    ? (isIdxStock
        ? (stock.low_52w ? Math.round(stock.low_52w).toLocaleString("id-ID") : Math.round(stock.price * 0.95).toLocaleString("id-ID"))
        : (stock.low_52w ? stock.low_52w.toFixed(2) : (stock.price * 0.95).toFixed(2)))
    : "-";

  $: stopLossLevel = stock
    ? (isIdxStock
        ? Math.round(stock.price * 0.93).toLocaleString("id-ID")
        : (stock.price * 0.93).toFixed(2))
    : "-";

  $: resistanceLevel = stock
    ? (isIdxStock
        ? (stock.high_52w ? Math.round(stock.high_52w).toLocaleString("id-ID") : Math.round(stock.price * 1.08).toLocaleString("id-ID"))
        : (stock.high_52w ? stock.high_52w.toFixed(2) : (stock.price * 1.08).toFixed(2)))
    : "-";

  interface ForensicSectionItem {
    key?: string;
    value: string;
  }

  interface ForensicCardSection {
    id: number;
    title: string;
    items: ForensicSectionItem[];
    narrative?: string;
  }

  function parseForensicReport(reportText: string): ForensicCardSection[] {
    if (!reportText) return [];
    const lines = reportText.split("\n");
    const sections: ForensicCardSection[] = [];
    let currentSection: ForensicCardSection | null = null;

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line || line.startsWith("---") || line.startsWith("*LAPORAN FORENSIK") || line.startsWith("LAPORAN FORENSIK")) {
        continue;
      }

      // Match numbered section: "1. Struktur Kepemilikan...", "### 1. ...", "*1. ...*"
      const numMatch = line.match(/^(?:###\s*)?(?:[*_]{1,2})?(\d+)\.\s+([^*_#]+)(?:[*_]{1,2})?/);
      if (numMatch) {
        if (currentSection) {
          sections.push(currentSection);
        }
        currentSection = {
          id: parseInt(numMatch[1], 10),
          title: numMatch[2].trim(),
          items: [],
        };
        continue;
      }

      // Bullet item: "- Key: Value" or "* Key: Value" or "- Value"
      if (line.startsWith("- ") || line.startsWith("* ") || line.startsWith("• ")) {
        const content = line.replace(/^[-*•]\s+/, "").trim();
        const colonIdx = content.indexOf(":");
        if (colonIdx > 0 && colonIdx < 45) {
          const k = content.substring(0, colonIdx).replace(/[*_]/g, "").trim();
          const v = content.substring(colonIdx + 1).replace(/[*_]/g, "").trim();
          if (currentSection) {
            currentSection.items.push({ key: k, value: v });
          } else {
            currentSection = { id: 0, title: "Ringkasan Eksekutif", items: [{ key: k, value: v }] };
          }
        } else {
          const cleanVal = content.replace(/[*_]/g, "").trim();
          if (currentSection) {
            currentSection.items.push({ value: cleanVal });
          } else {
            currentSection = { id: 0, title: "Ringkasan Eksekutif", items: [{ value: cleanVal }] };
          }
        }
      } else {
        // Narrative sentence
        const cleanSentence = line.replace(/[*_]/g, "").trim();
        if (cleanSentence) {
          if (currentSection) {
            if (currentSection.narrative) {
              currentSection.narrative += " " + cleanSentence;
            } else {
              currentSection.narrative = cleanSentence;
            }
          } else {
            currentSection = {
              id: 0,
              title: "Ringkasan Eksekutif",
              items: [],
              narrative: cleanSentence,
            };
          }
        }
      }
    }

    if (currentSection) {
      sections.push(currentSection);
    }
    return sections;
  }

  $: parsedForensicSections = forensicData?.forensic_report
    ? parseForensicReport(forensicData.forensic_report)
    : [];

  // Load Congress Trades
  $: if (stock && activeTab === "congress") {
    const reqId = ++congressReqId;
    congressLoading = true;
    stockGridService
      .getCongressTrades(stock.ticker)
      .then((res) => {
        if (reqId !== congressReqId) return;
        congressTrades = res.trades || [];
        congressLoading = false;
      })
      .catch(() => {
        if (reqId !== congressReqId) return;
        congressLoading = false;
      });
  }

  // Load Live Fundamental Data from Yahoo Finance & TradingView (US supplementary quote only for US)
  $: if (stock && activeTab === "financials") {
    const reqId = ++financialReqId;
    fundamentalLoading = true;
    fundamentalData = null;
    stockGridService
      .getStockFundamental(stock.ticker, stock.market)
      .then((res) => {
        if (reqId !== financialReqId) return;
        fundamentalData = res;
        fundamentalLoading = false;
      })
      .catch(() => {
        if (reqId !== financialReqId) return;
        fundamentalLoading = false;
      });

    if (stock.market === "US") {
      finnhubLoading = true;
      stockGridService
        .getQuoteAndMetrics(stock.ticker)
        .then((res) => {
          if (reqId !== financialReqId) return;
          finnhubData = res;
          finnhubLoading = false;
        })
        .catch(() => {
          if (reqId !== financialReqId) return;
          finnhubLoading = false;
        });
    } else {
      finnhubData = null;
      finnhubLoading = false;
    }
  }
</script>

<svelte:window on:keydown={(e) => e.key === 'Escape' && onClose()} />

{#if stock}
  <div
    class="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-black/85 animate-in fade-in duration-150"
    on:click={onClose}
    role="presentation"
  >
    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <div
      class="bg-slate-900 border border-slate-700/80 rounded-2xl w-full max-w-4xl max-h-[90vh] flex flex-col shadow-2xl overflow-hidden relative"
      role="dialog"
      aria-modal="true"
      tabindex="-1"
      on:click|stopPropagation
    >
      <!-- Modal Header -->
      <div class="p-4 sm:p-6 border-b border-slate-800 flex items-center justify-between bg-slate-950/60">
        <div class="flex items-center gap-3">
          <div>
            <div class="flex items-center gap-2">
              <h3 class="text-xl sm:text-2xl font-extrabold font-outfit text-white tracking-tight">
                {stock.ticker}
              </h3>
              <span class="text-xs px-2 py-0.5 rounded font-bold uppercase bg-slate-800 text-slate-300 border border-slate-700">
                {stock.market}
              </span>
              <span
                class={`text-xs font-semibold px-2 py-0.5 rounded flex items-center gap-1 ${
                  stock.change_24h_pct >= 0
                    ? "text-emerald-400 bg-emerald-500/10"
                    : "text-rose-400 bg-rose-500/10"
                }`}
              >
                {stock.change_24h_pct >= 0 ? "+" : ""}
                {stock.change_24h_pct.toFixed(2)}%
              </span>
            </div>
            <p class="text-xs text-slate-400 mt-0.5">
              {stock.company_name} &bull; {stock.sector}
            </p>
          </div>
        </div>

        <button
          type="button"
          on:click={onClose}
          class="p-2 text-slate-400 hover:text-white hover:bg-slate-800 rounded-xl transition-all"
          aria-label="Close modal"
        >
          <X size={20} />
        </button>
      </div>

      <!-- Modal Navigation Tabs -->
      <div class="px-4 sm:px-6 pt-3 border-b border-slate-800 bg-slate-950/40 flex items-center gap-4 overflow-x-auto scrollbar-none">
        <div
          class="pb-3 text-xs sm:text-sm font-semibold flex items-center gap-2 border-b-2 border-[#E1242E] text-white whitespace-nowrap"
        >
          <Sparkle size={16} class="text-[#E1242E]" />
          <span>{$t("stocks.modal.ai_analysis")}</span>
        </div>
      </div>

      <!-- Modal Body Content -->
      <div class="p-4 sm:p-6 overflow-y-auto flex-1 font-inter text-slate-300 text-sm">
        <!-- TAB 1: ANALISIS AI (HERMES COGNITIVE FORENSICS) -->
        {#if activeTab === "forensic"}
          <div class="space-y-4">
            <!-- 1. Header Tunggal: Analisis AI + Sparkle + Badge Rekomendasi Emiten (🎯 Rekomendasi : ...) -->
            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-800/80">
              <div class="flex items-center gap-2.5">
                <div class="p-2 rounded-xl bg-[#E1242E]/10 border border-[#E1242E]/25 text-[#E1242E]">
                  <Sparkle size={18} />
                </div>
                <div>
                  <h4 class="text-base font-bold text-white flex items-center gap-2 font-outfit">
                    <span>{$t("stocks.modal.ai_analysis")}</span>
                    <span class="text-[10px] font-mono px-2 py-0.5 rounded-full bg-slate-800 text-slate-300 border border-slate-700 font-normal">
                      {$t("stocks.modal.hermes_engine")}
                    </span>
                  </h4>
                  <p class="text-xs text-slate-400">
                    {$t("stocks.modal.audit_desc")}
                  </p>
                </div>
              </div>

              <!-- Recommendation Badge: 🎯 Rekomendasi : <NAMA_KELAS_BERSIH> -->
              <div class="flex items-center gap-2 self-start sm:self-auto">
                <span
                  class={`text-xs font-bold px-3 py-1.5 rounded-xl border flex items-center gap-1.5 shadow-sm ${
                    cleanRecommendation.includes("STRONG BUY")
                      ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40"
                      : cleanRecommendation.includes("BUY")
                      ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30"
                      : cleanRecommendation.includes("AVOID")
                      ? "bg-rose-500/15 text-rose-400 border-rose-500/30"
                      : "bg-amber-500/15 text-amber-300 border-amber-500/30"
                  }`}
                >
                  <Sparkle size={13} />
                  <span>{$t("stocks.modal.recommendation_prefix")} {cleanRecommendation}</span>
                </span>
              </div>
            </div>

            <!-- 2. Susunan 4 Kartu Metrik Utama Terstruktur -->
            <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <!-- Kartu 1: Valuasi (PER / PBV) -->
              <div class="bg-slate-950/70 p-3.5 rounded-xl border border-slate-800 flex flex-col justify-between">
                <div>
                  <div class="flex items-center justify-between mb-1.5">
                    <span class="text-[10px] font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1">
                      <Scales size={12} class="text-blue-400" />
                      {$t("stocks.modal.market_valuation")}
                    </span>
                    <span class="text-[9px] font-mono px-1.5 py-0.2 rounded bg-blue-500/10 text-blue-300 border border-blue-500/20">
                      PER / PBV
                    </span>
                  </div>
                  <div class="flex items-baseline gap-2">
                    <span class="text-lg sm:text-xl font-bold font-mono text-white">
                      {stock.pe_ratio != null ? `${stock.pe_ratio.toFixed(1)}x` : "-"}
                    </span>
                    <span class="text-xs font-mono text-slate-400">
                      PBV {stock.pbv_ratio != null ? `${stock.pbv_ratio.toFixed(2)}x` : "-"}
                    </span>
                  </div>
                </div>
                <div class="text-[10px] text-slate-500 mt-1 truncate">
                  {stock.pe_ratio && stock.pe_ratio < 15 ? $t("stocks.modal.valuation_attractive") : $t("stocks.modal.valuation_normal")}
                </div>
              </div>

              <!-- Kartu 2: Profitabilitas (ROE / Margin) -->
              <div class="bg-slate-950/70 p-3.5 rounded-xl border border-slate-800 flex flex-col justify-between">
                <div>
                  <div class="flex items-center justify-between mb-1.5">
                    <span class="text-[10px] font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1">
                      <TrendUp size={12} class="text-emerald-400" />
                      {$t("stocks.modal.profitability")}
                    </span>
                    <span class="text-[9px] font-mono px-1.5 py-0.2 rounded bg-emerald-500/10 text-emerald-300 border border-emerald-500/20">
                      ROE / Margin
                    </span>
                  </div>
                  <div class="flex items-baseline gap-2">
                    <span class="text-lg sm:text-xl font-bold font-mono text-emerald-300">
                      {stock.roe_pct != null ? `${stock.roe_pct.toFixed(1)}%` : "-"}
                    </span>
                    <span class="text-xs font-mono text-slate-400">
                      Net {stock.net_margin_pct != null ? `${stock.net_margin_pct.toFixed(1)}%` : (fundamentalData?.net_profit_margin_pct != null ? `${fundamentalData.net_profit_margin_pct.toFixed(1)}%` : "-")}
                    </span>
                  </div>
                </div>
                <div class="text-[10px] text-slate-500 mt-1 truncate">
                  {stock.roe_pct && stock.roe_pct > 15 ? $t("stocks.modal.profitability_prime") : $t("stocks.modal.profitability_proven")}
                </div>
              </div>

              <!-- Kartu 3: Dividen Yield -->
              <div class="bg-slate-950/70 p-3.5 rounded-xl border border-slate-800 flex flex-col justify-between">
                <div>
                  <div class="flex items-center justify-between mb-1.5">
                    <span class="text-[10px] font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1">
                      <Sparkle size={12} class="text-amber-400" />
                      {$t("stocks.modal.dividend_yield")}
                    </span>
                    {#if stock.is_jumbo_dividend}
                      <span class="text-[9px] font-mono px-1.5 py-0.2 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30">
                        {$t("stocks.modal.jumbo")}
                      </span>
                    {/if}
                  </div>
                  <div class="flex items-baseline gap-2">
                    <span class="text-lg sm:text-xl font-bold font-mono text-amber-300">
                      {stock.dividend_yield_pct != null ? `${stock.dividend_yield_pct.toFixed(2)}%` : (fundamentalData?.dividend_yield_pct != null ? `${fundamentalData.dividend_yield_pct.toFixed(2)}%` : "0.00%")}
                    </span>
                  </div>
                </div>
                <div class="text-[10px] text-slate-500 mt-1 truncate">
                  {stock.dividend_yield_pct && stock.dividend_yield_pct > 5 ? $t("stocks.modal.high_yield") : $t("stocks.modal.cash_yield")}
                </div>
              </div>

              <!-- Kartu 4: Ketahanan Moat & Solvensi (Moat / DER) -->
              <div class="bg-slate-950/70 p-3.5 rounded-xl border border-slate-800 flex flex-col justify-between">
                <div>
                  <div class="flex items-center justify-between mb-1.5">
                    <span class="text-[10px] font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1">
                      <ShieldCheck size={12} class="text-indigo-400" />
                      {$t("stocks.modal.moat_resilience")}
                    </span>
                    <span class="text-[9px] font-mono px-1.5 py-0.2 rounded bg-indigo-500/10 text-indigo-300 border border-indigo-500/20">
                      DER
                    </span>
                  </div>
                  <div class="flex items-baseline gap-2">
                    <span class="text-sm sm:text-base font-bold font-mono text-indigo-200 truncate">
                      {stock.moat ? stock.moat.replace(/_/g, " ") : (fundamentalData?.warren_buffett_analysis?.moat_rating?.replace(/_/g, " ") || "WIDE MOAT")}
                    </span>
                    <span class="text-xs font-mono text-slate-400">
                      DER {stock.der_ratio != null ? `${stock.der_ratio.toFixed(2)}x` : (fundamentalData?.debt_to_equity_ratio != null ? `${fundamentalData.debt_to_equity_ratio.toFixed(2)}x` : "-")}
                    </span>
                  </div>
                </div>
                <div class="text-[10px] text-slate-500 mt-1 truncate">
                  {stock.der_ratio && stock.der_ratio < 1 ? $t("stocks.modal.solvency_safe") : $t("stocks.modal.solvency_fair")}
                </div>
              </div>
            </div>

            <!-- 3. Katalis Utama dalam Highlight Card Lembut -->
            {#if primaryCatalyst}
              <div class="p-4 rounded-xl bg-gradient-to-r from-amber-500/10 via-amber-500/5 to-slate-950/60 border border-amber-500/25">
                <div class="flex items-center justify-between mb-1.5">
                  <div class="flex items-center gap-2 text-xs font-bold text-amber-300 uppercase tracking-wider">
                    <Sparkle size={14} class="text-amber-400" />
                    <span>{$t("stocks.modal.primary_catalyst")}</span>
                  </div>
                  {#if stock.trading_style}
                    <span class="text-[10px] font-mono px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 border border-amber-500/30">
                      {stock.trading_style.replace(/_/g, " ")}
                    </span>
                  {/if}
                </div>
                <p class="text-xs sm:text-sm text-amber-100/90 leading-relaxed font-sans">
                  {primaryCatalyst}
                </p>
              </div>
            {/if}

            <!-- 4. Penalaran Strategis & Tesis dalam teks proporsional yang nyaman dibaca -->
            {#if strategicReasoning}
              <div class="p-4 rounded-xl bg-slate-950/70 border border-slate-800 space-y-2">
                <div class="flex items-center gap-2 text-xs font-bold text-slate-200 uppercase tracking-wider">
                  <Cpu size={14} class="text-indigo-400" />
                  <span>{$t("stocks.modal.strategic_thesis")}</span>
                </div>
                <p class="text-xs sm:text-sm text-slate-200 leading-relaxed font-sans whitespace-pre-line">
                  {strategicReasoning}
                </p>
              </div>
            {/if}

            <!-- 5. Batas Risiko dan Level Support Teknikal Evaluasi -->
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <!-- Batas Risiko Card -->
              <div class="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800 space-y-1.5">
                <div class="flex items-center justify-between">
                  <span class="text-xs font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
                    <ShieldCheck size={14} class="text-rose-400" />
                    <span>{$t("stocks.modal.risk_limit")}</span>
                  </span>
                  <span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-rose-500/15 text-rose-300 border border-rose-500/30">
                    {$t("stocks.modal.capital_protection")}
                  </span>
                </div>
                <div class="flex items-baseline gap-2 font-mono">
                  <span class="text-lg font-bold text-rose-300">
                    {currPrefix}{stopLossLevel}
                  </span>
                  <span class="text-xs text-slate-500">{$t("stocks.modal.downside_tolerance")}</span>
                </div>
                <p class="text-[11px] text-slate-400 leading-relaxed font-sans">
                  {$t("stocks.modal.risk_advice")}
                </p>
              </div>

              <!-- Level Support & Resistance Card -->
              <div class="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800 space-y-1.5">
                <div class="flex items-center justify-between">
                  <span class="text-xs font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
                    <ChartBar size={14} class="text-emerald-400" />
                    <span>{$t("stocks.modal.support_level")}</span>
                  </span>
                  <span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                    {$t("stocks.modal.accumulation_eval")}
                  </span>
                </div>
                <div class="flex items-baseline gap-2 font-mono">
                  <span class="text-lg font-bold text-emerald-300">
                    {currPrefix}{supportLevel}
                  </span>
                  <span class="text-xs text-slate-500">{$t("stocks.modal.nearest_support")}</span>
                </div>
                <p class="text-[11px] text-slate-400 leading-relaxed font-sans">
                  {$t("stocks.modal.consolidation_area")} {currPrefix}{resistanceLevel}.
                </p>
              </div>
            </div>

            <!-- 6. Laporan Forensik Lengkap (Rendered in Structured Cards Without Raw <pre>) -->
            <div class="space-y-3 pt-2">
              <div class="flex items-center justify-between">
                <h5 class="text-xs font-bold text-slate-300 uppercase tracking-wider flex items-center gap-1.5">
                  <Buildings size={14} class="text-blue-400" />
                  <span>{$t("stocks.modal.deep_forensic")}</span>
                </h5>
                {#if forensicData?.latency_seconds}
                  <span class="text-[10px] font-mono text-slate-500">
                    {$t("stocks.modal.latency")} {forensicData.latency_seconds.toFixed(2)}s
                  </span>
                {/if}
              </div>

              {#if forensicLoading}
                <div class="py-14 text-center flex flex-col items-center justify-center gap-3 bg-slate-950/40 rounded-xl border border-slate-800">
                  <Spinner size={30} class="animate-spin text-[#E1242E]" />
                  <p class="text-sm text-slate-300 font-medium">
                    {$t("stocks.modal.loading_forensic")}
                  </p>
                  <p class="text-xs text-slate-500 font-mono">
                    {$t("stocks.modal.loading_forensic_sub")}
                  </p>
                </div>
              {:else if parsedForensicSections.length > 0}
                <div class="space-y-3">
                  {#each parsedForensicSections as sec}
                    <div class="p-4 rounded-xl border border-slate-800/80 bg-slate-950/60 space-y-2.5 transition-colors hover:border-slate-700/80">
                      <!-- Header Pilar: Minimalis, Bersih, Bergaya Riset Ekuitas Institusional -->
                      <div class="flex items-center justify-between pb-1.5 border-b border-slate-800/50">
                        <div class="flex items-center gap-2">
                          <span class={`w-2 h-2 rounded-full shrink-0 ${
                            sec.id === 1 ? 'bg-blue-400' :
                            sec.id === 2 ? 'bg-amber-400' :
                            sec.id === 3 ? 'bg-emerald-400' :
                            sec.id === 4 ? 'bg-purple-400' : 'bg-slate-400'
                          }`}></span>
                          <h5 class="text-xs sm:text-sm font-semibold text-slate-100 tracking-wide font-sans">
                            {sec.title}
                          </h5>
                        </div>
                      </div>

                      {#if sec.narrative}
                        <p class="text-xs text-slate-300 leading-relaxed font-sans pl-3.5">
                          {sec.narrative}
                        </p>
                      {/if}

                      <!-- Item Metrik: Format Daftar Terstruktur Mengalir (Non-Grid, Anti-AI Slop) -->
                      {#if sec.items.length > 0}
                        <div class="space-y-1.5 pt-0.5 pl-3.5 border-l border-slate-800/80 ml-1">
                          {#each sec.items as itm}
                            <div class="text-xs leading-relaxed py-0.5 flex items-start gap-1.5">
                              {#if itm.key}
                                <span class="text-slate-400 font-medium shrink-0">{itm.key}:</span>
                                <span class="text-slate-200 font-sans">{itm.value}</span>
                              {:else}
                                <span class="text-slate-200 font-sans">{itm.value}</span>
                              {/if}
                            </div>
                          {/each}
                        </div>
                      {/if}
                    </div>
                  {/each}
                </div>
              {:else if forensicData?.forensic_report}
                <div class="p-4 rounded-xl bg-slate-950/70 border border-slate-800 text-xs sm:text-sm text-slate-200 leading-relaxed font-sans whitespace-pre-line">
                  {forensicData.forensic_report}
                </div>
              {:else}
                <div class="py-10 text-center text-slate-500 bg-slate-950/40 rounded-xl border border-slate-800 text-xs sm:text-sm">
                  {$t("stocks.modal.empty_forensic")}
                </div>
              {/if}
            </div>
          </div>
        {/if}

      </div>

      <!-- Modal Footer -->
      <div class="p-4 border-t border-slate-800 bg-slate-950/80 flex items-center justify-end">
        <button
          type="button"
          on:click={onClose}
          class="px-5 py-2 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-white transition-all border border-slate-700"
        >
          {$t("stocks.modal.close")}
        </button>
      </div>
    </div>
  </div>
{/if}

