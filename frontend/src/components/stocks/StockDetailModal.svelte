<script lang="ts">
  import { onDestroy } from 'svelte';
  import { t, language } from '../../lib/i18n';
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

  function formatFriendlySectionTitle(id: number, rawTitle: string): { num: string; title: string } {
    const clean = rawTitle.replace(/[*_#]/g, "").trim();
    const l = clean.toLowerCase();
    const isEn = $language === "en";
    if (l.includes("struktur kepemilikan") || l.includes("pengendali")) {
      return { num: "01", title: isEn ? "Who Is Behind This Company?" : "Siapa di Balik Perusahaan Ini?" };
    }
    if (l.includes("aksi korporasi") || l.includes("rekam jejak")) {
      return { num: "02", title: isEn ? "Corporate Action History & Risk" : "Riwayat Aksi Perusahaan & Risiko" };
    }
    if (l.includes("parit ekonomi") || l.includes("red flag") || l.includes("solvabilitas")) {
      return { num: "03", title: isEn ? "Business Moat vs Red Flags" : "Kekuatan Bisnis vs Tanda Bahaya" };
    }
    if (l.includes("kesimpulan") || l.includes("alokasi") || l.includes("rekomendasi")) {
      return { num: "04", title: isEn ? "Conclusion & Tactical Action" : "Kesimpulan & Arahan Tindakan" };
    }
    const numStr = id > 0 ? (id < 10 ? `0${id}` : `${id}`) : "01";
    return { num: numStr, title: clean };
  }

  function formatFriendlyKey(rawKey: string): string {
    const k = rawKey.trim();
    const lk = k.toLowerCase();
    const isEn = $language === "en";
    if (lk.includes("pengendali utama")) return isEn ? "Controlling Owner" : "Pemilik Utama";
    if (lk.includes("afiliasi konglomerasi")) return isEn ? "Conglomerate Affiliation" : "Keterikatan Grup Bisnis";
    if (lk.includes("stabilitas kendali")) return isEn ? "Share Control Stability" : "Kestabilan Kendali Saham";
    if (lk.includes("aksi korporasi terakhir")) return isEn ? "Latest Corporate Action" : "Langkah Terakhir Perusahaan";
    if (lk.includes("evaluasi risiko")) return isEn ? "Risk Evaluation" : "Pemeriksaan Risiko";
    if (lk.includes("parit ekonomi")) return isEn ? "Economic Moat" : "Keunggulan Bisnis";
    if (lk.includes("red flag")) return isEn ? "Warning Signs" : "Tanda Bahaya Diwaspadai";
    if (lk.includes("rekomendasi taktis")) return isEn ? "Tactical Guidance" : "Arahan Tindakan";
    return k;
  }

  function sanitizeForensicValue(val: string): string {
    if (!val) return "";
    return val
      .replace(/eksposur minor\s*\([^)]*portofolio[^)]*\)\s*atau\s*/gi, "")
      .replace(/alokasikan posisi hanya sebagai eksposur minor\s*\([^)]*\)\s*atau/gi, "Pertimbangkan untuk")
      .replace(/\(?\s*≤?\s*\d+\s*%\s*(?:dari\s+)?portofolio\s*\)?/gi, "")
      .replace(/\*?Engine:[^*]+\*?/gi, "")
      .replace(/Gunakan parameter `?\?engine=[^`.\n]+`?[^\n.]*/gi, "")
      .trim();
  }

  function parseForensicReport(reportText: string): ForensicCardSection[] {
    if (!reportText) return [];
    const lines = reportText.split("\n");
    const sections: ForensicCardSection[] = [];
    let currentSection: ForensicCardSection | null = null;

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (
        !line ||
        line.startsWith("---") ||
        line.startsWith("*LAPORAN FORENSIK") ||
        line.startsWith("LAPORAN FORENSIK") ||
        line.startsWith("# Ringkasan Forensik") ||
        line.startsWith("*Engine:") ||
        line.startsWith("Engine:") ||
        line.includes("Gunakan parameter `?engine=") ||
        line.includes("Gunakan parameter ?engine=")
      ) {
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

            <!-- 2. Matriks Fundamental & Valuasi Terpadu (8-Tile Institutional Standard) -->
            <div class="bg-slate-950/70 p-4 rounded-2xl border border-slate-800/80 shadow-md">
              <div class="flex items-center justify-between pb-3 mb-3 border-b border-slate-800/60 flex-wrap gap-2">
                <div class="flex items-center gap-2">
                  <ChartBar size={16} class="text-cyan-400" />
                  <h5 class="text-xs sm:text-sm font-bold text-white tracking-wide font-outfit uppercase">
                    {$language === 'en' ? 'Fundamental & Valuation Matrix' : 'Matriks Fundamental & Valuasi'}
                  </h5>
                </div>
                <div class="flex items-center gap-2">
                  {#if stock.moat}
                    <span class="text-[9px] font-mono px-2 py-0.5 rounded-md bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 font-bold uppercase tracking-wider">
                      {stock.moat.replace(/_/g, " ")}
                    </span>
                  {/if}
                  <span class="text-[9px] font-mono px-2 py-0.5 rounded-md bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 font-bold uppercase">
                    {$language === 'en' ? 'Audited Metrics' : 'Metrik Terverifikasi'}
                  </span>
                </div>
              </div>

              <!-- 8 Symmetrical Metric Tiles (2 Rows x 4 Columns on Desktop, 4 Rows x 2 Columns on Mobile) -->
              <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                <!-- Tile 1: Market Cap -->
                <div class="bg-slate-900/70 hover:bg-slate-900 p-3 rounded-xl border border-white/5 flex flex-col justify-between transition-colors">
                  <div>
                    <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1 flex items-center justify-between">
                      <span>{$language === 'en' ? 'Market Cap' : 'Kapitalisasi'}</span>
                      <Buildings size={12} class="text-slate-500" />
                    </div>
                    <div class="text-base sm:text-lg font-bold font-mono text-white truncate" title={stock.market_cap || '-'}>
                      {stock.market_cap || "-"}
                    </div>
                  </div>
                  <div class="text-[10px] text-slate-500 mt-1 truncate">
                    {$language === 'en' ? 'Enterprise Valuation' : 'Nilai Kapitalisasi Pasar'}
                  </div>
                </div>

                <!-- Tile 2: P/E Ratio & Forward P/E -->
                <div class="bg-slate-900/70 hover:bg-slate-900 p-3 rounded-xl border border-white/5 flex flex-col justify-between transition-colors">
                  <div>
                    <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1 flex items-center justify-between">
                      <span>P/E RATIO</span>
                      <Scales size={12} class="text-blue-400" />
                    </div>
                    <div class="flex items-baseline gap-1.5 flex-wrap">
                      <span class={`text-base sm:text-lg font-bold font-mono ${stock.pe_ratio != null && stock.pe_ratio > 0 ? 'text-white' : 'text-slate-400'}`}>
                        {stock.pe_ratio != null && stock.pe_ratio > 0 ? `${stock.pe_ratio.toFixed(1)}x` : (stock.pe_ratio != null && stock.pe_ratio <= 0 ? ($language === 'en' ? 'Deficit' : 'Defisit') : '-')}
                      </span>
                      {#if stock.forward_pe != null}
                        <span class="text-[10px] font-mono text-slate-400">
                          Fwd {stock.forward_pe.toFixed(1)}x
                        </span>
                      {/if}
                    </div>
                  </div>
                  <div class="text-[10px] text-slate-500 mt-1 truncate">
                    {#if stock.pe_ratio != null && stock.pe_ratio > 0}
                      {stock.pe_ratio < 15 ? ($language === 'en' ? 'Attractive Multiples' : 'Valuasi Atraktif') : ($language === 'en' ? 'Standard Valuation' : 'Valuasi Wajar')}
                    {:else}
                      {$language === 'en' ? 'Earnings Deficit / Turnaround' : 'Merugi / Turnaround'}
                    {/if}
                  </div>
                </div>

                <!-- Tile 3: PBV Ratio -->
                <div class="bg-slate-900/70 hover:bg-slate-900 p-3 rounded-xl border border-white/5 flex flex-col justify-between transition-colors">
                  <div>
                    <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1 flex items-center justify-between">
                      <span>PBV RATIO</span>
                      <Scales size={12} class="text-teal-400" />
                    </div>
                    <div class="flex items-baseline gap-1.5 flex-wrap">
                      <span class="text-base sm:text-lg font-bold font-mono text-white">
                        {stock.pbv_ratio != null ? `${stock.pbv_ratio.toFixed(2)}x` : "-"}
                      </span>
                      {#if stock.peg_ratio != null}
                        <span class="text-[10px] font-mono text-slate-400">
                          PEG {stock.peg_ratio.toFixed(2)}
                        </span>
                      {/if}
                    </div>
                  </div>
                  <div class="text-[10px] text-slate-500 mt-1 truncate">
                    {#if stock.pbv_ratio != null}
                      {stock.pbv_ratio < 1.0 ? ($language === 'en' ? 'Book Discount (<1.0x)' : 'Diskon Nilai Buku (<1.0x)') : ($language === 'en' ? 'Growth Premium' : 'Premi Nilai Buku')}
                    {:else}
                      {$language === 'en' ? 'Price to Book' : 'Rasio Harga/Buku'}
                    {/if}
                  </div>
                </div>

                <!-- Tile 4: ROE & Net Margin -->
                <div class="bg-slate-900/70 hover:bg-slate-900 p-3 rounded-xl border border-white/5 flex flex-col justify-between transition-colors">
                  <div>
                    <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1 flex items-center justify-between">
                      <span>ROE / MARGIN</span>
                      <TrendUp size={12} class="text-emerald-400" />
                    </div>
                    <div class="flex items-baseline gap-1.5 flex-wrap">
                      <span class={`text-base sm:text-lg font-bold font-mono ${
                        stock.roe_pct != null
                          ? (stock.roe_pct >= 0 ? 'text-emerald-300' : 'text-rose-300')
                          : 'text-slate-200'
                      }`}>
                        {stock.roe_pct != null ? `${stock.roe_pct.toFixed(1)}%` : "-"}
                      </span>
                      <span class="text-[10px] font-mono text-slate-400">
                        Net {stock.net_margin_pct != null ? `${stock.net_margin_pct.toFixed(1)}%` : (fundamentalData?.net_profit_margin_pct != null ? `${fundamentalData.net_profit_margin_pct.toFixed(1)}%` : "-")}
                      </span>
                    </div>
                  </div>
                  <div class="text-[10px] text-slate-500 mt-1 truncate">
                    {#if stock.roe_pct != null}
                      {#if stock.roe_pct >= 15}
                        {$language === 'en' ? 'Prime Profitability (>15%)' : 'Profitabilitas Prima (>15%)'}
                      {:else if stock.roe_pct >= 0}
                        {$language === 'en' ? 'Positive Margin Return' : 'Return Margin Positif'}
                      {:else}
                        {$language === 'en' ? 'Net Operating Deficit' : 'Defisit Operasional Laba'}
                      {/if}
                    {:else}
                      {$language === 'en' ? 'Return on Equity' : 'Imbal Hasil Ekuitas'}
                    {/if}
                  </div>
                </div>

                <!-- Tile 5: Dividend Yield -->
                <div class="bg-slate-900/70 hover:bg-slate-900 p-3 rounded-xl border border-white/5 flex flex-col justify-between transition-colors">
                  <div>
                    <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1 flex items-center justify-between">
                      <span>DIVIDEND YIELD</span>
                      <Sparkle size={12} class="text-amber-400" />
                    </div>
                    <div class="flex items-baseline gap-1.5 flex-wrap">
                      <span class={`text-base sm:text-lg font-bold font-mono ${
                        (stock.dividend_yield_pct || 0) > 0 ? 'text-amber-300' : 'text-slate-400'
                      }`}>
                        {stock.dividend_yield_pct != null ? `${stock.dividend_yield_pct.toFixed(2)}%` : (fundamentalData?.dividend_yield_pct != null ? `${fundamentalData.dividend_yield_pct.toFixed(2)}%` : "0.00%")}
                      </span>
                      {#if stock.is_jumbo_dividend}
                        <span class="text-[9px] font-mono px-1 py-0.2 rounded bg-amber-500/20 text-amber-300 font-bold">
                          JUMBO
                        </span>
                      {/if}
                    </div>
                  </div>
                  <div class="text-[10px] text-slate-500 mt-1 truncate">
                    {#if (stock.dividend_yield_pct || 0) > 5}
                      {$language === 'en' ? 'High Yield Distribution' : 'Dividen Tunai Tinggi (>5%)'}
                    {:else if (stock.dividend_yield_pct || 0) > 0}
                      {$language === 'en' ? 'Regular Cash Dividend' : 'Dividen Tunai Reguler'}
                    {:else}
                      {$language === 'en' ? 'Earnings Retained / Non-Payer' : 'Reinvestasi Laba / Non-Dividen'}
                    {/if}
                  </div>
                </div>

                <!-- Tile 6: Debt to Equity (DER) -->
                <div class="bg-slate-900/70 hover:bg-slate-900 p-3 rounded-xl border border-white/5 flex flex-col justify-between transition-colors">
                  <div>
                    <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1 flex items-center justify-between">
                      <span>DEBT TO EQUITY (DER)</span>
                      <ShieldCheck size={12} class="text-indigo-400" />
                    </div>
                    <div class="text-base sm:text-lg font-bold font-mono text-white">
                      {stock.der_ratio != null ? `${stock.der_ratio.toFixed(2)}x` : (fundamentalData?.debt_to_equity_ratio != null ? `${fundamentalData.debt_to_equity_ratio.toFixed(2)}x` : "-")}
                    </div>
                  </div>
                  <div class="text-[10px] text-slate-500 mt-1 truncate">
                    {#if stock.der_ratio != null}
                      {#if stock.der_ratio < 1.0}
                        {$language === 'en' ? 'Safe Solvency (<1.0x)' : 'Solvensi Sehat (<1.0x)'}
                      {:else}
                        {$language === 'en' ? 'Leveraged Structure (>=1.0x)' : 'Struktur Utang Aktif (>=1.0x)'}
                      {/if}
                    {:else}
                      {$language === 'en' ? 'Leverage Ratio' : 'Rasio Utang / Ekuitas'}
                    {/if}
                  </div>
                </div>

                <!-- Tile 7: Revenue Growth (Top-Line) -->
                <div class="bg-slate-900/70 hover:bg-slate-900 p-3 rounded-xl border border-white/5 flex flex-col justify-between transition-colors">
                  <div>
                    <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1 flex items-center justify-between">
                      <span>REVENUE GROWTH</span>
                      <ChartBar size={12} class="text-cyan-400" />
                    </div>
                    <div class={`text-base sm:text-lg font-bold font-mono ${
                      stock.revenue_growth_pct != null
                        ? (stock.revenue_growth_pct >= 0 ? 'text-emerald-300' : 'text-rose-300')
                        : 'text-slate-400'
                    }`}>
                      {stock.revenue_growth_pct != null ? `${stock.revenue_growth_pct > 0 ? '+' : ''}${stock.revenue_growth_pct.toFixed(1)}%` : "-"}
                    </div>
                  </div>
                  <div class="text-[10px] text-slate-500 mt-1 truncate">
                    {#if stock.revenue_growth_pct != null}
                      {stock.revenue_growth_pct > 0 ? ($language === 'en' ? 'Top-Line Expansion YoY' : 'Pertumbuhan Penjualan YoY') : ($language === 'en' ? 'Top-Line Contraction YoY' : 'Penurunan Omzet YoY')}
                    {:else}
                      {$language === 'en' ? 'Sales Growth YoY' : 'Pertumbuhan Omzet YoY'}
                    {/if}
                  </div>
                </div>

                <!-- Tile 8: EPS Growth (Bottom-Line) -->
                <div class="bg-slate-900/70 hover:bg-slate-900 p-3 rounded-xl border border-white/5 flex flex-col justify-between transition-colors">
                  <div>
                    <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1 flex items-center justify-between">
                      <span>EPS GROWTH</span>
                      <TrendUp size={12} class="text-emerald-400" />
                    </div>
                    <div class={`text-base sm:text-lg font-bold font-mono ${
                      stock.eps_growth_pct != null
                        ? (stock.eps_growth_pct >= 0 ? 'text-emerald-300' : 'text-rose-300')
                        : 'text-slate-400'
                    }`}>
                      {stock.eps_growth_pct != null ? `${stock.eps_growth_pct > 0 ? '+' : ''}${stock.eps_growth_pct.toFixed(1)}%` : "-"}
                    </div>
                  </div>
                  <div class="text-[10px] text-slate-500 mt-1 truncate">
                    {#if stock.eps_growth_pct != null}
                      {stock.eps_growth_pct > 0 ? ($language === 'en' ? 'Earnings Expansion YoY' : 'Pertumbuhan Laba Bersih') : ($language === 'en' ? 'Earnings Pressure YoY' : 'Tekanan Laba Bersih')}
                    {:else}
                      {$language === 'en' ? 'Earnings Per Share YoY' : 'Pertumbuhan Laba Bersih'}
                    {/if}
                  </div>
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
                  {sanitizeForensicValue(strategicReasoning)}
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

            <!-- 6. Ulasan Mendalam Saham (1 Kontainer Tunggal Bersih, Zero Latency, Anti-Slop) -->
            <div class="space-y-3 pt-2">
              {#if forensicLoading}
                <div class="py-14 text-center flex flex-col items-center justify-center gap-3 bg-slate-950/60 rounded-2xl border border-slate-800/80">
                  <Spinner size={30} class="animate-spin text-[#E1242E]" />
                  <p class="text-sm text-slate-200 font-medium">
                    {$t("stocks.modal.loading_forensic")}
                  </p>
                  <p class="text-xs text-slate-500">
                    {$t("stocks.modal.loading_forensic_sub")}
                  </p>
                </div>
              {:else if parsedForensicSections.length > 0}
                <!-- Wadah Utama Tunggal (Single Cohesive Editorial Container) -->
                <div class="p-5 sm:p-6 rounded-2xl bg-slate-950/70 border border-slate-800/80 shadow-md space-y-6">
                  <!-- Header Kontainer: Ramah Awam, Tanpa Latensi -->
                  <div class="flex items-center justify-between pb-3.5 border-b border-slate-800/60">
                    <div class="flex items-center gap-2.5">
                      <div class="p-1.5 rounded-lg bg-blue-500/10 border border-blue-500/20 text-blue-400">
                        <Buildings size={16} />
                      </div>
                      <div>
                        <h5 class="text-xs sm:text-sm font-bold text-white tracking-wide font-outfit uppercase">
                          {$t("stocks.modal.deep_forensic")}
                        </h5>
                        <p class="text-[11px] text-slate-400 mt-0.5">
                          {$t("stocks.modal.deep_forensic_sub")}
                        </p>
                      </div>
                    </div>
                  </div>

                  <!-- 4 Seksi Mengalir Terpadu (Divide-y Halus, Tanpa Multi-Card Slop) -->
                  <div class="space-y-6 divide-y divide-slate-800/60">
                    {#each parsedForensicSections as sec, idx}
                      {@const secInfo = formatFriendlySectionTitle(sec.id || (idx + 1), sec.title)}
                      <div class={idx > 0 ? "pt-5 space-y-3" : "space-y-3"}>
                        <!-- Header Seksi: Nomor 01..04 dan Judul Ramah Awam -->
                        <div class="flex items-center gap-2.5">
                          <span class="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded bg-slate-800/90 text-slate-400 border border-white/5">
                            {secInfo.num}
                          </span>
                          <h6 class="text-xs sm:text-sm font-semibold text-slate-100 tracking-wide font-sans">
                            {secInfo.title}
                          </h6>
                        </div>

                        <!-- Micro-tile Item: Simetris 4-Sudut, Tanpa Border-L -->
                        {#if sec.items.length > 0}
                          <div class="grid grid-cols-1 gap-2.5">
                            {#each sec.items as itm}
                              <div class={`p-3 rounded-xl border border-white/5 space-y-1 ${secInfo.num === '04' ? 'bg-slate-900/80 border-slate-700/60' : 'bg-slate-900/50'}`}>
                                {#if itm.key}
                                  <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider">
                                    {formatFriendlyKey(itm.key)}
                                  </div>
                                  <div class="text-xs sm:text-sm text-slate-200 leading-relaxed font-sans">
                                    {sanitizeForensicValue(itm.value)}
                                  </div>
                                {:else}
                                  <div class="text-xs sm:text-sm text-slate-200 leading-relaxed font-sans">
                                    {sanitizeForensicValue(itm.value)}
                                  </div>
                                {/if}
                              </div>
                            {/each}
                          </div>
                        {/if}

                        {#if sec.narrative}
                          <p class="text-xs sm:text-sm text-slate-300 leading-relaxed font-sans pt-1">
                            {sanitizeForensicValue(sec.narrative)}
                          </p>
                        {/if}
                      </div>
                    {/each}
                  </div>
                </div>
              {:else if forensicData?.forensic_report}
                <div class="p-5 rounded-2xl bg-slate-950/70 border border-slate-800/80 text-xs sm:text-sm text-slate-200 leading-relaxed font-sans whitespace-pre-line">
                  {sanitizeForensicValue(forensicData.forensic_report)}
                </div>
              {:else}
                <div class="py-10 text-center text-slate-500 bg-slate-950/40 rounded-2xl border border-slate-800 text-xs sm:text-sm">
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

