/**
 * stockGridController.ts — Controller Layer for Multi-Asset Stock Grid & Barometer (MVC Controller).
 * Orchestrates API communication, daily IndexedDB fundamentals caching, search debounce, and view state.
 */

import { writable, derived, get, type Writable } from 'svelte/store';
import { stockGridService } from '../services/stockGridService';
import { apiFetchSWR, getSyncCache, setSyncCache } from '../services/apiClient';
import { saveStockFundamentals, clientCacheDB } from '../models/clientCacheDB';
import { shouldPersistMarketPanel } from '../utils/marketPanels';
import type {
  StockCardItem,
  MarketBarometerItem,
  MarketType,
  ChartInstrumentDescriptor,
  IndexOverviewResponse,
  ForexOverviewResponse,
  ForexPerformanceRow,
  MarketMoverRow,
  StockMoversResponse,
  MarketOverviewEnvelope,
  MarketPanelState,
} from '../models/stockGrid.types';

export const currentMarket = writable<MarketType>('home');
export const searchQuery = writable<string>('');
export const currentPage = writable<number>(1);

export const stocksList = writable<StockCardItem[]>([]);
export const totalStocksCount = writable<number>(0);
export const totalPagesCount = writable<number>(1);
export const isFetchingStocks = writable<boolean>(true);

export const barometerList = writable<MarketBarometerItem[]>([]);
export const selectedBarometer = writable<string>('IHSG');

export const activeDetailStock = writable<StockCardItem | null>(null);
export const selectedOverviewInstrument = writable<ChartInstrumentDescriptor | null>(null);
const emptyPanel = <T>(): MarketPanelState<T> => ({ data: null, loading: false, error: null });
export const indicesOverview = writable(emptyPanel<IndexOverviewResponse>());
export const forexOverview = writable(emptyPanel<ForexOverviewResponse>());
const idxMovers = writable(emptyPanel<StockMoversResponse>());
const usMovers = writable(emptyPanel<StockMoversResponse>());
const allMovers = writable(emptyPanel<StockMoversResponse>());
const forexMovers = derived(forexOverview, ($forex): MarketPanelState<StockMoversResponse> => {
  const resp = $forex.data;
  if (!resp) return { data: null, loading: $forex.loading, error: $forex.error };
  const eligible = resp.rows.filter(
    (r) => r.price != null && Number.isFinite(r.price) && r.returns.d1 != null && Number.isFinite(r.returns.d1),
  );
  const toMover = (r: ForexPerformanceRow): MarketMoverRow => ({
    symbol: r.symbol,
    name: r.name,
    market: 'macro',
    exchange: 'FX',
    currency: r.quote_currency || r.currency,
    precision: r.precision,
    price: r.price as number,
    change_pct: r.returns.d1 as number,
    volume: null,
    sparkline: r.sparkline,
    timezone: r.timezone,
    source: r.source,
    as_of: r.as_of,
    history_as_of: r.history_as_of,
    availability: r.availability,
    session_status: r.session_status,
    reason: r.reason,
  });
  const gainers = eligible
    .filter((r) => (r.returns.d1 as number) > 0)
    .sort((a, b) => (b.returns.d1 as number) - (a.returns.d1 as number))
    .map(toMover);
  const losers = eligible
    .filter((r) => (r.returns.d1 as number) < 0)
    .sort((a, b) => (a.returns.d1 as number) - (b.returns.d1 as number))
    .map(toMover);
  return {
    data: {
      market: 'macro',
      source: resp.source,
      fetched_at: resp.fetched_at,
      as_of: resp.as_of,
      availability: resp.availability,
      error: resp.error,
      coverage: resp.coverage,
      gainers,
      losers,
    },
    loading: $forex.loading,
    error: $forex.error,
  };
});
export const moversByMarket = derived([idxMovers, usMovers, allMovers, forexMovers], ([idx, us, all, macro]) => ({ idx, us, all, macro }));
const panelRequests = new Map<string, Promise<void>>();
const panelRequestIds = new Map<string, number>();
const panelLoadedAt = new Map<string, number>();

const PANEL_CACHE_MAX_AGE_MS = 24 * 60 * 60 * 1000;

