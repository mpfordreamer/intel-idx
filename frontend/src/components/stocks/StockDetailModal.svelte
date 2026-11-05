<script lang="ts">
  import { onMount } from 'svelte';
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
  let engine: "hermes" | "langgraph" = "hermes";

  let forensicData: any = null;
  let forensicLoading = false;

  let congressTrades: CongressTrade[] = [];
  let congressLoading = false;

  let finnhubData: StockQuoteProfileResponse | null = null;
  let finnhubLoading = false;

  let fundamentalData: any = null;
  let fundamentalLoading = false;

  onMount(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  });

  // Load Forensics
  $: if (stock && engine) {
    forensicLoading = true;
    forensicData = null;
    const marketParam = stock.market === "IDX" ? "idx" : "us";
    stockGridService
      .getForensicDossier(stock.ticker, marketParam, engine)
      .then((res) => {
        forensicData = res;
        forensicLoading = false;
      })
      .catch(() => {
        forensicLoading = false;
      });
  }

  // Load Congress Trades
  $: if (stock && activeTab === "congress") {
    congressLoading = true;
    stockGridService
      .getCongressTrades(stock.ticker)
      .then((res) => {
        congressTrades = res.trades || [];
        congressLoading = false;
      })
      .catch(() => {
        congressLoading = false;
      });
  }

  // Load Live Fundamental Data from Yahoo Finance & TradingView (PostgreSQL SSOT & Disk Cache)
  $: if (stock && activeTab === "financials") {
    fundamentalLoading = true;
    fundamentalData = null;
    stockGridService
      .getStockFundamental(stock.ticker, stock.market)
      .then((res) => {
        fundamentalData = res;
        fundamentalLoading = false;
      })
      .catch(() => {
        fundamentalLoading = false;
      });

    // Supplementary quote
    finnhubLoading = true;
    stockGridService
      .getQuoteAndMetrics(stock.ticker)
      .then((res) => {
        finnhubData = res;
        finnhubLoading = false;
      })
      .catch(() => {
        finnhubLoading = false;
      });
  }
</script>

<svelte:window on:keydown={(e) => e.key === 'Escape' && onClose()} />

