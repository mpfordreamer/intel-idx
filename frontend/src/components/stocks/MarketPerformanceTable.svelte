<script lang="ts">
  import { onMount } from 'svelte';
  import { t, language } from '../../lib/i18n';
  import MarketSparkline from './MarketSparkline.svelte';
  import { compareNullableNumbers } from '../../utils/marketPanels';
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
  function percent(value: number | null) { return value == null || !Number.isFinite(value) ? $t('market.na') : `${value > 0 ? '+' : ''}${value.toFixed(2)}%`; }
  function number(value: number | null, precision = 2) { return value == null || !Number.isFinite(value) ? $t('market.na') : value.toLocaleString($language === 'id' ? 'id-ID' : 'en-US', {minimumFractionDigits: precision, maximumFractionDigits: precision}); }
  function time(value: number | null, zone?: string | null) {
    if (value == null) return $t('market.na');
    const date = new Date(value * 1000);
    try { return date.toLocaleString($language === 'id' ? 'id-ID' : 'en-US', {timeZone:zone || undefined,timeZoneName:'short'}); }
    catch { return date.toISOString(); }
  }
  function tint(row: Row, value: number | null) {
    if (row.symbol === 'VIX' || value == null || !Number.isFinite(value) || value === 0) return '';
    const opacity = Math.min(0.24, 0.06 + Math.abs(value) / 100);
    return `background-color:rgba(${value > 0 ? '16,185,129' : '225,36,46'},${opacity})`;
  }
  function select(row: Row) {
    onSelectInstrument({symbol:row.symbol,market:row.market,name:row.name,currency:row.currency,precision:row.market === 'forex' ? row.precision : 2,price:row.price,change_pct:row.returns.d1,source:row.source,as_of:row.as_of});
  }
</script>

