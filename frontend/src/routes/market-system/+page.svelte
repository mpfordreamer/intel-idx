<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { browser } from '$app/environment';
  import { page } from '$app/stores';
  import { t, language } from '../../lib/i18n';
  import DashboardNavbar from '../../components/layout/DashboardNavbar.svelte';
  import Footer from '../../components/layout/Footer.svelte';
  import GlobalLayoutDrawer from '../../components/layout/GlobalLayoutDrawer.svelte';
  import MarketChartHero from '../../components/stocks/MarketChartHero.svelte';
  import MarketPerformanceTable from '../../components/stocks/MarketPerformanceTable.svelte';
  import MarketMoversPanels from '../../components/stocks/MarketMoversPanels.svelte';
  import GlobalMarketTickerStrip from '../../components/stocks/GlobalMarketTickerStrip.svelte';
  import StockSearchBar from '../../components/stocks/StockSearchBar.svelte';
  import StockCardGrid from '../../components/stocks/StockCardGrid.svelte';
  import StockDetailModal from '../../components/stocks/StockDetailModal.svelte';
  import HotNewsSection from '../../components/stocks/HotNewsSection.svelte';
  import MacroNewsCouncilSuite from '../../components/stocks/MacroNewsCouncilSuite.svelte';
  import TopDownMacroNewsSection from '../../components/stocks/TopDownMacroNewsSection.svelte';
  import MacroAssetAdvisorSuite from '../../components/stocks/MacroAssetAdvisorSuite.svelte';
  import IHSGMacroSuite from '../../components/stocks/IHSGMacroSuite.svelte';
  import BrokerAnalysisCtaCard from '../../components/stocks/BrokerAnalysisCtaCard.svelte';
  import USMacroSuite from '../../components/stocks/USMacroSuite.svelte';
  import SubAgentVerdictSection from '../../components/stocks/SubAgentVerdictSection.svelte';
  import FloatingTanyaAI from '../../components/common/FloatingTanyaAI.svelte';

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
    indicesOverview,
    forexOverview,
    moversByMarket,
    selectedOverviewInstrument,
    selectOverviewInstrument,
    ensureMarketPanels,
  } from '../../controllers/stockGridController';

  import { initMarketStream, marketTicks } from '../../controllers/marketStreamController';
  import type { MarketType, StockCardItem } from '../../models/stockGrid.types';
  import { Scales, ArrowsClockwise } from 'phosphor-svelte';
  import { triggerAdvisorRefresh } from '../../lib/stores/layoutPreferences';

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
      recommendation: 'HOLD WATCH',
      congress_trades_count: 0,
      conglomerate: null,
      high_52w: null,
      low_52w: null,
    };
    openStockDetail(stubStock);
  }

  let cleanupWs: () => void = () => {};
  let isMasterRefreshing = false;
  let panelsReady = false;
  $: if (panelsReady) void ensureMarketPanels($currentMarket);
  $: activeMovers = $currentMarket === 'us' ? $moversByMarket.us : $moversByMarket.idx;

  async function handleMasterRefresh(): Promise<void> {
    if (isMasterRefreshing) return;
    isMasterRefreshing = true;
    triggerAdvisorRefresh();
    try { await Promise.allSettled([fetchBarometer(), fetchStocks(), ensureMarketPanels($currentMarket, true)]); }
    finally { isMasterRefreshing = false; }
  }

  $: if (browser) {
    const rawMarket = $page?.url?.searchParams?.get("market");
    const target: MarketType =
      (["home", "all", "idx", "us", "btc", "xau", "congress", "macro"].includes(rawMarket || "")
        ? (rawMarket as MarketType)
        : "home");
    if (!rawMarket && typeof window !== "undefined") {
      const nextUrl = new URL(window.location.href);
      nextUrl.searchParams.set("market", "home");
      window.history.replaceState({}, "", nextUrl.toString());
    }
    if (target !== $currentMarket) {
      setMarketFilter(target);
      prefetchMarketEndpoints(target);
    }
  }

  onMount(() => {
    panelsReady = true;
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

<div class="min-h-screen bg-[#090D16] text-white flex flex-col tv-terminal">
  <!-- Dedicated Navbar for Market System -->
  <DashboardNavbar currentMarket={$currentMarket} />

  <main class="flex-1 max-w-[1400px] w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8">
    <!-- Page Header -->
    <div class="mb-6 sm:mb-8">
      <div class="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <h1 class="font-bold text-2xl sm:text-[28px] leading-8 text-white tracking-tight">
            {$t("stocks.title")}
          </h1>
        </div>
        <!-- Grid Settings + Refresh Action Buttons -->
        <div class="flex items-center gap-2 shrink-0 mt-1">
          <GlobalLayoutDrawer
            showAssetColumns={$currentMarket !== 'macro'}
            showNewsColumns={$currentMarket === 'home'}
          />

          <button
            type="button"
            on:click={handleMasterRefresh}
            disabled={isMasterRefreshing}
            aria-label={$language === 'en' ? 'Refresh Data' : 'Segarkan Data'}
            title={$language === 'en' ? 'Refresh Data' : 'Segarkan Data'}
            class="w-11 h-11 rounded flex items-center justify-center bg-slate-900/90 text-slate-300 hover:text-white hover:bg-slate-800 border border-white/10 transition-all cursor-pointer disabled:cursor-wait"
          >
            <ArrowsClockwise size={15} class={isMasterRefreshing ? 'animate-spin text-sky-400' : ''} />
          </button>
        </div>
      </div>
    </div>

    <!-- 0. Dynamic Dual Marquee Ticker Strip (Sesi Bursa & Kurs Acuan WITA) -->
    <GlobalMarketTickerStrip />

    <!-- 1. Main Interactive Hero Live Chart with On-Demand Coordinates & Auto Context Filter (Omitted in Home & Macro modes) -->
    {#if $currentMarket !== 'home' || $selectedOverviewInstrument?.market === 'forex'}
      <MarketChartHero
        barometerItems={$barometerList}
        selectedTicker={$selectedBarometer}
        instrument={$selectedOverviewInstrument}
      >
        <svelte:fragment slot="below-chart">
          {#if $currentMarket === 'btc' || $currentMarket === 'all' || $currentMarket === 'xau' || $currentMarket === 'macro'}
            <SubAgentVerdictSection
              market={$currentMarket}
              standalone={true}
              accentColor={$currentMarket === 'btc' ? 'amber' : 'emerald'}
            />
          {/if}
        </svelte:fragment>
      </MarketChartHero>
    {/if}

    {#if $currentMarket === 'idx' || $currentMarket === 'us'}
      <!-- Global index performance and stock movers temporarily hidden at the user's request.
      <MarketPerformanceTable variant="indices" rows={$indicesOverview.data?.rows ?? []}
        loading={$indicesOverview.loading} error={$indicesOverview.error}
        availability={$indicesOverview.data?.availability ?? null} coverage={$indicesOverview.data?.coverage ?? null}
        asOf={$indicesOverview.data?.as_of ?? null} focusSymbol={$currentMarket === 'idx' ? 'IHSG' : 'SPX'}
        onRetry={() => { void ensureMarketPanels($currentMarket, true, 'indices'); }} onSelectInstrument={selectOverviewInstrument} />
      <MarketMoversPanels data={activeMovers.data} market={$currentMarket === 'us' ? 'us' : 'idx'}
        loading={activeMovers.loading} error={activeMovers.error}
        onRetry={() => { void ensureMarketPanels($currentMarket, true, 'movers'); }} onSelectInstrument={selectOverviewInstrument} />
      -->
    {:else if $currentMarket === 'macro'}
      <!-- Forex display temporarily hidden at the user's request.
      <MarketPerformanceTable variant="forex" rows={$forexOverview.data?.rows ?? []}
        loading={$forexOverview.loading} error={$forexOverview.error}
        availability={$forexOverview.data?.availability ?? null} coverage={$forexOverview.data?.coverage ?? null}
        asOf={$forexOverview.data?.as_of ?? null}
        onRetry={() => { void ensureMarketPanels($currentMarket, true, 'forex'); }} onSelectInstrument={selectOverviewInstrument} />
      -->
    {/if}

    {#if $currentMarket === 'home'}
      <!-- Customizable Multi-Asset AI Advisor + 6-Category News Classification -->
      <MacroAssetAdvisorSuite
        barometerItems={$barometerList}
        onSelectInstrument={handleAdvisorInstrument}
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

      <!-- Search bar archived/hidden cleanly per user request
      <div class="flex items-center gap-3 mb-6 w-full">
        {#if $currentMarket === 'us' || $currentMarket === 'congress'}
          <button
            type="button"
            on:click={() => setMarketFilter($currentMarket === 'congress' ? 'us' : 'congress')}
            class={`shrink-0 flex items-center gap-2 px-3.5 py-2.5 rounded text-xs font-semibold whitespace-nowrap transition-all cursor-pointer ${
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
      -->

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
        />
        <!-- Archived until live IDX broker feed/credentials are connected
        {#if $currentMarket === 'idx'}
          <BrokerAnalysisCtaCard />
        {/if}
        -->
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

  <!-- Floating Tanya AI with Live Thinking Process -->
  <FloatingTanyaAI />

  <Footer />
</div>

