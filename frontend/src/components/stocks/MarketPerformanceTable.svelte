<script lang="ts">
  import { onMount } from 'svelte';
  import { Sparkle } from 'phosphor-svelte';
  import { t, language } from '../../lib/i18n';
  import MarketSparkline from './MarketSparkline.svelte';
  import { compareNullableNumbers, formatMarketNumber, formatMarketPercent, formatMarketReason, formatMarketTime } from '../../utils/marketPanels';
  import type { ChartInstrumentDescriptor, ForexPerformanceRow, IndexPerformanceRow, MarketDataAvailability, MarketUniverseCoverage, PerformancePeriod } from '../../models/stockGrid.types';

  type Row = IndexPerformanceRow | ForexPerformanceRow;
  export let variant: 'indices' | 'forex' = 'indices';
  export let rows: Row[] = [];
  export let loading = false;
  export let error: string | null = null;
  export let availability: MarketDataAvailability | null = null;
  export let coverage: MarketUniverseCoverage | null = null;
  export let asOf: number | null = null;
  export let focusSymbol = '';
  export let onRetry: () => void = () => {};
  export let onSelectInstrument: (instrument: ChartInstrumentDescriptor) => void = () => {};
  let sortKey = '';
  let direction: 'asc' | 'desc' = 'desc';
  let favorites = new Set<string>();
  const favoriteKey = 'market.forex.favorites.v1';
  $: periods = (variant === 'indices' ? ['d1', 'w1', 'm1', 'm3', 'ytd', 'y1'] : ['d1', 'w1', 'm1', 'y1']) as PerformancePeriod[];
  $: sorted = rows.slice().sort((a, b) => {
    if (!sortKey) return 0;
    if (sortKey === 'symbol') return (direction === 'asc' ? 1 : -1) * a.symbol.localeCompare(b.symbol, 'en');
    const result = compareNullableNumbers(value(a, sortKey), value(b, sortKey), direction);
    return result || a.symbol.localeCompare(b.symbol, 'en');
  });
  onMount(() => {
    try {
      const saved: unknown = JSON.parse(localStorage.getItem(favoriteKey) || '[]');
      if (Array.isArray(saved)) favorites = new Set(saved.filter((v): v is string => typeof v === 'string'));
    } catch { favorites = new Set(); }
  });
  function favorite(symbol: string) {
    const next = new Set(favorites);
    if (next.has(symbol)) next.delete(symbol); else next.add(symbol);
    favorites = next;
    try { localStorage.setItem(favoriteKey, JSON.stringify([...next])); } catch { /* Browser preference is optional. */ }
  }
  function sort(key: string) { direction = sortKey === key && direction === 'desc' ? 'asc' : 'desc'; sortKey = key; }
  function value(row: Row, key: string): number | null { return key === 'price' ? row.price : row.returns[key as PerformancePeriod] ?? null; }
  function percent(value: number | null) { return formatMarketPercent(value, $t('market.na')); }
  function number(value: number | null, precision = 2) { return formatMarketNumber(value, $language, precision, $t('market.na')); }
  function time(value: number | null, zone?: string | null) { return formatMarketTime(value, $language, $t('market.na'), zone); }
  function tint(row: Row, value: number | null) {
    if (row.symbol === 'VIX' || value == null || !Number.isFinite(value) || value === 0) return '';
    const opacity = Math.min(0.24, 0.06 + Math.abs(value) / 100);
    return `background-color:rgba(${value > 0 ? '16,185,129' : '225,36,46'},${opacity})`;
  }
  function select(row: Row) {
    onSelectInstrument({symbol:row.symbol,market:row.market,name:row.name,currency:row.currency,precision:row.market === 'forex' ? row.precision : 2,price:row.price,change_pct:row.returns.d1,source:row.source,as_of:row.as_of});
  }
</script>

