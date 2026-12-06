<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { t, language } from '../../lib/i18n';
  import { formatCleanLabel, getFearGreedBadgeClass, formatFearGreedText } from '../../lib/utils/format';
  import { stockGridService } from '../../services/stockGridService';
  import { advisorRefreshTick } from '../../lib/stores/layoutPreferences';
  import { clientCacheDB } from '../../models/clientCacheDB';
  import type { CommodityChartItem } from '../../models/stockGrid.types';
  import { TrendUp, TrendDown, Flame, Coins } from 'phosphor-svelte';

  export let selectedTimeframe: string = '1D';

  let commodities: CommodityChartItem[] = [];
  let isLoading: boolean = true;
  let lastLoadedTf: string = '';
  let syncInterval: ReturnType<typeof setInterval> | null = null;
  const inFlightFetches = new Map<string, Promise<void>>();
  const CLIENT_SYNC_TTL_MS = 5 * 60 * 1000;

  function isCommoditiesListHealthy(list: any): boolean {
    if (!Array.isArray(list) || list.length < 10) return false;
    const validCount = list.filter((c: any) => c && typeof c.price === 'number' && c.price > 0).length;
    return validCount >= 10;
  }

  async function loadCommodities(tf: string, forceNetwork: boolean = false) {
    const upperTf = tf.toUpperCase();
    const cacheKey = `macro_commodities_v2_${upperTf}`;

    if (!forceNetwork && typeof window !== 'undefined') {
      try {
        const sessionCached = sessionStorage.getItem(cacheKey);
        if (sessionCached) {
          const parsed = JSON.parse(sessionCached);
          if (isCommoditiesListHealthy(parsed?.commodities)) {
            commodities = parsed.commodities;
            isLoading = false;
          } else {
            sessionStorage.removeItem(cacheKey);
          }
        }
      } catch (_) {}
    }

    if (!forceNetwork) {
      try {
        const cached = await clientCacheDB.getNavbarCategoryCache<any>('news', cacheKey);
        if (
          cached &&
          cached.data &&
          isCommoditiesListHealthy(cached.data.commodities)
        ) {
          commodities = cached.data.commodities;
          isLoading = false;
          if (!cached.isExpired) {
            return;
          }
        } else if (cached?.data) {
          await clientCacheDB.saveNavbarCategoryCache('news', cacheKey, null, 0);
        }
      } catch (cacheErr) {
        console.warn("Client cache read error:", cacheErr);
      }
    }

    if (inFlightFetches.has(upperTf)) {
      await inFlightFetches.get(upperTf);
      return;
    }

    const fetchPromise = (async () => {
      if (commodities.length === 0) {
        isLoading = true;
      }
      try {
        const res = await stockGridService.getCommoditiesCharts(upperTf);
        if (res && isCommoditiesListHealthy(res.commodities)) {
          commodities = res.commodities;
          if (typeof window !== 'undefined') {
            try {
              sessionStorage.setItem(cacheKey, JSON.stringify(res));
            } catch (_) {}
          }
          await clientCacheDB.saveNavbarCategoryCache('news', cacheKey, res, CLIENT_SYNC_TTL_MS);
        }
      } catch (err) {
        console.warn("Failed to load commodities charts:", err);
      } finally {
        isLoading = false;
        inFlightFetches.delete(upperTf);
      }
    })();

    inFlightFetches.set(upperTf, fetchPromise);
    await fetchPromise;
  }

  $: if (selectedTimeframe && selectedTimeframe !== lastLoadedTf) {
    lastLoadedTf = selectedTimeframe;
    loadCommodities(selectedTimeframe);
  }

  let lastRefreshTick = 0;

  onMount(() => {
    lastRefreshTick = $advisorRefreshTick;
    if (commodities.length === 0) {
      loadCommodities(selectedTimeframe);
    }
    syncInterval = setInterval(() => {
      if (typeof document === 'undefined' || document.visibilityState === 'visible') {
        loadCommodities(selectedTimeframe || '1D', true);
      }
    }, CLIENT_SYNC_TTL_MS);
  });

  $: if (typeof window !== 'undefined' && $advisorRefreshTick > lastRefreshTick) {
    lastRefreshTick = $advisorRefreshTick;
    loadCommodities(selectedTimeframe || '1D', true);
  }

  onDestroy(() => {
    if (syncInterval) clearInterval(syncInterval);
  });

  function getBadgeClasses(statusType: string): string {
    switch (statusType) {
      case 'bullish':
        return 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30';
      case 'moderate_bullish':
        return 'bg-teal-500/15 text-teal-400 border-teal-500/30';
      case 'moderate_bearish':
        return 'bg-amber-500/15 text-amber-400 border-amber-500/30';
      case 'bearish':
        return 'bg-rose-500/15 text-rose-400 border-rose-500/30';
      default:
        return 'bg-slate-700/30 text-slate-300 border-slate-600/30';
    }
  }

  function getStrokeColor(isPos: boolean): string {
    return isPos ? '#10B981' : '#EF4444';
  }

  function getGradientColor(isPos: boolean): string {
    return isPos ? '#10B981' : '#EF4444';
  }

  function buildSvgPaths(points: number[], width: number = 260, height: number = 65) {
    if (!points || points.length === 0) {
      return { pathD: '', fillD: '', coords: [], min: 0, max: 0 };
    }
    let min = Math.min(...points);
    let max = Math.max(...points);
    const range = max - min === 0 ? 1 : max - min;
    const padding = 6;
    const usableH = height - padding * 2;
    const usableW = width - padding * 2;
    const xAt = (idx: number) => padding + (idx / Math.max(1, points.length - 1)) * usableW;
    const yAt = (val: number) => padding + usableH - ((val - min) / range) * usableH;

    const coords = points.map((val, idx) => ({
      x: xAt(idx),
      y: yAt(val),
      val,
    }));

    let pathD = `M ${coords[0].x} ${coords[0].y}`;
    for (let i = 1; i < coords.length; i++) {
      const prev = coords[i - 1];
      const curr = coords[i];
      const midX = (prev.x + curr.x) / 2;
      pathD += ` C ${midX} ${prev.y}, ${midX} ${curr.y}, ${curr.x} ${curr.y}`;
    }

    const last = coords[coords.length - 1];
    const fillD = `${pathD} L ${last.x} ${height} L ${coords[0].x} ${height} Z`;

    return {
      pathD,
      fillD,
      coords,
      min,
      max,
    };
  }