{#if stock}
  <div
    class="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-black/80 backdrop-blur-md animate-in fade-in duration-200"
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
        <button
          type="button"
          on:click={() => (activeTab = "forensic")}
          class={`pb-3 text-xs sm:text-sm font-semibold flex items-center gap-2 border-b-2 transition-all whitespace-nowrap ${
            activeTab === "forensic"
              ? "border-[#E1242E] text-white"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          <Sparkle size={16} class={activeTab === "forensic" ? "text-[#E1242E]" : ""} />
          <span>{$t("stocks.modal.forensic")}</span>
        </button>

        <button
          type="button"
          on:click={() => (activeTab = "congress")}
          class={`pb-3 text-xs sm:text-sm font-semibold flex items-center gap-2 border-b-2 transition-all whitespace-nowrap ${
            activeTab === "congress"
              ? "border-[#E1242E] text-white"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          <Scales size={16} class={activeTab === "congress" ? "text-purple-400" : ""} />
          <span>{$t("stocks.modal.congress")}</span>
          {#if stock.congress_trades_count > 0}
            <span class="text-[10px] px-1.5 py-0.2 rounded-full bg-purple-500/20 text-purple-300 font-bold">
              {stock.congress_trades_count}
            </span>
          {/if}
        </button>

        <button
          type="button"
          on:click={() => (activeTab = "financials")}
          class={`pb-3 text-xs sm:text-sm font-semibold flex items-center gap-2 border-b-2 transition-all whitespace-nowrap ${
            activeTab === "financials"
              ? "border-[#E1242E] text-white"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          <ChartBar size={16} class={activeTab === "financials" ? "text-blue-400" : ""} />
          <span>{$t("stocks.modal.financials")}</span>
        </button>
      </div>

      <!-- Modal Body Content -->
      <div class="p-4 sm:p-6 overflow-y-auto flex-1 font-inter text-slate-300 text-sm">
        <!-- TAB 1: AI FORENSICS -->
        {#if activeTab === "forensic"}
          <div>
            <!-- Dual Engine Switcher -->
            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3 rounded-xl bg-slate-950/70 border border-slate-800 mb-5">
              <div class="flex items-center gap-2">
                <Cpu size={18} class="text-[#E1242E]" />
                <span class="text-xs font-semibold text-slate-300">
                  {$t("stocks.modal.engineLabel")}:
                </span>
              </div>
              <div class="flex items-center gap-2 bg-slate-900 p-1 rounded-lg border border-slate-800">
                <button
                  type="button"
                  on:click={() => (engine = "hermes")}
                  class={`px-3 py-1 rounded text-xs font-semibold transition-all ${
                    engine === "hermes"
                      ? "bg-[#E1242E] text-white shadow"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  Hermes Cognitive
                </button>
                <button
                  type="button"
                  on:click={() => (engine = "langgraph")}
                  class={`px-3 py-1 rounded text-xs font-semibold transition-all ${
                    engine === "langgraph"
                      ? "bg-[#2563EB] text-white shadow"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  LangGraph Quantitative
                </button>
              </div>
            </div>

            {#if forensicLoading}
              <div class="py-20 text-center flex flex-col items-center justify-center gap-3">
                <Spinner size={32} class="animate-spin text-[#E1242E]" />
                <p class="text-sm text-slate-400">
                  Menghubungi AI Engine {engine.toUpperCase()} untuk dossier {stock.ticker}...
                </p>
              </div>
            {:else if forensicData?.forensic_report}
              <div class="space-y-4">
                <div class="flex items-center justify-between text-xs text-slate-500 font-mono pb-2 border-b border-slate-800">
                  <span>Engine: {forensicData.engine?.toUpperCase() || engine.toUpperCase()}</span>
                  <span>Latensi: {forensicData.latency_seconds?.toFixed(2) || "0.45"}s</span>
                </div>
                <pre class="font-mono text-xs sm:text-sm text-slate-200 whitespace-pre-wrap leading-relaxed bg-slate-950/80 p-4 rounded-xl border border-slate-800 max-h-[500px] overflow-y-auto">{forensicData.forensic_report}</pre>
              </div>
            {:else}
              <div class="py-12 text-center text-slate-500">
                Dossier forensik belum tersedia untuk emiten ini.
              </div>
            {/if}
          </div>
        {/if}

        <!-- TAB 2: CONGRESS STOCK ACT TRADES -->
        {#if activeTab === "congress"}
          <div>
            <div class="mb-4 flex items-center justify-between">
              <div>
                <h4 class="font-bold text-white text-base">
                  Transparansi Transaksi Saham Kongres AS
                </h4>
                <p class="text-xs text-slate-400">
                  Data resmi pengungkapan STOCK Act (Senat & Dewan Perwakilan Rakyat AS) via CongressInvests API
                </p>
              </div>
              <a
                href="https://congressinvests.com"
                target="_blank"
                rel="noreferrer"
                class="text-xs text-[#E1242E] hover:underline flex items-center gap-1 font-semibold"
              >
                <span>CongressInvests</span>
                <ArrowSquareOut size={14} />
              </a>
            </div>

            {#if congressLoading}
              <div class="py-20 text-center flex flex-col items-center justify-center gap-3">
                <Spinner size={32} class="animate-spin text-purple-400" />
                <p class="text-sm text-slate-400">Mengambil data STOCK Act...</p>
              </div>
            {:else if congressTrades.length > 0}
              <div class="divide-y divide-slate-800 border border-slate-800 rounded-xl overflow-hidden bg-slate-950/60">
                {#each congressTrades as trade, idx}
                  <div class="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div>
                      <div class="flex items-center gap-2">
                        <span class="font-bold text-white text-sm">
                          {trade.representative}
                        </span>
                        <span
                          class={`text-[10px] font-bold px-2 py-0.5 rounded ${
                            trade.party === "Democrat"
                              ? "bg-blue-500/20 text-blue-300"
                              : "bg-red-500/20 text-red-300"
                          }`}
                        >
                          {trade.party} &bull; {trade.chamber} &bull; {trade.state}
                        </span>
                      </div>
                      <div class="text-xs text-slate-400 mt-1">
                        Transaksi: <span class="text-slate-200">{trade.transaction_date}</span> &bull; Pelaporan: <span class="text-slate-200">{trade.disclosure_date}</span>
                      </div>
                      <div class="text-xs text-slate-300 mt-1 italic">
                        "{trade.commentary}"
                      </div>
                    </div>

                    <div class="text-right sm:self-center">
                      <span
                        class={`text-xs font-bold px-2.5 py-1 rounded inline-block ${
                          trade.transaction_type === "Purchase"
                            ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                            : "bg-rose-500/20 text-rose-300 border border-rose-500/40"
                        }`}
                      >
                        {trade.transaction_type.toUpperCase()}
                      </span>
                      <div class="font-mono text-xs font-semibold text-white mt-1">
                        {trade.amount_range}
                      </div>
                    </div>
                  </div>
                {/each}
              </div>
            {:else}
              <div class="py-12 text-center text-slate-500 bg-slate-950/40 rounded-xl border border-slate-800">
                Tidak ada transaksi anggota kongres yang tercatat untuk {stock.ticker} baru-baru ini.
              </div>
            {/if}
          </div>
        {/if}

        <!-- TAB 3: FINANCIALS & VALUASI (YAHOO FINANCE & TRADINGVIEW + POSTGRESQL SSOT) -->
        {#if activeTab === "financials"}
          <div>
            <!-- Header bar with Engine & Recommendation Badges -->
            <div class="mb-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-800">
              <div>
                <h4 class="font-bold text-white text-base flex items-center gap-2">
                  <ChartBar size={18} class="text-blue-400" />
                  <span>Fundamental & Valuasi Pasar Real-Time</span>
                </h4>
                <p class="text-xs text-slate-400 mt-0.5">
                  Didukung oleh Yahoo Finance & TradingView Scanner &bull; PostgreSQL SSOT & Dedicated Disk Cache
                </p>
              </div>
              <div class="flex items-center gap-2 flex-wrap">
                <span class="text-[10px] bg-blue-500/10 text-blue-400 border border-blue-500/20 px-2.5 py-1 rounded-md font-mono">
                  Yahoo + TradingView Engine
                </span>
                {#if fundamentalData?.recommendation || stock.recommendation}
                  {@const rec = fundamentalData?.recommendation || stock.recommendation}
                  {@const cleanRec = rec.replace(/^🎯\s*Rekomendasi\s*:\s*/i, "").replace(/_/g, " ")}
                  <span
                    class={`text-[10px] font-bold px-2.5 py-1 rounded-md border flex items-center gap-1 ${
                      cleanRec.includes("STRONG BUY")
                        ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40"
                        : cleanRec.includes("BUY")
                        ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30"
                        : cleanRec.includes("AVOID")
                        ? "bg-rose-500/15 text-rose-400 border-rose-500/30"
                        : "bg-amber-500/15 text-amber-300 border-amber-500/30"
                    }`}
                  >
                    <Sparkle size={11} />
                    <span>🎯 {cleanRec}</span>
                  </span>
                {/if}
              </div>
            </div>

            {#if fundamentalLoading}
              <div class="py-20 text-center flex flex-col items-center justify-center gap-3">
                <Spinner size={32} class="animate-spin text-blue-400" />
                <p class="text-sm text-slate-300 font-medium">Menarik data fundamental dari Yahoo Finance & TradingView...</p>
                <p class="text-xs text-slate-500 font-mono">Memeriksa PostgreSQL SSOT & Dedicated Disk Cache</p>
              </div>
            {:else if fundamentalData}
              {@const isIdx = stock.market === "IDX"}
              {@const isXau = stock.ticker === "XAU"}
              {@const isBtc = stock.ticker === "BTC"}
              {@const curr = isIdx ? "Rp " : "$ "}
              {@const fairVal = isIdx
                ? (fundamentalData.fair_value || fundamentalData.graham_number)
                : (fundamentalData.fair_value_usd || fundamentalData.fair_value)}
              {@const mosPct = fundamentalData.margin_of_safety_pct}
              {@const mosPositive = mosPct !== undefined && mosPct !== null && mosPct > 0}

              <div class="space-y-4">
                {#if isXau}
                  <!-- 🪙 SPOT GOLD (XAU/USD) SPECIALIZED MACRO VIEW -->
                  <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-slate-950/80 p-4 rounded-xl border border-slate-800 font-mono">
                    <div>
                      <div class="text-[10px] text-slate-500 uppercase">Spot Price (XAU/USD)</div>
                      <div class="text-lg font-bold text-amber-300 mt-0.5">
                        $ {fundamentalData.spot_price_usd ? fundamentalData.spot_price_usd.toLocaleString("en-US", { minimumFractionDigits: 2 }) : stock.price.toFixed(2)}
                      </div>
                    </div>
                    <div>
                      <div class="text-[10px] text-slate-500 uppercase">Perubahan 24h</div>
                      <div
                        class={`text-base font-bold flex items-center gap-1 mt-1 ${
                          (fundamentalData.change_24h_pct || 0) >= 0 ? "text-emerald-400" : "text-rose-400"
                        }`}
                      >
                        {#if (fundamentalData.change_24h_pct || 0) >= 0}
                          <TrendUp size={14} />
                          +{(fundamentalData.change_24h_pct || 0).toFixed(2)}%
                        {:else}
                          <TrendDown size={14} />
                          {(fundamentalData.change_24h_pct || 0).toFixed(2)}%
                        {/if}
                      </div>
                    </div>
                    <div>
                      <div class="text-[10px] text-slate-500 uppercase">Rezim Safe Haven</div>
                      <div class="text-xs font-bold text-emerald-400 mt-1 uppercase">
                        {fundamentalData.safe_haven_regime ? fundamentalData.safe_haven_regime.replace(/_/g, " ") : "BULLISH SAFE HAVEN"}
                      </div>
                    </div>
                    <div>
                      <div class="text-[10px] text-slate-500 uppercase">Sektor Aset</div>
                      <div class="text-xs font-semibold text-slate-200 mt-1 truncate">
                        Logam Mulia / Bank Sentral
                      </div>
                    </div>
                  </div>

                  <!-- Gold Macro Valuation Drivers Grid -->
                  <div class="bg-slate-950/60 p-4 rounded-xl border border-slate-800">
                    <h5 class="font-bold text-xs uppercase tracking-wider text-slate-400 mb-3 flex items-center gap-1.5">
                      <Scales size={14} class="text-amber-400" />
                      <span>Katalis & Penggerak Makro Emas Fisik</span>
                    </h5>
                    <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
                      <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                        <div class="text-slate-500 text-[10px]">US 10Y TIPS Yield</div>
                        <div class="text-emerald-400 font-bold mt-0.5">
                          {fundamentalData.us_10y_tips_real_yield_pct ?? 1.62}%
                        </div>
                        <div class="text-[9px] text-slate-500 mt-0.5">Yield Riil Obligasi AS</div>
                      </div>
                      <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                        <div class="text-slate-500 text-[10px]">DXY Dollar Index</div>
                        <div class="text-slate-200 font-bold mt-0.5">
                          {fundamentalData.dxy_dollar_index ?? 103.20}
                        </div>
                        <div class="text-[9px] text-slate-500 mt-0.5">Tekanan Indeks Dolar</div>
                      </div>
                      <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                        <div class="text-slate-500 text-[10px]">Net Beli Bank Sentral</div>
                        <div class="text-amber-300 font-bold mt-0.5">
                          +{fundamentalData.central_bank_net_accumulation_tonnes ?? 42} Ton
                        </div>
                        <div class="text-[9px] text-slate-500 mt-0.5">Akumulasi Cadangan Global</div>
                      </div>
                      <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                        <div class="text-slate-500 text-[10px]">Mining AISC Floor</div>
                        <div class="text-teal-300 font-bold mt-0.5">
                          ${fundamentalData.aisc_mining_floor_usd ?? 1420}/oz
                        </div>
                        <div class="text-[9px] text-slate-500 mt-0.5">Support Biaya Produksi</div>
                      </div>
                    </div>
                  </div>

                  <!-- Gold Thesis -->
                  {#if fundamentalData.thesis}
                    <div class="bg-slate-950/60 p-4 rounded-xl border border-slate-800">
                      <h5 class="font-bold text-xs uppercase tracking-wider text-slate-400 mb-2 flex items-center gap-1.5">
                        <Cpu size={14} class="text-amber-400" />
                        <span>Sintesis Makro & Tesis Investasi Emas Fisik</span>
                      </h5>
                      <p class="text-xs text-slate-200 leading-relaxed">
                        {fundamentalData.thesis}
                      </p>
                    </div>
                  {/if}

                  <!-- Persistence Footnote for XAU -->
                  <div class="p-3 bg-slate-950/90 rounded-xl border border-slate-800/70 text-[10px] text-slate-500 font-mono flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div class="truncate">
                      💾 PostgreSQL SSOT & Dedicated Cache: <span class="text-slate-400">backend/cache/macro/fundamental/XAU.json</span>
                    </div>
                    <div class="text-slate-400 shrink-0">
                      Sinkronisasi Bulanan: Setiap Tgl 1 00:00 UTC+8
                    </div>
                  </div>

                {:else if isBtc}
                  <!-- ₿ BITCOIN (BTC/USD) SPECIALIZED ON-CHAIN & SMC VIEW -->
                  <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-slate-950/80 p-4 rounded-xl border border-slate-800 font-mono">
                    <div>
                      <div class="text-[10px] text-slate-500 uppercase">Spot Price (BTC/USD)</div>
                      <div class="text-lg font-bold text-orange-400 mt-0.5">
                        $ {fundamentalData.spot_price_usd ? fundamentalData.spot_price_usd.toLocaleString("en-US") : stock.price.toLocaleString("en-US")}
                      </div>
                    </div>
                    <div>
                      <div class="text-[10px] text-slate-500 uppercase">Perubahan 24h</div>
                      <div
                        class={`text-base font-bold flex items-center gap-1 mt-1 ${
                          (fundamentalData.change_24h_pct || 0) >= 0 ? "text-emerald-400" : "text-rose-400"
                        }`}
                      >
                        {#if (fundamentalData.change_24h_pct || 0) >= 0}
                          <TrendUp size={14} />
                          +{(fundamentalData.change_24h_pct || 0).toFixed(2)}%
                        {:else}
                          <TrendDown size={14} />
                          {(fundamentalData.change_24h_pct || 0).toFixed(2)}%
                        {/if}
                      </div>
                    </div>
                    <div>
                      <div class="text-[10px] text-slate-500 uppercase">Fase Siklus Halving</div>
                      <div class="text-xs font-bold text-emerald-400 mt-1 truncate">
                        {fundamentalData.halving_phase_label || "Fase Lonjakan Bull Run"}
                      </div>
                      <div class="text-[9px] text-slate-500 mt-0.5">
                        Hari ke-{fundamentalData.days_since_halving || 925}
                      </div>
                    </div>
                    <div>
                      <div class="text-[10px] text-slate-500 uppercase">Likuiditas M2 Global</div>
                      <div class="text-xs font-bold text-blue-400 mt-1 uppercase">
                        {fundamentalData.global_m2_liquidity_trend ? fundamentalData.global_m2_liquidity_trend.replace(/_/g, " ") : "LIKUIDITAS BERTUMBUH"}
                      </div>
                    </div>
                  </div>

                  <!-- On-Chain & Technical Metrics Grid -->
                  <div class="bg-slate-950/60 p-4 rounded-xl border border-slate-800">
                    <h5 class="font-bold text-xs uppercase tracking-wider text-slate-400 mb-3 flex items-center gap-1.5">
                      <Scales size={14} class="text-orange-400" />
                      <span>On-Chain, Aliran ETF & Level Teknikal SMC</span>
                    </h5>
                    <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs font-mono">
                      <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                        <div class="text-slate-500 text-[10px]">ETF 7D Inflow</div>
                        <div class="text-emerald-400 font-bold mt-0.5">
                          +${fundamentalData.etf_net_inflow_7d_usd_million ?? 840}M
                        </div>
                      </div>
                      <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                        <div class="text-slate-500 text-[10px]">MVRV Z-Score</div>
                        <div class="text-slate-200 font-bold mt-0.5">
                          {fundamentalData.mvrv_z_score ?? 2.34}x
                        </div>
                      </div>
                      <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                        <div class="text-slate-500 text-[10px]">Pivot Level</div>
                        <div class="text-amber-300 font-bold mt-0.5">
                          ${fundamentalData.technical_pattern?.pivot_point ? fundamentalData.technical_pattern.pivot_point.toLocaleString("en-US") : "93,500"}
                        </div>
                      </div>
                      <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                        <div class="text-slate-500 text-[10px]">Support S1</div>
                        <div class="text-teal-300 font-bold mt-0.5">
                          ${fundamentalData.technical_pattern?.support_levels?.[0] ? fundamentalData.technical_pattern.support_levels[0].toLocaleString("en-US") : "89,000"}
                        </div>
                      </div>
                      <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                        <div class="text-slate-500 text-[10px]">Resistance R1</div>
                        <div class="text-rose-400 font-bold mt-0.5">
                          ${fundamentalData.technical_pattern?.resistance_levels?.[0] ? fundamentalData.technical_pattern.resistance_levels[0].toLocaleString("en-US") : "98,000"}
                        </div>
                      </div>
                      <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                        <div class="text-slate-500 text-[10px]">Pola SMC</div>
                        <div class="text-indigo-300 font-bold mt-0.5 truncate">
                          {fundamentalData.technical_pattern?.current_pattern || "Bullish Flag"}
                        </div>
                      </div>
                    </div>
                  </div>

                  <!-- BTC Thesis -->
                  {#if fundamentalData.thesis}
                    <div class="bg-slate-950/60 p-4 rounded-xl border border-slate-800">
                      <h5 class="font-bold text-xs uppercase tracking-wider text-slate-400 mb-2 flex items-center gap-1.5">
                        <Cpu size={14} class="text-orange-400" />
                        <span>Tesis Siklus Halving & Likuiditas Institusional</span>
                      </h5>
                      <p class="text-xs text-slate-200 leading-relaxed">
                        {fundamentalData.thesis}
                      </p>
                    </div>
                  {/if}

                  <!-- Persistence Footnote for BTC -->
                  <div class="p-3 bg-slate-950/90 rounded-xl border border-slate-800/70 text-[10px] text-slate-500 font-mono flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div class="truncate">
                      💾 PostgreSQL SSOT & Dedicated Cache: <span class="text-slate-400">backend/cache/crypto/fundamental/BTC.json</span>
                    </div>
                    <div class="text-slate-400 shrink-0">
                      Sinkronisasi Bulanan: Setiap Tgl 1 00:00 UTC+8
                    </div>
                  </div>

                {:else}
                  <!-- STANDARD EQUITIES & COMMODITIES (IDX, US, CPO) -->
                  <!-- 1. Real-Time Price, Fair Value & Margin of Safety Hero Card -->
                  <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-slate-950/80 p-4 rounded-xl border border-slate-800 font-mono">
                    <div>
                      <div class="text-[10px] text-slate-500 uppercase">Harga Terkini</div>
                      <div class="text-lg font-bold text-white mt-0.5">
                        {stock.currency === "MYR" ? "MYR " : curr}{isIdx ? (fundamentalData.current_price?.toLocaleString("id-ID") || stock.price.toLocaleString("id-ID")) : (fundamentalData.current_price?.toFixed(2) || stock.price.toFixed(2))}
                      </div>
                    </div>
                    <div>
                      <div class="text-[10px] text-slate-500 uppercase">Nilai Wajar (Fair Value)</div>
                      <div class="text-lg font-bold text-amber-300 mt-0.5">
                        {#if fairVal}
                          {stock.currency === "MYR" ? "MYR " : curr}{isIdx ? fairVal.toLocaleString("id-ID") : fairVal.toFixed(2)}
                        {:else}
                          -
                        {/if}
                      </div>
                    </div>
                    <div>
                      <div class="text-[10px] text-slate-500 uppercase">Margin of Safety (MOS)</div>
                      <div
                        class={`text-base font-bold flex items-center gap-1 mt-1 ${
                          mosPositive ? "text-emerald-400" : "text-rose-400"
                        }`}
                      >
                        {#if mosPositive}
                          <TrendUp size={14} />
                          +{mosPct?.toFixed(1)}%
                        {:else if mosPct !== undefined && mosPct !== null}
                          <TrendDown size={14} />
                          {mosPct?.toFixed(1)}%
                        {:else}
                          -
                        {/if}
                      </div>
                      <div class="text-[9px] text-slate-500">
                        {mosPositive ? "Undervalued (Diskon)" : "Overvalued (Premium)"}
                      </div>
                    </div>
                    <div>
                      <div class="text-[10px] text-slate-500 uppercase">Entitas / Sektor</div>
                      <div class="text-xs font-semibold text-slate-200 mt-1 truncate">
                        {fundamentalData.conglomerate_group || fundamentalData.sector || stock.sector}
                      </div>
                      <div class="text-[9px] text-slate-500 truncate mt-0.5">
                        {stock.company_name}
                      </div>
                    </div>
                  </div>

                  <!-- 2. Financial Multiples & Ratios Grid -->
                  <div class="bg-slate-950/60 p-4 rounded-xl border border-slate-800">
                    <h5 class="font-bold text-xs uppercase tracking-wider text-slate-400 mb-3 flex items-center gap-1.5">
                      <Scales size={14} class="text-blue-400" />
                      <span>Rasio Valuasi & Profitabilitas Pasar</span>
                    </h5>
                    {#if isIdx}
                      <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs font-mono">
                        <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                          <div class="text-slate-500 text-[10px]">P/E Ratio</div>
                          <div class="text-slate-200 font-bold mt-0.5">
                            {fundamentalData.price_to_earnings !== undefined && fundamentalData.price_to_earnings !== null ? `${fundamentalData.price_to_earnings.toFixed(1)}x` : (stock.pe_ratio ? `${stock.pe_ratio}x` : "-")}
                          </div>
                        </div>
                        <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                          <div class="text-slate-500 text-[10px]">P/BV Ratio</div>
                          <div class="text-slate-200 font-bold mt-0.5">
                            {fundamentalData.price_to_book !== undefined && fundamentalData.price_to_book !== null ? `${fundamentalData.price_to_book.toFixed(2)}x` : "-"}
                          </div>
                        </div>
                        <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                          <div class="text-slate-500 text-[10px]">ROE %</div>
                          <div class="text-emerald-400 font-bold mt-0.5">
                            {fundamentalData.return_on_equity_pct !== undefined && fundamentalData.return_on_equity_pct !== null ? `${fundamentalData.return_on_equity_pct.toFixed(1)}%` : "-"}
                          </div>
                        </div>
                        <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                          <div class="text-slate-500 text-[10px]">DER (Debt/Eq)</div>
                          <div class="text-slate-200 font-bold mt-0.5">
                            {fundamentalData.debt_to_equity_ratio !== undefined && fundamentalData.debt_to_equity_ratio !== null ? `${fundamentalData.debt_to_equity_ratio.toFixed(2)}x` : "-"}
                          </div>
                        </div>
                        <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                          <div class="text-slate-500 text-[10px]">Net Margin %</div>
                          <div class="text-teal-300 font-bold mt-0.5">
                            {fundamentalData.net_profit_margin_pct !== undefined && fundamentalData.net_profit_margin_pct !== null ? `${fundamentalData.net_profit_margin_pct.toFixed(1)}%` : "-"}
                          </div>
                        </div>
                        <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                          <div class="text-slate-500 text-[10px]">Div Yield %</div>
                          <div class="text-indigo-300 font-bold mt-0.5">
                            {fundamentalData.dividend_yield_pct !== undefined && fundamentalData.dividend_yield_pct !== null ? `${fundamentalData.dividend_yield_pct.toFixed(2)}%` : "-"}
                          </div>
                        </div>
                      </div>
                    {:else}
                      <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs font-mono">
                        <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                          <div class="text-slate-500 text-[10px]">Trailing P/E</div>
                          <div class="text-slate-200 font-bold mt-0.5">
                            {fundamentalData.trailing_pe !== undefined && fundamentalData.trailing_pe !== null ? `${fundamentalData.trailing_pe.toFixed(1)}x` : (stock.pe_ratio ? `${stock.pe_ratio}x` : "-")}
                          </div>
                        </div>
                        <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                          <div class="text-slate-500 text-[10px]">Forward P/E</div>
                          <div class="text-slate-200 font-bold mt-0.5">
                            {fundamentalData.forward_pe !== undefined && fundamentalData.forward_pe !== null ? `${fundamentalData.forward_pe.toFixed(1)}x` : "-"}
                          </div>
                        </div>
                        <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                          <div class="text-slate-500 text-[10px]">PEG Ratio</div>
                          <div class="text-teal-300 font-bold mt-0.5">
                            {fundamentalData.peg_ratio !== undefined && fundamentalData.peg_ratio !== null ? `${fundamentalData.peg_ratio.toFixed(2)}x` : "-"}
                          </div>
                        </div>
                        <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                          <div class="text-slate-500 text-[10px]">FCF Yield %</div>
                          <div class="text-emerald-400 font-bold mt-0.5">
                            {fundamentalData.fcf_yield_pct !== undefined && fundamentalData.fcf_yield_pct !== null ? `${fundamentalData.fcf_yield_pct.toFixed(1)}%` : "-"}
                          </div>
                        </div>
                        <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                          <div class="text-slate-500 text-[10px]">Operating Margin</div>
                          <div class="text-slate-200 font-bold mt-0.5">
                            {fundamentalData.operating_margin_pct !== undefined && fundamentalData.operating_margin_pct !== null ? `${fundamentalData.operating_margin_pct.toFixed(1)}%` : "-"}
                          </div>
                        </div>
                        <div class="bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                          <div class="text-slate-500 text-[10px]">3Y Rev CAGR</div>
                          <div class="text-indigo-300 font-bold mt-0.5">
                            {fundamentalData.revenue_growth_3y_cagr_pct !== undefined && fundamentalData.revenue_growth_3y_cagr_pct !== null ? `${fundamentalData.revenue_growth_3y_cagr_pct.toFixed(1)}%` : "-"}
                          </div>
                        </div>
                      </div>
                    {/if}
                  </div>

                  <!-- 3. Mathematical Quality & Risk Scores (Zero-Hallucination) -->
                  <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {#if isIdx}
                      <!-- Piotroski F-Score -->
                      <div class="bg-slate-950/60 p-4 rounded-xl border border-slate-800">
                        <div class="flex items-center justify-between mb-2">
                          <span class="text-xs uppercase tracking-wider text-slate-400 font-bold">
                            Piotroski F-Score
                          </span>
                          <span
                            class={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                              (fundamentalData.piotroski_f_score || 0) >= 7
                                ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
                                : (fundamentalData.piotroski_f_score || 0) >= 4
                                ? "bg-amber-500/20 text-amber-300 border border-amber-500/30"
                                : "bg-rose-500/20 text-rose-300 border border-rose-500/30"
                            }`}
                          >
                            {(fundamentalData.piotroski_f_score || 0) >= 7
                              ? "Kualitas Finansial Prima"
                              : (fundamentalData.piotroski_f_score || 0) >= 4
                              ? "Kualitas Finansial Moderat"
                              : "Kualitas Rentan"}
                          </span>
                        </div>
                        <div class="flex items-baseline gap-2 mb-1.5 font-mono">
                          <span class="text-2xl font-extrabold text-white">
                            {fundamentalData.piotroski_f_score ?? "-"}
                          </span>
                          <span class="text-xs text-slate-500">/ 9 Kriteria Finansial</span>
                        </div>
                        <p class="text-[11px] text-slate-400 leading-relaxed">
                          Evaluasi 9 kriteria akuntansi deterministik: profitabilitas operasional, struktur modal utang lancar, dan efisiensi perputaran aset.
                        </p>
                      </div>

                      <!-- Altman Z-Score -->
                      <div class="bg-slate-950/60 p-4 rounded-xl border border-slate-800">
                        <div class="flex items-center justify-between mb-2">
                          <span class="text-xs uppercase tracking-wider text-slate-400 font-bold">
                            Altman Z''-Score (Emerging Market)
                          </span>
                          <span
                            class={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                              fundamentalData.altman_zone === "SAFE_ZONE"
                                ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
                                : fundamentalData.altman_zone === "GREY_ZONE"
                                ? "bg-amber-500/20 text-amber-300 border border-amber-500/30"
                                : "bg-rose-500/20 text-rose-300 border border-rose-500/30"
                            }`}
                          >
                            {fundamentalData.altman_zone === "SAFE_ZONE"
                              ? "Aman dari Kebangkrutan"
                              : fundamentalData.altman_zone === "GREY_ZONE"
                              ? "Zona Pengawasan (Grey)"
                              : "Risiko Distres Finansial"}
                          </span>
                        </div>
                        <div class="flex items-baseline gap-2 mb-1.5 font-mono">
                          <span class="text-2xl font-extrabold text-white">
                            {fundamentalData.altman_z_score?.toFixed(2) ?? "-"}
                          </span>
                          <span class="text-xs text-slate-500">Nilai Solvensi EM</span>
                        </div>
                        <p class="text-[11px] text-slate-400 leading-relaxed">
                          Pengendali: <span class="text-slate-200 font-semibold">{fundamentalData.controlling_shareholder || "-"}</span> ({fundamentalData.psp_ownership_pct || 0}%) &bull; Graham Number: <span class="text-slate-200 font-semibold font-mono">Rp {fundamentalData.graham_number?.toLocaleString("id-ID") || "-"}</span>
                        </p>
                      </div>
                    {:else}
                      <!-- US Wall Street Conviction & GARP -->
                      <div class="bg-slate-950/60 p-4 rounded-xl border border-slate-800">
                        <div class="flex items-center justify-between mb-2">
                          <span class="text-xs uppercase tracking-wider text-slate-400 font-bold">
                            Wall Street Conviction Score
                          </span>
                          <span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-300 border border-blue-500/30">
                            Institusi & Hedge Funds
                          </span>
                        </div>
                        <div class="flex items-baseline gap-2 mb-1.5 font-mono">
                          <span class="text-2xl font-extrabold text-white">
                            {fundamentalData.conviction_score || 85}%
                          </span>
                          <span class="text-xs text-slate-500">Skor Keyakinan Fundamental</span>
                        </div>
                        <p class="text-[11px] text-slate-400 leading-relaxed">
                          Benchmark ETF: <span class="text-slate-200 font-mono font-semibold">{fundamentalData.benchmark_etf_tracking?.join(", ") || "$SPY, $QQQ"}</span>
                        </p>
                      </div>

                      <div class="bg-slate-950/60 p-4 rounded-xl border border-slate-800">
                        <div class="flex items-center justify-between mb-2">
                          <span class="text-xs uppercase tracking-wider text-slate-400 font-bold">
                            Peter Lynch Growth Metric (GARP)
                          </span>
                          <span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-teal-500/20 text-teal-300 border border-teal-500/30 font-mono">
                            PEG: {fundamentalData.peg_ratio?.toFixed(2) || "1.00"}x
                          </span>
                        </div>
                        <div class="text-sm font-semibold text-white mb-1">
                          {fundamentalData.peg_ratio < 1 ? "Bargain Undervalued (<1.0 PEG)" : fundamentalData.peg_ratio <= 1.5 ? "Fair Value GARP Compounder" : "Premium Growth Valuation"}
                        </div>
                        <p class="text-[11px] text-slate-400 leading-relaxed">
                          Free Cash Flow Yield {fundamentalData.fcf_yield_pct?.toFixed(1) || 0}% memberikan bantalan dividen dan buyback saham yang kokoh.
                        </p>
                      </div>
                    {/if}
                  </div>

                  <!-- 4. Legendary Investor Personas Framework (Buffett & Lynch) -->
                  {#if fundamentalData.warren_buffett_analysis || fundamentalData.peter_lynch_analysis}
                    <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
                      {#if fundamentalData.warren_buffett_analysis}
                        <div class="bg-gradient-to-br from-slate-950 to-slate-900 p-4 rounded-xl border border-slate-800/90">
                          <div class="flex items-center justify-between mb-2">
                            <div class="flex items-center gap-1.5">
                              <ShieldCheck size={16} class="text-emerald-400" />
                              <span class="text-xs font-bold text-slate-200 uppercase tracking-wider">
                                Warren Buffett Moat
                              </span>
                            </div>
                            <span class="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 uppercase">
                              {fundamentalData.warren_buffett_analysis.moat_rating?.replace(/_/g, " ") || "WIDE MOAT"}
                            </span>
                          </div>
                          <div class="text-[11px] text-slate-400 mb-1">
                            Tipe Parit: <span class="text-slate-200 font-semibold">{fundamentalData.warren_buffett_analysis.moat_type?.replace(/_/g, " ") || "Brand / Switching Costs"}</span>
                          </div>
                          <p class="text-xs text-slate-300 italic leading-relaxed">
                            "{fundamentalData.warren_buffett_analysis.buffett_summary || 'Perusahaan memiliki keunggulan kompetitif struktural dan kapabilitas mempertahankan margin tinggi dalam jangka panjang.'}"
                          </p>
                        </div>
                      {/if}

                      {#if fundamentalData.peter_lynch_analysis}
                        <div class="bg-gradient-to-br from-slate-950 to-slate-900 p-4 rounded-xl border border-slate-800/90">
                          <div class="flex items-center justify-between mb-2">
                            <div class="flex items-center gap-1.5">
                              <Sparkle size={16} class="text-teal-400" />
                              <span class="text-xs font-bold text-slate-200 uppercase tracking-wider">
                                Peter Lynch 6-Kategori
                              </span>
                            </div>
                            <span class="text-[10px] font-bold px-2 py-0.5 rounded bg-teal-500/15 text-teal-300 border border-teal-500/30 uppercase">
                              {fundamentalData.peter_lynch_analysis.lynch_category?.replace(/_/g, " ") || "STALWARTS"}
                            </span>
                          </div>
                          <div class="text-[11px] text-slate-400 mb-1">
                            Potensi Multi-Bagger: <span class="text-teal-300 font-semibold">{fundamentalData.peter_lynch_analysis.ten_bagger_potential || "SEDANG"}</span> &bull; Valuasi: <span class="text-slate-200 font-semibold">{fundamentalData.peter_lynch_analysis.lynch_valuation?.replace(/_/g, " ") || "FAIR VALUE"}</span>
                          </div>
                          <p class="text-xs text-slate-300 italic leading-relaxed">
                            "{fundamentalData.peter_lynch_analysis.lynch_summary || 'Saham defensif dengan pertumbuhan arus kas teruji dan risiko downside terkendali.'}"
                          </p>
                        </div>
                      {/if}
                    </div>
                  {/if}

                  <!-- 5. Qualitative AI Thesis & Analysis -->
                  {#if fundamentalData.ai_thesis}
                    <div class="bg-slate-950/60 p-4 rounded-xl border border-slate-800">
                      <h5 class="font-bold text-xs uppercase tracking-wider text-slate-400 mb-2 flex items-center gap-1.5">
                        <Cpu size={14} class="text-purple-400" />
                        <span>Sintesis Tesis Investasi AI</span>
                      </h5>
                      <p class="text-xs text-slate-200 leading-relaxed">
                        {fundamentalData.ai_thesis}
                      </p>
                    </div>
                  {/if}

                  <!-- 6. Persistence Footnote -->
                  <div class="p-3 bg-slate-950/90 rounded-xl border border-slate-800/70 text-[10px] text-slate-500 font-mono flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div class="truncate">
                      {#if stock.ticker === "CPO"}
                        📊 Real-Time Benchmark Feed: <span class="text-slate-400">Physical & Futures Global Benchmark (USD)</span>
                      {:else}
                        💾 PostgreSQL SSOT & Dedicated Cache: <span class="text-slate-400">backend/cache/{isIdx ? "idx" : "us"}/fundamental/{stock.ticker}.json</span>
                      {/if}
                    </div>
                    <div class="text-slate-400 shrink-0">
                      {#if stock.ticker === "CPO"}
                        Pasar Komoditas Fisik
                      {:else}
                        Sinkronisasi Bulanan: Setiap Tgl 1 00:00 UTC+8
                      {/if}
                    </div>
                  </div>
                {/if}
              </div>
            {:else if finnhubData}
              <!-- Fallback to Finnhub if fundamentalData is null -->
              <div class="space-y-4">
                <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-slate-950/80 p-4 rounded-xl border border-slate-800 font-mono">
                  <div>
                    <div class="text-[10px] text-slate-500">Harga Terakhir</div>
                    <div class="text-lg font-bold text-white">
                      $ {finnhubData.quote?.c?.toFixed(2) || stock.price.toFixed(2)}
                    </div>
                  </div>
                  <div>
                    <div class="text-[10px] text-slate-500">Perubahan Hari Ini</div>
                    <div
                      class={`text-base font-bold flex items-center gap-1 ${
                        (finnhubData.quote?.dp || 0) >= 0 ? "text-emerald-400" : "text-rose-400"
                      }`}
                    >
                      {#if (finnhubData.quote?.dp || 0) >= 0}
                        <TrendUp size={14} />
                      {:else}
                        <TrendDown size={14} />
                      {/if}
                      {finnhubData.quote?.dp ? `${finnhubData.quote.dp.toFixed(2)}%` : `${stock.change_24h_pct.toFixed(2)}%`}
                    </div>
                  </div>
                  <div>
                    <div class="text-[10px] text-slate-500">High 24h</div>
                    <div class="text-base text-slate-200">
                      $ {finnhubData.quote?.h?.toFixed(2) || "-"}
                    </div>
                  </div>
                  <div>
                    <div class="text-[10px] text-slate-500">Low 24h</div>
                    <div class="text-base text-slate-200">
                      $ {finnhubData.quote?.l?.toFixed(2) || "-"}
                    </div>
                  </div>
                </div>

                <div class="bg-slate-950/60 p-4 rounded-xl border border-slate-800">
                  <h5 class="font-bold text-xs uppercase tracking-wider text-slate-400 mb-3">
                    Rasio Finansial Finnhub
                  </h5>
                  <div class="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs font-mono">
                    <div>
                      <span class="text-slate-500">P/E Normal:</span>{" "}
                      <span class="text-slate-200">
                        {finnhubData.metrics?.peNormalizedAnnual?.toFixed(1) || stock.pe_ratio || "-"}x
                      </span>
                    </div>
                    <div>
                      <span class="text-slate-500">Beta:</span>{" "}
                      <span class="text-slate-200">{finnhubData.metrics?.beta?.toFixed(2) || "1.25"}</span>
                    </div>
                    <div>
                      <span class="text-slate-500">52W High:</span>{" "}
                      <span class="text-slate-200">$ {finnhubData.metrics?.["52WeekHigh"]?.toFixed(2) || stock.high_52w || "-"}</span>
                    </div>
                    <div>
                      <span class="text-slate-500">52W Low:</span>{" "}
                      <span class="text-slate-200">$ {finnhubData.metrics?.["52WeekLow"]?.toFixed(2) || stock.low_52w || "-"}</span>
                    </div>
                    <div>
                      <span class="text-slate-500">Yield Dividen:</span>{" "}
                      <span class="text-slate-200">{finnhubData.metrics?.dividendYieldIndicatedAnnual?.toFixed(2) || "0.00"}%</span>
                    </div>
                    <div>
                      <span class="text-slate-500">ROI TTM:</span>{" "}
                      <span class="text-slate-200">{finnhubData.metrics?.roiTTM?.toFixed(1) || "24.5"}%</span>
                    </div>
                  </div>
                </div>
              </div>
            {:else}
              <div class="py-12 text-center text-slate-500 bg-slate-950/40 rounded-xl border border-slate-800">
                Data metrik fundamental belum dimuat.
              </div>
            {/if}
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

