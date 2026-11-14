/**
 * stockGridController.ts — Controller Layer for Multi-Asset Stock Grid & Barometer (MVC Controller).
 * Orchestrates API communication, daily IndexedDB fundamentals caching, search debounce, and view state.
 */

import { writable, get } from 'svelte/store';
import { stockGridService } from '../services/stockGridService';
import { saveStockFundamentals } from '../models/clientCacheDB';
import type {
  StockCardItem,
  MarketBarometerItem,
  MarketType,
} from '../models/stockGrid.types';

export const currentMarket = writable<MarketType>('idx');
export const searchQuery = writable<string>('');
export const currentPage = writable<number>(1);

export const stocksList = writable<StockCardItem[]>([]);
export const totalStocksCount = writable<number>(0);
export const totalPagesCount = writable<number>(1);
export const isFetchingStocks = writable<boolean>(true);

export const barometerList = writable<MarketBarometerItem[]>([]);
export const selectedBarometer = writable<string>('IHSG');

export const activeDetailStock = writable<StockCardItem | null>(null);

let searchDebounceTimer: ReturnType<typeof setTimeout> | null = null;

export async function fetchBarometer(): Promise<void> {
  try {
    const items = await stockGridService.getMarketBarometer();
    barometerList.set(items);
    if (items.length > 0 && !get(selectedBarometer)) {
      selectedBarometer.set(items[0].ticker);
    }
  } catch (err) {
    console.error("Error fetching market barometer:", err);
  }
}

export async function fetchStocks(): Promise<void> {
  const market = get(currentMarket);
  const q = get(searchQuery);
  const page = get(currentPage);

  // 1. Stale-While-Revalidate (SWR): Baca cache lokal dari clientCacheDB terlebih dahulu agar kartu saham muncul seketika (0ms render)
  if (market === 'idx') {
    try {
      const cached = await stockGridService.getCachedStocks(market, page, q);
      if (cached && (cached.items?.length || cached.rows?.length)) {
        const cachedItems = cached.items || cached.rows || [];
        stocksList.set(cachedItems);
        totalStocksCount.set(cached.total_count ?? cached.total_items ?? cachedItems.length);
        totalPagesCount.set(cached.total_pages || Math.max(1, Math.ceil((cached.total_count || cachedItems.length) / 12)));
      }
    } catch (e) {
      console.debug("SWR IndexedDB cache read skipped:", e);
    }
  }

  // Set revalidating state
  isFetchingStocks.set(true);

  // 2. Ambil data segar dari backend, perbarui grid, dan simpan kembali ke clientCacheDB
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

    // Simpan kembali data segar ke clientCacheDB untuk siklus SWR berikutnya
    if (market === 'idx' && items.length > 0) {
      stockGridService.saveCachedStocks(market, page, q, res).catch(() => {});
    }

    // Sync individual fundamentals with 24h Daily Calendar Policy into IndexedDB
    for (const item of items) {
      if (item.ticker && item.pe_ratio !== undefined) {
        saveStockFundamentals(item.ticker, item);
      }
    }
  } catch (err) {
    console.error("Error loading stocks:", err);
    // Pertahankan data cache jika sebelumnya sudah terisi dari SWR
    if (get(stocksList).length === 0) {
      stocksList.set([]);
    }
  } finally {
    isFetchingStocks.set(false);
  }
}

export function setMarketFilter(market: MarketType): void {
  currentMarket.set(market);
  currentPage.set(1);

  // Synchronize chart barometer hero with active market tab
  if (market === 'idx') {
    selectedBarometer.set('IHSG');
  } else if (market === 'us') {
    selectedBarometer.set('SPX');
  } else if (market === 'btc') {
    selectedBarometer.set('BTC');
  } else if (market === 'xau' || market === 'all') {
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

