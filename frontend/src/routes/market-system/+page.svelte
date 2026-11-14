<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { page } from '$app/stores';
  import { t } from '../../lib/i18n';
  import DashboardNavbar from '../../components/layout/DashboardNavbar.svelte';
  import Footer from '../../components/layout/Footer.svelte';
  import MarketChartHero from '../../components/stocks/MarketChartHero.svelte';
  import GlobalMarketTickerStrip from '../../components/stocks/GlobalMarketTickerStrip.svelte';
  import StockSearchBar from '../../components/stocks/StockSearchBar.svelte';
  import StockCardGrid from '../../components/stocks/StockCardGrid.svelte';
  import StockDetailModal from '../../components/stocks/StockDetailModal.svelte';
  import HotNewsSection from '../../components/stocks/HotNewsSection.svelte';
  import MacroNewsCouncilSuite from '../../components/stocks/MacroNewsCouncilSuite.svelte';
  import FloatingTanyaAI from '../../components/common/FloatingTanyaAI.svelte';
  import HermesReasoningModal from '../../components/stocks/HermesReasoningModal.svelte';

  import {
    currentMarket,
    searchQuery,
    currentPage,
    stocksList,
    totalStocksCount,
    totalPagesCount,
    isFetchingStocks,
    barometerList,
    selectedBarometer,
    activeDetailStock,
    fetchBarometer,
    fetchStocks,
    setMarketFilter,
    setSearchTerm,
    setGridPage,
    openStockDetail,
    closeStockDetail,
  } from '../../controllers/stockGridController';

  import { initMarketStream, marketTicks } from '../../controllers/marketStreamController';
  import type { MarketType } from '../../models/stockGrid.types';
  import { Sparkle, Scales, Brain, ArrowsClockwise } from 'phosphor-svelte';

  let cleanupWs: () => void = () => {};
  let isHermesModalOpen = false;

  // URL searchParams sync (Defaults to 'idx' - IHSG first when no param provided)
  $: {
    const rawMarket = $page.url.searchParams.get("market");
    const target: MarketType =
      rawMarket === "macro"
        ? "all"
        : (["all", "idx", "us", "btc", "xau", "congress"].includes(rawMarket || "")
            ? (rawMarket as MarketType)
            : "idx");
    if (target !== $currentMarket) {
      setMarketFilter(target);
    }
  }

  onMount(() => {
    cleanupWs = initMarketStream([
      "BTC", "IHSG", "SPX", "XAU", "CPO",
      "NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "META",
      "BBCA", "BREN", "BMRI", "BBRI"
    ]);
    fetchBarometer();
    fetchStocks();
  });

  onDestroy(() => {
    cleanupWs();
  });

  // Dynamic live price overlay from WebSocket stream
  $: liveStocks = $stocksList.map((s) => {
    const live = $marketTicks[s.ticker];
    if (live) {
      return {
        ...s,
        price: live.price,
        change_24h_pct: live.change_pct,
        change_value: live.change_value,
      };
    }
    return s;
  });
</script>

