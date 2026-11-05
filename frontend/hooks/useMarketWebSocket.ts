// useMarketWebSocket.ts — Pure TypeScript / Svelte 5 Compatible WebSocket Hook & Bridge
// Zero React dependencies, Zero NodeJS namespaces, 100% Type-Safe Web Standard APIs

import type { CachedQuoteItem, AssetCategory } from '../src/models/clientCacheDB';
import { clientCacheDB, getAssetLiveQuote } from '../src/models/clientCacheDB';
import {
  isConnected,
  marketTicks,
  initMarketStream,
  hydrateFromIndexedDB,
} from '../src/controllers/marketStreamController';

export interface UseMarketWebSocketOptions {
  autoConnect?: boolean;
  assets?: string[];
  onTick?: (data: Record<string, CachedQuoteItem>) => void;
  onStatusChange?: (connected: boolean) => void;
}

export interface UseMarketWebSocketReturn {
  isConnected: typeof isConnected;
  marketTicks: typeof marketTicks;
  connect: () => () => void;
  hydrate: () => Promise<void>;
  getCachedAsset: (asset: AssetCategory) => Promise<CachedQuoteItem | null>;
}

/**
 * Pure TypeScript & Svelte reactive WebSocket hook for real-time market data streaming.
 * Replaces legacy React hook with zero React runtime dependencies.
 */
export function useMarketWebSocket(options: UseMarketWebSocketOptions = {}): UseMarketWebSocketReturn {
  const { autoConnect = true, assets = ["BTC", "IHSG", "SPX", "XAU"], onTick, onStatusChange } = options;

  let teardown: (() => void) | null = null;
  let unsubscribeTick: (() => void) | null = null;
  let unsubscribeStatus: (() => void) | null = null;

  if (typeof window !== 'undefined') {
    if (onTick) {
      unsubscribeTick = marketTicks.subscribe((ticks: Record<string, CachedQuoteItem>) => {
        if (ticks && Object.keys(ticks).length > 0) onTick(ticks);
      });
    }

    if (onStatusChange) {
      unsubscribeStatus = isConnected.subscribe((connected: boolean) => {
        onStatusChange(connected);
      });
    }

    if (autoConnect) {
      teardown = initMarketStream(assets);
    }
  }

  const connect = (): (() => void) => {
    teardown = initMarketStream(assets);
    return () => {
      if (teardown) teardown();
      if (unsubscribeTick) unsubscribeTick();
      if (unsubscribeStatus) unsubscribeStatus();
    };
  };

  const hydrate = async (): Promise<void> => {
    await hydrateFromIndexedDB();
  };

  const getCachedAsset = async (asset: AssetCategory): Promise<CachedQuoteItem | null> => {
    return await getAssetLiveQuote(asset);
  };

  return {
    isConnected,
    marketTicks,
    connect,
    hydrate,
    getCachedAsset,
  };
}

export { isConnected, marketTicks, initMarketStream, hydrateFromIndexedDB, clientCacheDB };
export default useMarketWebSocket;