function loadPanel<T extends MarketOverviewEnvelope>(
  key: string,
  store: Writable<MarketPanelState<T>>,
  endpoint: string,
  fetcher: (onCached: (cached: T) => void) => Promise<T>,
  force: boolean,
): Promise<void> {
  const pending = panelRequests.get(key);
  if (pending) return pending;

  let current = get(store);
  if (!force && !shouldPersistMarketPanel(current.data)) {
    const l1Cached = getSyncCache<T>(endpoint, PANEL_CACHE_MAX_AGE_MS);
    if (shouldPersistMarketPanel(l1Cached)) {
      store.set({ data: l1Cached, loading: false, error: null });
      current = get(store);
    }
  }

  const ttl = current.data?.availability === 'available' ? 300_000 : 30_000;
  if (!force && shouldPersistMarketPanel(current.data) && Date.now() - (panelLoadedAt.get(key) || 0) < ttl) {
    return Promise.resolve();
  }

  const id = (panelRequestIds.get(key) || 0) + 1;
  panelRequestIds.set(key, id);
  const hasWarmData = Boolean(current.data && shouldPersistMarketPanel(current.data));
  store.set({ ...current, loading: force || !hasWarmData, error: null });

  if (!force && !hasWarmData) {
    void clientCacheDB.getNavbarCategoryCache<T>('news', endpoint).then((idbHit) => {
      if (panelRequestIds.get(key) !== id) return;
      if (!get(store).data && idbHit && !idbHit.isExpired && shouldPersistMarketPanel(idbHit.data)) {
        setSyncCache(endpoint, idbHit.data);
        store.set({ data: idbHit.data, loading: false, error: null });
      }
    }).catch(() => {});
  }

  const request = fetcher((cached) => {
    if (panelRequestIds.get(key) !== id) return;
    if (!get(store).data && shouldPersistMarketPanel(cached)) {
      store.set({ data: cached, loading: false, error: null });
    }
  }).then(data => {
    if (panelRequestIds.get(key) !== id) return;
    const prev = get(store).data;
    if (!shouldPersistMarketPanel(data) && prev && shouldPersistMarketPanel(prev)) {
      store.set({ data: { ...prev, availability: 'stale' }, loading: false, error: null });
      return;
    }
    store.set({ data, loading: false, error: null });
    panelLoadedAt.set(key, Date.now());
  }).catch((error: unknown) => {
    if (panelRequestIds.get(key) !== id) return;
    const previous = get(store).data;
    const message = error instanceof Error ? error.message : 'Market source request failed.';
    store.set({
      data: previous ? { ...previous, availability: 'stale' } : null,
      loading: false,
      error: previous ? null : message,
    });
  }).finally(() => {
    if (panelRequestIds.get(key) === id) panelRequests.delete(key);
  });
  panelRequests.set(key, request);
  return request;
}

export async function ensureMarketPanels(market: MarketType, force = false, panel?: 'indices' | 'movers' | 'forex'): Promise<void> {
  if (typeof window === 'undefined') return;
  if (market === 'home') {
    if (!panel || panel === 'indices') {
      await loadPanel(
        'indices',
        indicesOverview,
        '/api/v1/macro/indices',
        (onCached) => stockGridService.getIndicesOverview(force, onCached),
        force,
      );
    }
  } else if (market === 'idx' || market === 'us') {
    if (!panel || panel === 'movers') {
      await loadPanel(
        `movers:${market}`,
        market === 'idx' ? idxMovers : usMovers,
        `/api/v1/${market}/stocks/movers`,
        (onCached) => stockGridService.getMarketMovers(market, force, onCached),
        force,
      );
    }
  } else if (market === 'all' && (!panel || panel === 'movers')) {
    await loadPanel(
      'movers:all',
      allMovers,
      '/api/v1/macro/commodities/movers',
      (onCached) => stockGridService.getMarketMovers('all', force, onCached),
      force,
    );
  } else if (market === 'macro') {
    const requests: Promise<void>[] = [];
    if (!panel || panel === 'indices') {
      requests.push(
        loadPanel(
          'indices',
          indicesOverview,
          '/api/v1/macro/indices',
          (onCached) => stockGridService.getIndicesOverview(force, onCached),
          force,
        ),
      );
    }
    if (!panel || panel === 'forex') {
      requests.push(
        loadPanel(
          'forex',
          forexOverview,
          '/api/v1/macro/forex',
          (onCached) => stockGridService.getForexOverview(force, onCached),
          force,
        ),
      );
    }
    await Promise.all(requests);
  }
}

