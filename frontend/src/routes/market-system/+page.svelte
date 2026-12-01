<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { browser } from '$app/environment';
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
  import TopDownMacroNewsSection from '../../components/stocks/TopDownMacroNewsSection.svelte';
  import MacroAssetAdvisorSuite from '../../components/stocks/MacroAssetAdvisorSuite.svelte';
  import CategorizedNewsSummarySection from '../../components/stocks/CategorizedNewsSummarySection.svelte';
  import IHSGMacroSuite from '../../components/stocks/IHSGMacroSuite.svelte';
  import USMacroSuite from '../../components/stocks/USMacroSuite.svelte';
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
    prefetchMarketEndpoints,
    setMarketFilter,
    setSearchTerm,
    setGridPage,
    openStockDetail,
    closeStockDetail,
  } from '../../controllers/stockGridController';

  import { initMarketStream, marketTicks } from '../../controllers/marketStreamController';
  import type { MarketType, StockCardItem } from '../../models/stockGrid.types';
  import { Scales, ArrowsClockwise } from 'phosphor-svelte';

  function handleAdvisorInstrument(inst: string): void {
    const sym = (inst || '').toUpperCase().trim();
    if (sym === 'IHSG') {
      setMarketFilter('idx');
      return;
    }
    if (sym === 'SPX' || sym === 'IXIC') {
      setMarketFilter('us');
      selectedBarometer.set(sym);
      return;
    }
    if (sym === 'BTC') {
      setMarketFilter('btc');
      return;
    }
    if (['XAU', 'BRENT', 'COPPER', 'NICKEL', 'CPO', 'SILVER'].includes(sym)) {
      setMarketFilter('all');
      selectedBarometer.set(sym === 'SILVER' ? 'XAU' : sym);
      return;
    }
    const existing = $stocksList.find((s) => s.ticker.toUpperCase() === sym);
    if (existing) {
      openStockDetail(existing);
      return;
    }
    const isUs = ['NVDA', 'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA', 'META', 'AMD', 'JPM'].includes(sym);
    const stubStock: StockCardItem = {
      ticker: sym,
      company_name: sym,
      market: isUs ? 'US' : 'IDX',
      sector: 'Market Benchmark',
      sub_industry: 'Equity',
      price: 0,
      change_24h_pct: 0,
      currency: isUs ? 'USD' : 'IDR',
      pe_ratio: null,
      peg_ratio: null,
      market_cap: '-',
      moat: '-',
      recommendation: 'HOLD_WATCH',
      congress_trades_count: 0,
      conglomerate: null,
      high_52w: null,
      low_52w: null,
    };
    openStockDetail(stubStock);
  }

  let cleanupWs: () => void = () => {};
  let isHermesModalOpen = false;
  let homeNewsDigests: any[] = [];
  let isHomeAdvisorLoading = true;

  // URL searchParams sync (Defaults to 'idx' - IHSG first when no param provided)
  $: if (browser) {
    const rawMarket = $page?.url?.searchParams?.get("market");
    const target: MarketType =
      (["home", "all", "idx", "us", "btc", "xau", "congress", "macro"].includes(rawMarket || "")
        ? (rawMarket as MarketType)
        : "idx");
    if (target !== $currentMarket) {
      setMarketFilter(target);
      prefetchMarketEndpoints(target);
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
    prefetchMarketEndpoints($currentMarket);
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
            class="flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-slate-900/80 text-slate-300 hover:text-white hover:bg-slate-800 transition-all cursor-pointer shadow-sm"
          >
            <ArrowsClockwise size={14} />
            <span class="hidden sm:inline">Refresh</span>
          </button>

        </div>
      </div>
    </div>

    <!-- 0. Dynamic Dual Marquee Ticker Strip (Sesi Bursa & Kurs Acuan WITA) -->
    <GlobalMarketTickerStrip />

    <!-- 1. Main Interactive Hero Live Chart with On-Demand Coordinates & Auto Context Filter (Omitted in Home & Macro modes) -->
    {#if $currentMarket !== 'macro' && $currentMarket !== 'home'}
      <MarketChartHero
        barometerItems={$barometerList}
        selectedTicker={$selectedBarometer}
      />
    {/if}

    {#if $currentMarket === 'home'}
      <!-- Multi-Asset Hermes AI Command Center (Above) + 6-Category News Classification (Below) -->
      <MacroAssetAdvisorSuite
        bind:digests={homeNewsDigests}
        bind:isLoading={isHomeAdvisorLoading}
        onSelectInstrument={handleAdvisorInstrument}
      />
      <CategorizedNewsSummarySection
        digests={homeNewsDigests}
        isLoading={isHomeAdvisorLoading}
      />
    {:else if $currentMarket === 'macro'}
      <!-- Dedicated Top Down Macro News & Global Condition Intelligence for Investors -->
      <TopDownMacroNewsSection />
    {:else if $currentMarket === 'all' || $currentMarket === 'xau'}
      <!-- Commodities Institutional News, Calendar & Council Suite -->
      <MacroNewsCouncilSuite isTopDownMacro={false} />
    {:else}
      <!-- 1.5 Dedicated Macro Intelligence Suite (IDX Macro for BEI, US Macro for Wall Street) -->
      {#if $currentMarket === 'idx'}
        <IHSGMacroSuite onOpenDetails={(stock) => openStockDetail(stock)} />
      {:else if $currentMarket === 'us'}
        <USMacroSuite onOpenDetails={(stock) => openStockDetail(stock)} />
      {/if}

      <!-- 2. Integrated Wide Search Bar (with Left Icon/Toggle for US Congress Trades) -->
      <div class="flex items-center gap-3 mb-6 w-full">
        {#if $currentMarket === 'us' || $currentMarket === 'congress'}
          <button
            type="button"
            on:click={() => setMarketFilter($currentMarket === 'congress' ? 'us' : 'congress')}
            class={`shrink-0 flex items-center gap-2 px-3.5 py-2.5 rounded-xl text-xs font-semibold whitespace-nowrap transition-all cursor-pointer ${
              $currentMarket === 'congress'
                ? "bg-[#E1242E] text-white shadow-sm shadow-[#E1242E]/20"
                : "bg-slate-900/80 text-slate-300 hover:text-white hover:bg-slate-800"
            }`}
            title="Filter US Congress Insider Trades"
          >
            <Scales size={16} />
            <span class="hidden sm:inline">US Congress Trades</span>
            <span class="text-[9px] px-1.5 py-0.5 rounded-full font-bold bg-black/30">STOCK Act</span>
          </button>
        {/if}
        <div class="flex-1 w-full">
          <StockSearchBar
            value={$searchQuery}
            onChange={(val) => setSearchTerm(val)}
          />
        </div>
      </div>

      <!-- 3. Multi-Asset Grid Feed with Zero-Lag SWR (Hidden in S&P 500 / US mode) -->
      {#if $currentMarket !== 'us'}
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
          onOpenTopDown={() => (isHermesModalOpen = true)}
        />
      {/if}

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