<section class="market-panel" aria-busy={loading}>
  <header class="market-panel-heading">
    <div><h2>{variant === 'indices' ? $t('market.indices') : $t('market.forex')}</h2>
      <p class="market-muted">{variant === 'forex' ? $t('market.forexSource') : $t('market.indicesSource')}</p></div>
    <button type="button" class="market-control" disabled={loading} on:click={onRetry}>{loading ? $t('market.refreshing') : $t('market.refresh')}</button>
  </header>
  {#if error}<p class="market-state" role="alert">{$t('market.error')}: {error}</p>{/if}
  {#if availability === 'stale' || availability === 'partial' || availability === 'unavailable'}
    <p class="market-state" role="status">{$t(`market.${availability}`)}</p>
  {/if}
  {#if loading && !rows.length}<p class="market-state" role="status">{$t('market.loading')}</p>
  {:else if !rows.length}<p class="market-state">{$t('market.empty')}</p>
  {:else}
    <table class="market-performance-table">
      <caption class="sr-only">{variant === 'indices' ? $t('market.indices') : $t('market.forex')}</caption>
      <thead><tr>
        {#if variant === 'forex'}<th class="market-favorite-cell"><span class="sr-only">{$t('market.favorite')}</span></th>{/if}
        <th scope="col" aria-sort={sortKey === 'symbol' ? direction === 'asc' ? 'ascending' : 'descending' : 'none'}><button type="button" class="market-sort" on:click={() => sort('symbol')}>{variant === 'indices' ? $t('market.index') : $t('market.pair')}</button></th>
        {#if variant === 'forex'}<th class="market-col-history" scope="col">{$t('market.sparkline')}</th>{/if}
        <th scope="col" class="market-number" aria-sort={sortKey === 'price' ? direction === 'asc' ? 'ascending' : 'descending' : 'none'}><button type="button" class="market-sort" on:click={() => sort('price')}>{$t('market.price')}</button></th>
        {#each periods as period}<th scope="col" class={`market-number market-col-${period}`} aria-sort={sortKey === period ? direction === 'asc' ? 'ascending' : 'descending' : 'none'}><button type="button" class="market-sort" on:click={() => sort(period)}>{$t(`market.period.${period}`)}</button></th>{/each}
        <th scope="col" class="market-col-extra">{variant === 'indices' ? $t('market.trend') : $t('market.range52w')}</th>
        <th scope="col"><span class="sr-only">{$t('market.details')}</span></th>
      </tr></thead>
      <tbody>{#each sorted as row (row.symbol)}
        <tr class:market-focus-row={row.symbol === focusSymbol}>
          {#if variant === 'forex'}<td class="market-favorite-cell"><button type="button" class="market-icon-control" aria-pressed={favorites.has(row.symbol)} aria-label={`${$t('market.favorite')}: ${row.symbol}`} on:click={() => favorite(row.symbol)}>{favorites.has(row.symbol) ? '★' : '☆'}</button></td>{/if}
          <th scope="row"><button type="button" class="market-instrument" on:click={() => select(row)}><strong>{row.symbol}</strong><span>{row.name}</span></button></th>
          {#if row.market === 'forex'}<td class="market-col-history"><MarketSparkline points={row.sparkline} name={row.symbol} precision={row.precision} /></td>{/if}
          <td class="market-number"><span>{number(row.price, row.market === 'forex' ? row.precision : 2)}</span><small class="market-muted">{row.market === 'forex' ? row.quote_currency : $t('market.points')}</small></td>
          {#each periods as period}<td class={`market-number market-col-${period}`} style={tint(row, row.returns[period])} title={row.missing_periods[period] || ''}>{percent(row.returns[period])}</td>{/each}
          <td class="market-col-extra">
            {#if row.market === 'index'}<span>{row.symbol === 'VIX' ? $t('market.volatility') : $t(`market.trend.${row.trend}`)}</span>
            {:else if row.range52w}
              <div class="market-range"><span>{number(row.range52w.low, row.precision)}</span><span>{number(row.range52w.high, row.precision)}</span><div class="market-range-track">{#if row.range52w.position_pct != null}<i style={`left:${Math.max(0, Math.min(100, row.range52w.position_pct))}%`} aria-hidden="true"></i>{/if}</div></div>
            {:else}<span class="market-muted">{$t('market.na')}</span>{/if}
          </td>
          <td class="market-detail-cell"><details><summary aria-label={`${$t('market.details')}: ${row.symbol}`}>{$t('market.details')}</summary><div class="market-row-details">
            <dl>{#each periods as period}<div><dt>{$t(`market.period.${period}`)}</dt><dd>{percent(row.returns[period])}{#if row.missing_periods[period]}<small>{row.missing_periods[period]}</small>{/if}</dd></div>{/each}
              {#if row.market === 'index'}<div><dt>SMA 50 / 200</dt><dd>{number(row.sma50)} / {number(row.sma200)}</dd></div>
              {:else}<div><dt>{$t('market.range52w')}</dt><dd>{row.range52w ? `${number(row.range52w.low, row.precision)} – ${number(row.range52w.high, row.precision)}` : $t('market.na')}</dd></div>{/if}
              <div><dt>{$t('market.source')}</dt><dd>{row.source} · {row.provider_symbol}</dd></div><div><dt>{$t('market.asOf')}</dt><dd>{time(row.as_of, row.timezone)} · {row.timezone || $t('market.session.unknown')}</dd></div><div><dt>{$t('market.session')}</dt><dd>{$t(`market.session.${row.session_status}`)}</dd></div>
            </dl>
            {#if row.market === 'forex'}<div class="market-mobile-history"><MarketSparkline points={row.sparkline} name={row.symbol} precision={row.precision} /></div>{/if}
            {#if row.reason}<p class="market-muted">{row.reason}</p>{/if}
          </div></details></td>
        </tr>
      {/each}</tbody>
    </table>
  {/if}
  <footer class="market-panel-footer"><span>{$t('market.asOf')}: {time(asOf)}</span>{#if coverage}<span>{$t('market.coverage')}: {coverage.received}{coverage.expected == null ? '' : ` / ${coverage.expected}`} · {coverage.complete ? $t('market.complete') : $t('market.partial')}</span>{/if}</footer>
</section>
