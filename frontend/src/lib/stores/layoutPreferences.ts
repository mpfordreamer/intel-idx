import { browser } from '$app/environment';
import { writable } from 'svelte/store';

export type GridColumnCount = 1 | 2 | 3;

export interface LayoutPreferences {
  assetColumns: GridColumnCount;
  newsColumns: GridColumnCount;
  compact: boolean;
}

const STORAGE_KEY = 'app_grid_prefs_v1';

export const DEFAULT_LAYOUT_PREFS: LayoutPreferences = {
  assetColumns: 3,
  newsColumns: 2,
  compact: false
};

function sanitizeColumns(val: unknown, fallback: GridColumnCount): GridColumnCount {
  return val === 1 || val === 2 || val === 3 ? val : fallback;
}

function loadInitialPrefs(): LayoutPreferences {
  if (!browser) return { ...DEFAULT_LAYOUT_PREFS };
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return { ...DEFAULT_LAYOUT_PREFS };
    const parsed = JSON.parse(raw);
    return {
      assetColumns: sanitizeColumns(parsed?.assetColumns, DEFAULT_LAYOUT_PREFS.assetColumns),
      newsColumns: sanitizeColumns(parsed?.newsColumns, DEFAULT_LAYOUT_PREFS.newsColumns),
      compact: Boolean(parsed?.compact)
    };
  } catch {
    return { ...DEFAULT_LAYOUT_PREFS };
  }
}

function persistPrefs(prefs: LayoutPreferences): void {
  if (!browser) return;
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs));
  } catch {
    // Ignore storage quota errors cleanly
  }
}

function createLayoutPrefsStore() {
  const { subscribe, update, set } = writable<LayoutPreferences>(loadInitialPrefs());

  return {
    subscribe,
    setAssetColumns(cols: GridColumnCount) {
      update((prev) => {
        const next: LayoutPreferences = { ...prev, assetColumns: cols };
        persistPrefs(next);
        return next;
      });
    },
    setNewsColumns(cols: GridColumnCount) {
      update((prev) => {
        const next: LayoutPreferences = { ...prev, newsColumns: cols };
        persistPrefs(next);
        return next;
      });
    },
    toggleCompact() {
      update((prev) => {
        const next: LayoutPreferences = { ...prev, compact: !prev.compact };
        persistPrefs(next);
        return next;
      });
    },
    reset() {
      const next = { ...DEFAULT_LAYOUT_PREFS };
      persistPrefs(next);
      set(next);
    }
  };
}

export const layoutPrefs = createLayoutPrefsStore();
export const showLayoutDrawer = writable<boolean>(false);
export const advisorRefreshTick = writable<number>(0);

export function triggerAdvisorRefresh(): void {
  advisorRefreshTick.update((n) => n + 1);
}