export async function invalidateAndRefreshMarketPanels(activeMarket: MarketType): Promise<void> {
  panelLoadedAt.clear();
  await ensureMarketPanels(activeMarket, true);
}

export function selectOverviewInstrument(instrument: ChartInstrumentDescriptor): void {
  selectedOverviewInstrument.set(instrument);
  selectedBarometer.set(instrument.symbol);
}

let searchDebounceTimer: ReturnType<typeof setTimeout> | null = null;

export async function fetchBarometer(): Promise<void> {
  const cached = getSyncCache<MarketBarometerItem[]>('/api/v1/macro/barometer');
  if (cached && cached.length > 0 && get(barometerList).length === 0) {
    barometerList.set(cached);
    if (!get(selectedBarometer)) {
      selectedBarometer.set(cached[0].ticker);
    }
  }

  try {
    const items = await stockGridService.getMarketBarometer();
    barometerList.set(items);
    if (items.length > 0) {
      setSyncCache('/api/v1/macro/barometer', items);
      if (!get(selectedBarometer)) {
        selectedBarometer.set(items[0].ticker);
      }
    }
  } catch (err) {
    console.error("Error fetching market barometer:", err);
  }
}

export async function fetchStocks(): Promise<void> {
  const market = get(currentMarket);
  const q = get(searchQuery);
  const page = get(currentPage);
  const syncKey = `/api/v1/macro/stocks/browse?market=${market}&page=${page}&q=${encodeURIComponent(q.trim())}`;
  let hasWarmCache = false;

  // Synchronous L1 cache read renders cards at 0ms before async IndexedDB or network
  const syncCached = getSyncCache<any>(syncKey);
  if (syncCached && (syncCached.items?.length || syncCached.rows?.length)) {
    const syncItems = syncCached.items || syncCached.rows || [];
    stocksList.set(syncItems);
    totalStocksCount.set(syncCached.total_count ?? syncCached.total_items ?? syncItems.length);
    totalPagesCount.set(syncCached.total_pages || Math.max(1, Math.ceil((syncCached.total_count || syncItems.length) / 12)));
    hasWarmCache = true;
    isFetchingStocks.set(false);
  }

  try {
    const cached = await stockGridService.getCachedStocks(market, page, q);
    if (cached && (cached.items?.length || cached.rows?.length)) {
      const cachedItems = cached.items || cached.rows || [];
      stocksList.set(cachedItems);
      totalStocksCount.set(cached.total_count ?? cached.total_items ?? cachedItems.length);
      totalPagesCount.set(cached.total_pages || Math.max(1, Math.ceil((cached.total_count || cachedItems.length) / 12)));
      setSyncCache(syncKey, cached);
      hasWarmCache = true;
      isFetchingStocks.set(false);
    }
  } catch (e) {
    console.debug("SWR IndexedDB cache read skipped:", e);
  }

  if (!hasWarmCache) {
    isFetchingStocks.set(true);
  }

  try {
    const res = await stockGridService.browseStocks({
      market,
      q,
      page,
      limit: 12,
    });

    const items = res.items || res.rows || [];
    stocksList.set(items);
    totalStocksCount.set(res.total_count ?? res.total_items ?? items.length);
    totalPagesCount.set(res.total_pages || Math.max(1, Math.ceil((res.total_count || items.length) / 12)));

    if (items.length > 0) {
      setSyncCache(syncKey, res);
      stockGridService.saveCachedStocks(market, page, q, res).catch(() => {});
    }

    for (const item of items) {
      if (item.ticker && item.pe_ratio !== undefined) {
        saveStockFundamentals(item.ticker, item);
      }
    }
  } catch (err) {
    console.error("Error loading stocks:", err);
    if (get(stocksList).length === 0) {
      stocksList.set([]);
    }
  } finally {
    isFetchingStocks.set(false);
  }
}

const PREFETCH_MAX_AGE_MS = 24 * 60 * 60 * 1000;
const PREFETCH_MIN_REVALIDATE_MS = 60 * 1000;

/**
 * Warms dynamic endpoints for the active and adjacent markets in background
 * so switching tabs or visiting child sections renders immediately from L1 SWR cache.
 */