</script>

<div class="mt-8 pt-8 border-t border-slate-800/80">
  <!-- Section Title & Live Status Indicator -->
  <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
    <div>
      <div class="inline-flex items-center gap-1.5 px-3 py-0.5 rounded-full bg-[#E1242E]/10 border border-[#E1242E]/30 text-[11px] font-semibold text-[#E1242E] mb-1.5">
        <Flame size={13} class="text-[#E1242E]" />
        <span>{$t("macro.badge")}</span>
      </div>
      <h2 class="section-title-dashboard flex items-center gap-2">
        <Coins size={20} weight="bold" class="text-amber-400 shrink-0" />
        <span>{$t("macro.title")}</span>
      </h2>
    </div>

    <!-- Live indicator badge with active pulsing indicator -->
    <div class="flex items-center gap-2 self-start sm:self-auto bg-slate-900/80 border border-slate-800 rounded px-3 py-1.5 text-xs">
      <span class="flex h-2 w-2 relative">
        <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
        <span class="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
      </span>
      <span class="text-slate-300 font-mono text-[11px]">{$t("macro.live_feed")}</span>
    </div>
  </div>

  <!-- Loading Skeleton State -->
  {#if (isLoading && commodities.length === 0) || commodities.length === 0}
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
      {#each Array(12) as _}
        <div class="bg-slate-900/60 border border-slate-800 rounded p-4 animate-pulse h-48">
          <div class="h-4 bg-slate-800 rounded w-1/2 mb-3"></div>
          <div class="h-6 bg-slate-800 rounded w-3/4 mb-4"></div>
          <div class="h-20 bg-slate-800/50 rounded w-full"></div>
        </div>
      {/each}
    </div>
  {:else}
    <!-- Grid of Real Visual SVG Charts with Full Localization (Strict non-zero prices only) -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
      {#each commodities.filter(c => c && typeof c.price === 'number' && c.price > 0) as c, idx}
        {@const isPos = c.change_pct >= 0}
        {@const stroke = getStrokeColor(isPos)}
        {@const gradColor = getGradientColor(isPos)}
        {@const gradId = `commGrad_${idx}_${c.ticker.replace(/[^a-zA-Z0-9]/g, '_')}`}
        {@const { pathD, fillD, coords, min, max } = buildSvgPaths(c.points, 260, 65)}
        {@const lastPt = coords.length > 0 ? coords[coords.length - 1] : null}

        <div
          class="group min-w-0 bg-slate-900/70 border border-slate-800/90 rounded p-4 transition-all duration-300 ease-out flex flex-col justify-between relative overflow-hidden hover:border-slate-700 hover:shadow-[0_8px_24px_rgba(0,0,0,0.4),0_0_15px_rgba(148,163,184,0.08)] hover:-translate-y-1 hover:scale-[1.01] active:scale-[0.99] active:border-slate-600 active:shadow-[0_4px_16px_rgba(0,0,0,0.3),0_0_10px_rgba(148,163,184,0.06)] cursor-pointer select-none"
        >
          <!-- Card Top: Name & Category -->
          <div class="flex items-start justify-between gap-2 mb-2 min-w-0">
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-1.5 min-w-0">
                <span class="text-sm shrink-0">{c.emoji}</span>
                <span class="font-bold text-white text-sm tracking-tight truncate">
                  {$t(`commodities.${c.name}`)}
                </span>
              </div>
              <div class="flex items-center gap-1.5 text-[11px] text-slate-400 mt-0.5 font-mono truncate">
                <span>{c.symbol}</span>
                <span>•</span>
                <span>{c.unit}</span>
              </div>
            </div>

            <!-- Category Pill -->
            <span class="inline-flex items-center text-[10px] px-2 py-0.5 rounded-full bg-slate-800/80 text-slate-400 border border-slate-700/60 whitespace-nowrap shrink-0 max-w-full truncate">
              {$t(`categories.${c.category}`)}
            </span>
          </div>

          <!-- Price & % Change -->
          <div class="flex items-baseline justify-between gap-2 my-1">
            <div class="text-lg md:text-xl font-bold font-mono text-white tracking-tight">
              $ {c.price.toLocaleString("en-US", { minimumFractionDigits: c.price < 100 ? 2 : 1, maximumFractionDigits: 2 })}
            </div>
            <div
              class={`flex items-center gap-0.5 text-xs font-bold font-mono px-2 py-0.5 rounded ${
                isPos ? 'bg-emerald-500/10 text-emerald-400' : 'bg-rose-500/10 text-rose-400'
              }`}
            >
              {#if isPos}
                <TrendUp size={12} weight="bold" />
              {:else}
                <TrendDown size={12} weight="bold" />
              {/if}
              <span>{isPos ? '+' : ''}{c.change_pct.toFixed(2)}%</span>
            </div>
          </div>

          <!-- Momentum & Fear/Greed Badges -->
          <div class="mb-2 flex flex-wrap items-center gap-1.5 max-w-full">
            <span
              class={`inline-flex items-center gap-1 whitespace-nowrap max-w-full truncate text-[10px] font-semibold px-2 py-0.5 rounded border ${getBadgeClasses(
                c.status_type
              )}`}
            >
              <span class="shrink-0">{c.emoji}</span>
              <span>{formatCleanLabel($t(`momentum.${c.momentum}`))}</span>
            </span>
            {#if c.fear_greed}
              <span
                class={`inline-flex items-center whitespace-nowrap max-w-full truncate text-[10px] font-mono font-semibold px-2 py-0.5 rounded border ${getFearGreedBadgeClass(
                  c.fear_greed.zone
                )}`}
              >
                {formatFearGreedText(c.fear_greed)}
              </span>
            {/if}
          </div>

          <!-- Interactive SVG Sparkline Chart -->
          <div class="relative w-full h-[65px] my-1 bg-slate-950/40 rounded p-1 border border-slate-850 overflow-hidden">
            <svg
              viewBox="0 0 260 65"
              class="w-full h-full overflow-visible"
              preserveAspectRatio="none"
            >
              <defs>
                <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color={gradColor} stop-opacity="0.35" />
                  <stop offset="100%" stop-color={gradColor} stop-opacity="0.0" />
                </linearGradient>
              </defs>

              <!-- Gradient Area Fill -->
              {#if fillD}
                <path d={fillD} fill={`url(#${gradId})`} />
              {/if}

              <!-- Chart Line -->
              {#if pathD}
                <path
                  d={pathD}
                  fill="none"
                  stroke={stroke}
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
              {/if}

              <!-- Pulsing Live Dot on Last Point -->
              {#if lastPt}
                <circle
                  cx={lastPt.x}
                  cy={lastPt.y}
                  r="3.5"
                  fill={stroke}
                  class="animate-pulse"
                />
                <circle
                  cx={lastPt.x}
                  cy={lastPt.y}
                  r="6"
                  fill="none"
                  stroke={stroke}
                  stroke-width="1"
                  opacity="0.4"
                />
              {/if}
            </svg>
          </div>

          <!-- Bottom: Range (Low / High) -->
          <div class="flex items-center justify-between gap-2 text-[10px] text-slate-500 font-mono mt-1 pt-2 border-t border-slate-800/60">
            <span>{$t("macro.low")}: ${min < 100 ? min.toFixed(2) : Math.round(min)}</span>
            <span>{$t("macro.high")}: ${max < 100 ? max.toFixed(2) : Math.round(max)}</span>
          </div>
        </div>
      {/each}
    </div>
  {/if}
</div>
