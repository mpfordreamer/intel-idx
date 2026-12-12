/**
 * stockGridController.ts — Controller Layer for Multi-Asset Stock Grid & Barometer (MVC Controller).
 * Orchestrates API communication, daily IndexedDB fundamentals caching, search debounce, and view state.
 */

import { writable, derived, get, type Writable } from 'svelte/store';
import { stockGridService } from '../services/stockGridService';
import { apiFetchSWR, getSyncCache, setSyncCache } from '../services/apiClient';
import { saveStockFundamentals } from '../models/clientCacheDB';
import type {
  StockCardItem,
  MarketBarometerItem,
  MarketType,
  ChartInstrumentDescriptor,
  IndexOverviewResponse,
  ForexOverviewResponse,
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
export const moversByMarket = derived([idxMovers, usMovers], ([idx, us]) => ({ idx, us }));
const panelRequests = new Map<string, Promise<void>>();
const panelRequestIds = new Map<string, number>();
const panelLoadedAt = new Map<string, number>();

function loadPanel<T extends MarketOverviewEnvelope>(
  key: string, store: Writable<MarketPanelState<T>>, fetcher: () => Promise<T>, force: boolean,
): Promise<void> {
  const pending = panelRequests.get(key);
  if (pending) return pending;
  const current = get(store);
  const ttl = current.data?.availability === 'available' ? 300_000 : 30_000;
  if (!force && current.data && Date.now() - (panelLoadedAt.get(key) || 0) < ttl) return Promise.resolve();
  const id = (panelRequestIds.get(key) || 0) + 1;
  panelRequestIds.set(key, id);
  store.set({ ...current, loading: true, error: null });
  const request = fetcher().then(data => {
    if (panelRequestIds.get(key) !== id) return;
    store.set({ data, loading: false, error: null });
    panelLoadedAt.set(key, Date.now());
  }).catch((error: unknown) => {
    if (panelRequestIds.get(key) !== id) return;
    const previous = get(store).data;
    const message = error instanceof Error ? error.message : 'Market source request failed.';
    store.set({ data: previous ? { ...previous, availability: 'stale' } : null, loading: false, error: message });
  }).finally(() => {
    if (panelRequestIds.get(key) === id) panelRequests.delete(key);
  });
  panelRequests.set(key, request);
  return request;
}

export async function ensureMarketPanels(market: MarketType, force = false, panel?: 'indices' | 'movers' | 'forex'): Promise<void> {
  if (typeof window === 'undefined') return;
  if (market === 'idx' || market === 'us') {
    const requests: Promise<void>[] = [];
    if (!panel || panel === 'indices') requests.push(loadPanel('indices', indicesOverview, () => stockGridService.getIndicesOverview(market, force), force));
    if (!panel || panel === 'movers') requests.push(loadPanel(`movers:${market}`, market === 'idx' ? idxMovers : usMovers, () => stockGridService.getMarketMovers(market, force), force));
    await Promise.all(requests);
  } else if (market === 'macro' && (!panel || panel === 'forex')) {
    await loadPanel('forex', forexOverview, () => stockGridService.getForexOverview(force), force);
  }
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
          "/api/v1/idx/macro-subagent",
          "/api/v1/us/macro-subagent",
          "/api/v1/idx/news?limit=20",
          "/api/v1/us/news",
          "/api/v1/crypto/btc/news",
        ]
      : activeMarket === "idx"
      ? [
          "/api/v1/idx/macro-subagent",
          "/api/v1/idx/commodity-proxies",
          "/api/v1/idx/news?limit=20",
          "/api/v1/us/macro-subagent",
          ...homeCoreEndpoints,
        ]
      : activeMarket === "us"
      ? [
          "/api/v1/us/macro-subagent",
          "/api/v1/us/news",
          "/api/v1/idx/macro-subagent",
          ...homeCoreEndpoints,
        ]
      : activeMarket === "macro"
      ? [
          "/api/v1/news/ai-decision",
          "/api/v1/macro/commodities/charts?timeframe=1D",
          ...homeCoreEndpoints,
        ]
      : [
          "/api/v1/idx/macro-subagent",
          ...homeCoreEndpoints,
        ];

  const uniqueEndpoints = Array.from(new Set(tabEndpoints));
  for (const ep of uniqueEndpoints) {
    apiFetchSWR(ep, {
      maxAgeMs: PREFETCH_MAX_AGE_MS,
      minRevalidateIntervalMs: PREFETCH_MIN_REVALIDATE_MS,
    }).catch(() => {});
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