export function prefetchMarketEndpoints(activeMarket: MarketType): void {
  if (typeof window === "undefined") return;

  const homeCoreEndpoints = [
    "/api/v1/macro/advisor",
    "/api/v1/news/feed?market=macro&limit=25",
    "/api/v1/news/feed?market=xau&limit=15",
  ];

  const tabEndpoints =
    activeMarket === "home"
      ? [
          ...homeCoreEndpoints,
          "/api/v1/macro/indices",
          "/api/v1/macro/forex",
          "/api/v1/idx/stocks/movers",
          "/api/v1/us/stocks/movers",
          "/api/v1/macro/commodities/movers",
          "/api/v1/idx/macro-subagent",
          "/api/v1/us/macro-subagent",
          "/api/v1/idx/news?limit=20",
          "/api/v1/us/news",
          "/api/v1/crypto/btc/news",
        ]
      : activeMarket === "idx"
      ? [
          "/api/v1/idx/stocks/movers",
          "/api/v1/idx/macro-subagent",
          "/api/v1/idx/commodity-proxies",
          "/api/v1/idx/news?limit=20",
          "/api/v1/us/macro-subagent",
          ...homeCoreEndpoints,
        ]
      : activeMarket === "us"
      ? [
          "/api/v1/us/stocks/movers",
          "/api/v1/us/macro-subagent",
          "/api/v1/us/news",
          "/api/v1/idx/macro-subagent",
          ...homeCoreEndpoints,
        ]
      : activeMarket === "macro"
      ? [
          "/api/v1/macro/indices",
          "/api/v1/macro/forex",
          "/api/v1/news/ai-decision",
          "/api/v1/macro/commodities/charts?timeframe=1D",
          ...homeCoreEndpoints,
        ]
      : [
          "/api/v1/macro/commodities/movers",
          "/api/v1/idx/macro-subagent",
          ...homeCoreEndpoints,
        ];

  const uniqueEndpoints = Array.from(new Set(tabEndpoints));
  for (const ep of uniqueEndpoints) {
    const isOverviewEp = ep.endsWith('/indices') || ep.endsWith('/forex') || ep.endsWith('/movers');
    void (
      isOverviewEp && ep === '/api/v1/macro/indices'
        ? stockGridService.getIndicesOverview(false)
        : apiFetchSWR(ep, {
            maxAgeMs: PREFETCH_MAX_AGE_MS,
            minRevalidateIntervalMs: PREFETCH_MIN_REVALIDATE_MS,
          }).then((res) => {
            if (isOverviewEp && shouldPersistMarketPanel(res)) {
              void clientCacheDB.saveNavbarCategoryCache('news', ep, res, PREFETCH_MAX_AGE_MS);
            }
          })
    ).catch(() => {});
  }
}

export function setMarketFilter(market: MarketType): void {
  selectedOverviewInstrument.set(null);
  currentMarket.set(market);
  currentPage.set(1);

  // Synchronize chart barometer hero with active market tab
  if (market === 'idx') {
    selectedBarometer.set('IHSG');
  } else if (market === 'us') {
    selectedBarometer.set('SPX');
  } else if (market === 'btc') {
    selectedBarometer.set('BTC');
  } else if (market === 'all') {
    selectedBarometer.set('XAU');
  } else if (market === 'macro') {
    selectedBarometer.set('USD/IDR');
  } else if (market === 'xau') {
    selectedBarometer.set('XAU');
  }

  fetchStocks();
}

export function setSearchTerm(query: string): void {
  searchQuery.set(query);
  if (searchDebounceTimer) clearTimeout(searchDebounceTimer);
  searchDebounceTimer = setTimeout(() => {
    currentPage.set(1);
    fetchStocks();
  }, 350);
}

export function setGridPage(page: number): void {
  currentPage.set(page);
  fetchStocks();
}

export function selectBarometerTicker(ticker: string): void {
  selectedOverviewInstrument.set(null);
  const clean = ticker.toUpperCase();
  selectedBarometer.set(clean);

  // Automatically filter the stock grid below to related assets
  let targetMarket: MarketType = 'all';
  if (clean === 'XAU') {
    targetMarket = 'all';
  } else if (clean === 'IHSG') {
    targetMarket = 'idx';
  } else if (clean === 'SPX') {
    targetMarket = 'us';
  } else if (clean === 'BTC') {
    targetMarket = 'btc';
  }

  if (targetMarket !== get(currentMarket)) {
    currentMarket.set(targetMarket);
    currentPage.set(1);
    fetchStocks();
  }
}

export function openStockDetail(stock: StockCardItem): void {
  activeDetailStock.set(stock);
}

export function closeStockDetail(): void {
  activeDetailStock.set(null);
}