<section class="space-y-3" aria-busy={loading}>
  <h2 class="section-title-dashboard flex items-center gap-2">
    <Sparkle size={20} weight="fill" class="text-[#E1242E] shrink-0" />
    <span>{variant === 'indices' ? $t('market.indices') : $t('market.forex')}</span>
  </h2>

  <div class="bg-[#0A0E17] rounded-xl p-4 sm:p-5 space-y-4">
    {#if error}
      <div class="flex flex-wrap items-center justify-between gap-2 text-xs text-rose-300 bg-rose-500/10 rounded-lg px-3 py-2" role="alert">
        <span>{$t('market.error')}: {formatMarketReason(error, $language) || error}</span>
        <button
          type="button"
          class="px-2.5 py-1 rounded bg-[#060911] hover:bg-slate-900 text-xs font-semibold text-slate-200 cursor-pointer"
          disabled={loading}
          on:click={onRetry}
        >
          {loading ? $t('market.refreshing') : $t('market.refresh')}
        </button>
      </div>
    {/if}
    {#if availability === 'stale' || availability === 'unavailable'}
      <p class="text-xs text-amber-300 bg-amber-500/10 rounded-lg px-3 py-2" role="status">{$t(`market.${availability}`)}</p>
    {/if}
    {#if loading && !rows.length}
      <p class="text-xs text-slate-400 py-4" role="status">{$t('market.loading')}</p>
    {:else if !rows.length}
      <p class="text-xs text-slate-400 py-4">{$t('market.empty')}</p>
    {:else}
      <div class="overflow-x-auto bg-[#060911] rounded-xl">
      <table class="w-full text-left border-collapse text-xs">
        <caption class="sr-only">{variant === 'indices' ? $t('market.indices') : $t('market.forex')}</caption>
        <thead>
          <tr class="border-b border-white/10 text-[11px] uppercase tracking-wider text-slate-400">
            {#if variant === 'forex'}
              <th class="py-3 pl-3 pr-1 w-8"><span class="sr-only">{$t('market.favorite')}</span></th>
            {/if}
            <th scope="col" class="py-3 px-3 font-semibold" aria-sort={sortKey === 'symbol' ? direction === 'asc' ? 'ascending' : 'descending' : 'none'}>
              <button type="button" class="hover:text-white transition-colors cursor-pointer font-semibold" on:click={() => sort('symbol')}>
                {variant === 'indices' ? $t('market.index') : $t('market.pair')}
              </button>
            </th>
            {#if variant === 'forex'}
              <th class="hidden md:table-cell py-3 px-2 font-semibold" scope="col">{$t('market.sparkline')}</th>
            {/if}
            <th scope="col" class="py-3 px-3 text-right font-semibold" aria-sort={sortKey === 'price' ? direction === 'asc' ? 'ascending' : 'descending' : 'none'}>
              <button type="button" class="hover:text-white transition-colors cursor-pointer font-semibold" on:click={() => sort('price')}>
                {$t('market.price')}
              </button>
            </th>
            {#each periods as period}
              <th scope="col" class="hidden sm:table-cell py-3 px-2.5 text-right font-semibold" aria-sort={sortKey === period ? direction === 'asc' ? 'ascending' : 'descending' : 'none'}>
                <button type="button" class="hover:text-white transition-colors cursor-pointer font-semibold" on:click={() => sort(period)}>
                  {$t(`market.period.${period}`)}
                </button>
              </th>
            {/each}
            <th scope="col" class="hidden lg:table-cell py-3 px-3 font-semibold">{variant === 'indices' ? $t('market.trend') : $t('market.range52w')}</th>
            <th scope="col" class="py-3 px-3 text-right"><span class="sr-only">{$t('market.details')}</span></th>
          </tr>
        </thead>
        <tbody class="divide-y divide-white/5">
          {#each sorted as row (row.symbol)}
            <tr class={`hover:bg-white/[0.03] transition-colors ${row.symbol === focusSymbol ? 'bg-white/[0.04]' : ''}`}>
              {#if variant === 'forex'}
                <td class="py-3 pl-3 pr-1">
                  <button
                    type="button"
                    class="text-amber-400 hover:text-amber-300 cursor-pointer text-sm leading-none"
                    aria-pressed={favorites.has(row.symbol)}
                    aria-label={`${$t('market.favorite')}: ${row.symbol}`}
                    on:click={() => favorite(row.symbol)}
                  >
                    {favorites.has(row.symbol) ? '★' : '☆'}
                  </button>
                </td>
              {/if}
              <th scope="row" class="py-3 px-3 font-normal">
                <button type="button" class="text-left group cursor-pointer" on:click={() => select(row)}>
                  <span class="block font-mono font-bold text-white group-hover:text-sky-300">{row.symbol}</span>
                  <span class="block text-[11px] text-slate-400 truncate max-w-[180px]">{row.name}</span>
                </button>
              </th>
              {#if row.market === 'forex'}
                <td class="hidden md:table-cell py-3 px-2 w-24">
                  <MarketSparkline points={row.sparkline} name={row.symbol} precision={row.precision} />
                </td>
              {/if}
              <td class="py-3 px-3 text-right font-mono tabular-nums text-white font-semibold whitespace-nowrap">
                <span>{number(row.price, row.market === 'forex' ? row.precision : 2)}</span>
                <span class="text-[10px] text-slate-500 ml-1">{row.market === 'forex' ? row.quote_currency : $t('market.points')}</span>
              </td>
              {#each periods as period}
                <td
                  class={`hidden sm:table-cell py-3 px-2.5 text-right font-mono tabular-nums font-semibold whitespace-nowrap ${
                    (row.returns[period] ?? 0) > 0
                      ? 'text-emerald-400'
                      : (row.returns[period] ?? 0) < 0
                        ? 'text-rose-400'
                        : 'text-slate-400'
                  }`}
                  style={tint(row, row.returns[period])}
                  title={row.missing_periods[period] || ''}
                >
                  {percent(row.returns[period])}
                </td>
              {/each}
              <td class="hidden lg:table-cell py-3 px-3 text-slate-300 whitespace-nowrap">
                {#if row.market === 'index'}
                  <span class="text-xs">{row.symbol === 'VIX' ? $t('market.volatility') : $t(`market.trend.${row.trend}`)}</span>
                {:else if row.range52w}
                  <div class="flex items-center gap-2 text-[11px] font-mono tabular-nums text-slate-400">
                    <span>{number(row.range52w.low, row.precision)}</span>
                    <div class="w-16 h-1.5 rounded-full bg-slate-800 relative overflow-hidden">
                      {#if row.range52w.position_pct != null}
                        <span
                          class="absolute top-0 bottom-0 w-1.5 rounded-full bg-amber-400"
                          style={`left:calc(${Math.max(0, Math.min(100, row.range52w.position_pct))}% - 3px)`}
                          aria-hidden="true"
                        ></span>
                      {/if}
                    </div>
                    <span>{number(row.range52w.high, row.precision)}</span>
                  </div>
                {:else}
                  <span class="text-slate-500">{$t('market.na')}</span>
                {/if}
              </td>
              <td class="py-3 px-3 text-right">
                <details class="inline-block text-left">
                  <summary class="text-xs font-semibold text-slate-300 hover:text-white cursor-pointer select-none" aria-label={`${$t('market.details')}: ${row.symbol}`}>
                    {$t('market.details')}
                  </summary>
                  <div class="mt-2 p-3 rounded-lg bg-[#0A0E17] border border-white/10 space-y-2 text-[11px] min-w-[240px]">
                    <dl class="space-y-1">
                      {#each periods as period}
                        <div class="flex items-center justify-between gap-3">
                          <dt class="text-slate-400">{$t(`market.period.${period}`)}</dt>
                          <dd class="font-mono tabular-nums text-slate-200">
                            {percent(row.returns[period])}
                            {#if row.missing_periods[period]}<span class="text-slate-500 ml-1">({formatMarketReason(row.missing_periods[period], $language) || row.missing_periods[period]})</span>{/if}
                          </dd>
                        </div>
                      {/each}
                      {#if row.market === 'index'}
                        <div class="flex items-center justify-between gap-3">
                          <dt class="text-slate-400">SMA 50 / 200</dt>
                          <dd class="font-mono tabular-nums text-slate-200">{number(row.sma50)} / {number(row.sma200)}</dd>
                        </div>
                      {:else}
                        <div class="flex items-center justify-between gap-3">
                          <dt class="text-slate-400">{$t('market.range52w')}</dt>
                          <dd class="font-mono tabular-nums text-slate-200">{row.range52w ? `${number(row.range52w.low, row.precision)} - ${number(row.range52w.high, row.precision)}` : $t('market.na')}</dd>
                        </div>
                      {/if}
                      <div class="flex items-center justify-between gap-3">
                        <dt class="text-slate-400">{$t('market.source')}</dt>
                        <dd class="text-slate-200">{row.source} · {row.provider_symbol}</dd>
                      </div>
                      <div class="flex items-center justify-between gap-3">
                        <dt class="text-slate-400">{$t('market.asOf')}</dt>
                        <dd class="text-slate-200">{time(row.as_of, row.timezone)}</dd>
                      </div>
                      <div class="flex items-center justify-between gap-3">
                        <dt class="text-slate-400">{$t('market.session')}</dt>
                        <dd class="text-slate-200">{$t(`market.session.${row.session_status}`)}</dd>
                      </div>
                    </dl>
                    {#if row.market === 'forex'}
                      <div class="pt-1 md:hidden"><MarketSparkline points={row.sparkline} name={row.symbol} precision={row.precision} /></div>
                    {/if}
                    {#if row.reason}<p class="text-slate-400 pt-1 border-t border-white/5">{formatMarketReason(row.reason, $language) || row.reason}</p>{/if}
                  </div>
                </details>
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}

  <footer class="pt-3 border-t border-white/5 flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-slate-400">
    <span>{time(asOf)}</span>
    {#if coverage}
      <span>{coverage.received}{coverage.expected == null ? '' : `/${coverage.expected}`}</span>
    {/if}
  </footer>
  </div>
</section>