<div class="min-h-screen bg-[#090D16] text-white flex flex-col font-inter">
  <!-- Dedicated Navbar for Market System -->
  <DashboardNavbar currentMarket={$currentMarket} />

  <main class="flex-1 max-w-[1400px] w-full mx-auto px-4 md:px-8 py-6 md:py-10">
    <!-- Page Header -->
    <div class="mb-8">
      <div class="inline-flex items-center gap-2 px-3.5 py-1 rounded-full border border-[#E1242E]/40 bg-[#E1242E]/10 text-xs font-semibold text-white mb-3 backdrop-blur-sm">
        <Sparkle size={14} class="text-[#E1242E] animate-pulse" />
        <span>Market Intelligence System</span>
      </div>
      <div class="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <h1 class="font-outfit font-extrabold text-2xl sm:text-3xl md:text-4xl text-white tracking-tight">
            {$t("stocks.title")}
          </h1>
          <p class="text-sm md:text-base text-slate-400 mt-2 max-w-3xl">
            {$t("stocks.subtitle")}
          </p>
        </div>
        <!-- Hermes AI Action Buttons -->
        <div class="flex items-center gap-2 shrink-0 mt-1">
          <!-- Force Refresh Button -->
          <button
            type="button"
            on:click={() => fetchStocks()}
            title="Force Refresh Data"
            class="flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-slate-900/80 border border-slate-700 text-slate-300 hover:text-white hover:border-slate-600 hover:bg-slate-800 transition-all cursor-pointer"
          >
            <ArrowsClockwise size={14} />
            <span class="hidden sm:inline">Refresh</span>
          </button>
          <!-- AI Reasoning Modal Button -->
          <button
            type="button"
            on:click={() => (isHermesModalOpen = true)}
            title="Lihat Penalaran AI"
            class="flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-bold bg-[#E1242E]/10 border border-[#E1242E]/40 text-[#E1242E] hover:bg-[#E1242E]/20 hover:border-[#E1242E]/70 transition-all cursor-pointer"
          >
            <Brain size={15} />
            <span>Penalaran AI</span>
          </button>
        </div>
      </div>
    </div>

    <!-- 0. Dynamic Dual Marquee Ticker Strip (Sesi Bursa & Kurs Acuan WITA) -->
    <GlobalMarketTickerStrip />

    <!-- 1. Main Interactive Hero Live Chart with On-Demand Coordinates & Auto Context Filter -->
    <MarketChartHero
      barometerItems={$barometerList}
      selectedTicker={$selectedBarometer}
    />

    {#if $currentMarket === 'all' || $currentMarket === 'xau'}
      <!-- Macro & Commodities Institutional News, Calendar & Council Suite -->
      <MacroNewsCouncilSuite />
    {:else}
      <!-- 2. Integrated Wide Search Bar (with Left Icon/Toggle for US Congress Trades) -->
      <div class="flex items-center gap-3 mb-6 w-full">
        {#if $currentMarket === 'us' || $currentMarket === 'congress'}
          <button
            type="button"
            on:click={() => setMarketFilter($currentMarket === 'congress' ? 'us' : 'congress')}
            class={`shrink-0 flex items-center gap-2 px-3.5 py-2.5 rounded-xl text-xs font-semibold whitespace-nowrap transition-all border cursor-pointer ${
              $currentMarket === 'congress'
                ? "bg-[#E1242E] text-white border-[#E1242E] shadow-sm shadow-[#E1242E]/20"
                : "bg-slate-900/60 border-slate-800 text-slate-300 hover:text-white hover:border-slate-700 hover:bg-slate-900"
            }`}
            title="Filter US Congress Insider Trades"
          >
            <Scales size={16} />
            <span class="hidden sm:inline">US Congress Trades</span>
            <span class="text-[9px] px-1.5 py-0.5 rounded-full font-bold bg-black/30 border border-white/20">STOCK Act</span>
          </button>
        {/if}
        <div class="flex-1 w-full">
          <StockSearchBar
            value={$searchQuery}
            onChange={(val) => setSearchTerm(val)}
          />
        </div>
      </div>

      <!-- 3. Multi-Asset Grid Feed with Zero-Lag SWR -->
      <StockCardGrid
        stocks={liveStocks}
        isLoading={$isFetchingStocks}
        page={$currentPage}
        totalPages={$totalPagesCount}
        totalCount={$totalStocksCount}
        selectedTicker={$selectedBarometer}
        onSelectStock={() => {}}
        onPageChange={(p) => setGridPage(p)}
        onOpenDetails={(stock) => openStockDetail(stock)}
      />

      <!-- 4. Contextual Hot News Section dynamically matching active navbar tab -->
      <HotNewsSection currentMarket={$currentMarket} />
    {/if}
  </main>

  <!-- Stock Detail Modal -->
  <StockDetailModal
    stock={$activeDetailStock}
    onClose={() => closeStockDetail()}
  />

  <!-- Hermes Reasoning Modal -->
  <HermesReasoningModal
    isOpen={isHermesModalOpen}
    onClose={() => (isHermesModalOpen = false)}
  />

  <!-- Floating Tanya AI with Live Thinking Process -->
  <FloatingTanyaAI />

  <Footer />
</div>

