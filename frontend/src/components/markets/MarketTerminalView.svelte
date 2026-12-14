<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { browser } from '$app/environment';
  import { goto } from '$app/navigation';
  import { t, language } from '../../lib/i18n';
  import DashboardNavbar from '../layout/DashboardNavbar.svelte';
  import Footer from '../layout/Footer.svelte';
  import GlobalLayoutDrawer from '../layout/GlobalLayoutDrawer.svelte';
  import MarketChartHero from '../stocks/MarketChartHero.svelte';
  import MarketPerformanceTable from '../stocks/MarketPerformanceTable.svelte';
  import MarketMoversPanels from '../stocks/MarketMoversPanels.svelte';
  import GlobalMarketTickerStrip from '../stocks/GlobalMarketTickerStrip.svelte';
  import StockCardGrid from '../stocks/StockCardGrid.svelte';
  import StockDetailModal from '../stocks/StockDetailModal.svelte';
  import HotNewsSection from '../stocks/HotNewsSection.svelte';
  import MacroNewsCouncilSuite from '../stocks/MacroNewsCouncilSuite.svelte';
  import TopDownMacroNewsSection from '../stocks/TopDownMacroNewsSection.svelte';
  import MacroAssetAdvisorSuite from '../stocks/MacroAssetAdvisorSuite.svelte';
  import IHSGMacroSuite from '../stocks/IHSGMacroSuite.svelte';
  import USMacroSuite from '../stocks/USMacroSuite.svelte';
  import SubAgentVerdictSection from '../stocks/SubAgentVerdictSection.svelte';
  import FloatingTanyaAI from '../common/FloatingTanyaAI.svelte';

  import {
    currentMarket,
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
    setGridPage,
    openStockDetail,
    closeStockDetail,
    indicesOverview,
    forexOverview,
    moversByMarket,
    selectedOverviewInstrument,
    selectOverviewInstrument,
    ensureMarketPanels,
    invalidateAndRefreshMarketPanels,
  } from '../../controllers/stockGridController';

  import { initMarketStream, marketTicks } from '../../controllers/marketStreamController';
  import type { MarketType, StockCardItem } from '../../models/stockGrid.types';
  import { MARKET_ROUTE_BY_TYPE } from '../../utils/marketRoutes';
  import { ArrowsClockwise } from 'phosphor-svelte';
  import { triggerAdvisorRefresh } from '../../lib/stores/layoutPreferences';

  export let initialMarket: MarketType = 'home';

  function handleAdvisorInstrument(inst: string): void {
    const sym = (inst || '').toUpperCase().trim();
    if (sym === 'IHSG') {
      void goto(MARKET_ROUTE_BY_TYPE.idx);
      return;
    }
    if (sym === 'SPX' || sym === 'IXIC') {
      selectedBarometer.set(sym);
      void goto(MARKET_ROUTE_BY_TYPE.us);
      return;
    }
    if (sym === 'BTC') {
      void goto(MARKET_ROUTE_BY_TYPE.btc);
      return;
    }
    if (['XAU', 'BRENT', 'COPPER', 'NICKEL', 'CPO', 'SILVER'].includes(sym)) {
      selectedBarometer.set(sym === 'SILVER' ? 'XAU' : sym);
      void goto(MARKET_ROUTE_BY_TYPE.all);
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
  let appliedMarket: MarketType | null = null;

  $: if (browser && initialMarket !== appliedMarket) {
    appliedMarket = initialMarket;
    setMarketFilter(initialMarket);
    prefetchMarketEndpoints(initialMarket);
  }

  $: if (panelsReady) void ensureMarketPanels($currentMarket);
  $: activeMovers = $currentMarket === 'us'
    ? $moversByMarket.us
    : $currentMarket === 'all'
      ? $moversByMarket.all
      : $currentMarket === 'macro'
        ? $moversByMarket.macro
        : $moversByMarket.idx;

  async function handleMasterRefresh(): Promise<void> {
    if (isMasterRefreshing) return;
    isMasterRefreshing = true;
    triggerAdvisorRefresh();
    try {
      await Promise.allSettled([
        fetchBarometer(),
        fetchStocks(),
        invalidateAndRefreshMarketPanels($currentMarket),
      ]);
    }
    finally { isMasterRefreshing = false; }
  }

  onMount(() => {
    appliedMarket = initialMarket;
    setMarketFilter(initialMarket);
    panelsReady = true;
    cleanupWs = initMarketStream([
      'BTC', 'IHSG', 'SPX', 'XAU', 'CPO',
      'NVDA', 'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA', 'META',
      'BBCA', 'BREN', 'BMRI', 'BBRI',
    ]);
    fetchBarometer();
    fetchStocks();
    prefetchMarketEndpoints(initialMarket);
  });

  onDestroy(() => {
    cleanupWs();
  });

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
  <DashboardNavbar currentMarket={$currentMarket} />

  <main class="flex-1 max-w-[1400px] w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8">
    <div class="mb-6 sm:mb-8">
      <div class="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <h1 class="font-bold text-2xl sm:text-[28px] leading-8 text-white tracking-tight">
            {$t('stocks.title')}
          </h1>
        </div>
        <div class="flex items-center gap-2 shrink-0 mt-1">
          <GlobalLayoutDrawer
            buttonClass="w-11 h-11"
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

    <GlobalMarketTickerStrip />

    {#if $currentMarket !== 'home' || $selectedOverviewInstrument !== null}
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

    {#if $currentMarket === 'home'}
      <MacroAssetAdvisorSuite
        barometerItems={$barometerList}
        onSelectInstrument={handleAdvisorInstrument}
      >
        <div slot="before-news">
          <MarketPerformanceTable
            variant="indices"
            rows={$indicesOverview.data?.rows ?? []}
            loading={$indicesOverview.loading}
            error={$indicesOverview.error}
            availability={$indicesOverview.data?.availability ?? null}
            coverage={$indicesOverview.data?.coverage ?? null}
            asOf={$indicesOverview.data?.as_of ?? null}
            onRetry={() => { void ensureMarketPanels('home', true, 'indices'); }}
            onSelectInstrument={selectOverviewInstrument}
          />
        </div>
      </MacroAssetAdvisorSuite>
    {:else if $currentMarket === 'macro'}
      <div class="space-y-8 mb-8">
        <MarketPerformanceTable
          variant="indices"
          rows={$indicesOverview.data?.rows ?? []}
          loading={$indicesOverview.loading}
          error={$indicesOverview.error}
          availability={$indicesOverview.data?.availability ?? null}
          coverage={$indicesOverview.data?.coverage ?? null}
          asOf={$indicesOverview.data?.as_of ?? null}
          onRetry={() => { void ensureMarketPanels('macro', true, 'indices'); }}
          onSelectInstrument={selectOverviewInstrument}
        />
        <MarketPerformanceTable
          variant="forex"
          rows={$forexOverview.data?.rows ?? []}
          loading={$forexOverview.loading}
          error={$forexOverview.error}
          availability={$forexOverview.data?.availability ?? null}
          coverage={$forexOverview.data?.coverage ?? null}
          asOf={$forexOverview.data?.as_of ?? null}
          onRetry={() => { void ensureMarketPanels('macro', true, 'forex'); }}
          onSelectInstrument={selectOverviewInstrument}
        />
        <MarketMoversPanels
          data={activeMovers.data}
          market="macro"
          loading={activeMovers.loading}
          error={activeMovers.error}
          onRetry={() => { void ensureMarketPanels('macro', true, 'forex'); }}
          onSelectInstrument={selectOverviewInstrument}
        />
      </div>
      <TopDownMacroNewsSection />
    {:else if $currentMarket === 'all' || $currentMarket === 'xau'}
      {#if $currentMarket === 'all'}
        <div class="mb-8">
          <MarketMoversPanels
            data={activeMovers.data}
            market="all"
            loading={activeMovers.loading}
            error={activeMovers.error}
            onRetry={() => { void ensureMarketPanels('all', true, 'movers'); }}
            onSelectInstrument={(inst) => {
              selectedOverviewInstrument.set(null);
              selectedBarometer.set(inst.symbol);
            }}
          />
        </div>
      {/if}
      <MacroNewsCouncilSuite isTopDownMacro={false} />
    {:else}
      {#if $currentMarket === 'idx'}
        <IHSGMacroSuite onOpenDetails={(stock) => openStockDetail(stock)} />
        <div class="mb-8">
          <MarketMoversPanels
            data={activeMovers.data}
            market="idx"
            loading={activeMovers.loading}
            error={activeMovers.error}
            onRetry={() => { void ensureMarketPanels('idx', true, 'movers'); }}
            onSelectInstrument={selectOverviewInstrument}
          />
        </div>
      {:else if $currentMarket === 'us'}
        <USMacroSuite onOpenDetails={(stock) => openStockDetail(stock)} />
        <div class="mb-8">
          <MarketMoversPanels
            data={activeMovers.data}
            market="us"
            loading={activeMovers.loading}
            error={activeMovers.error}
            onRetry={() => { void ensureMarketPanels('us', true, 'movers'); }}
            onSelectInstrument={selectOverviewInstrument}
          />
        </div>
      {/if}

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
      {/if}

      <HotNewsSection currentMarket={$currentMarket} />
    {/if}
  </main>

  <StockDetailModal
    stock={$activeDetailStock}
    onClose={() => closeStockDetail()}
  />

  <FloatingTanyaAI />

  <Footer />
</div>
