<script lang="ts">
  import { t, language } from '../../lib/i18n';
  import MarketSparkline from './MarketSparkline.svelte';
  import type { ChartInstrumentDescriptor, MarketMoverRow, StockMoversResponse } from '../../models/stockGrid.types';
  export let data: StockMoversResponse | null = null;
  export let market: 'idx' | 'us' = 'idx';
  export let loading = false;
  export let error: string | null = null;
  export let onRetry: () => void = () => {};
  export let onSelectInstrument: (instrument: ChartInstrumentDescriptor) => void = () => {};
  let table = false;
  let showAll = false;
  $: sides = [{key:'gainers',rows:data?.gainers ?? []}, {key:'losers',rows:data?.losers ?? []}];
  function select(row: MarketMoverRow) { onSelectInstrument({symbol:row.symbol,market:row.market,name:row.name,currency:row.currency,precision:row.currency === 'IDR' ? 0 : 2,price:row.price,change_pct:row.change_pct,source:row.source,as_of:row.as_of}); }
  function price(row: MarketMoverRow) { return row.price.toLocaleString($language === 'id' ? 'id-ID' : 'en-US', {maximumFractionDigits:row.currency === 'IDR' ? 0 : 2}); }
  function percent(value: number) { return `${value > 0 ? '+' : ''}${value.toFixed(2)}%`; }
  function time(value: number | null | undefined) { return value == null ? $t('market.na') : new Date(value * 1000).toLocaleString($language === 'id' ? 'id-ID' : 'en-US'); }
</script>

<section class="market-panel market-movers" aria-busy={loading}>
  <header class="market-panel-heading">
    <div><h2>{$t('market.movers')}</h2><p class="market-muted">{market === 'us' ? $t('market.usUniverse') : $t('market.idxUniverse')}</p></div>
    <div class="market-controls"><button type="button" class="market-control" aria-pressed={table} on:click={() => table = !table}>{table ? $t('market.showList') : $t('market.showTable')}</button><button type="button" class="market-control" disabled={loading} on:click={onRetry}>{loading ? $t('market.refreshing') : $t('market.refresh')}</button></div>
  </header>
  {#if error}<p class="market-state" role="alert">{$t('market.error')}: {error}</p>{/if}
  {#if data && data.availability !== 'available'}<p class="market-state" role="status">{$t(`market.${data.availability}`)}</p>{/if}
  {#if loading && !data}<p class="market-state" role="status">{$t('market.loading')}</p>{/if}
  <div class="market-movers-grid">
    {#each sides as side}
      <section class="market-mover-side">
        <h3>{$t(`market.${side.key}`)} <span class="market-muted">({side.rows.length})</span></h3>
        {#if !side.rows.length}<p class="market-state">{loading ? $t('market.loading') : $t('market.noMovers')}</p>
        {:else if table}
          <table class="market-mover-table"><caption class="sr-only">{$t(`market.${side.key}`)}</caption><thead><tr><th scope="col">{$t('market.instrument')}</th><th scope="col" class="market-number">{$t('market.price')}</th><th scope="col" class="market-number">{$t('market.period.d1')}</th></tr></thead>
            <tbody>{#each side.rows as row (row.symbol)}<tr><th scope="row"><button type="button" class="market-instrument" on:click={() => select(row)}><strong>{row.symbol}</strong><span>{row.name}</span></button></th><td class="market-number">{price(row)}<small class="market-muted">{row.currency}</small></td><td class="market-number" class:market-positive={side.key === 'gainers'} class:market-negative={side.key === 'losers'}>{percent(row.change_pct)}</td></tr>{/each}</tbody>
          </table>
        {:else}
          <ol class="market-mover-list" class:market-show-all={showAll}>
            {#each side.rows as row, i (row.symbol)}<li class:market-mobile-overflow={i >= 5}>
              <button type="button" class="market-instrument" on:click={() => select(row)}><strong>{row.symbol}</strong><span>{row.name}</span></button>
              <div class="market-mover-history"><MarketSparkline points={row.sparkline} name={row.symbol} precision={row.currency === 'IDR' ? 0 : 2} /></div>
              <div class="market-number">{price(row)}<small class="market-muted">{row.currency}</small></div>
              <div class="market-number" class:market-positive={side.key === 'gainers'} class:market-negative={side.key === 'losers'}>{percent(row.change_pct)}</div>
            </li>{/each}
          </ol>
        {/if}
      </section>
    {/each}
  </div>
  {#if !table && sides.some(side => side.rows.length > 5)}<button type="button" class="market-control market-mobile-show" aria-expanded={showAll} on:click={() => showAll = !showAll}>{showAll ? $t('market.showLess') : $t('market.showAll')}</button>{/if}
  <footer class="market-panel-footer"><span>{$t('market.asOf')}: {time(data?.as_of)}</span>{#if data}<span>{$t('market.coverage')}: {data.coverage.received}{data.coverage.expected == null ? '' : ` / ${data.coverage.expected}`} · {data.coverage.complete ? $t('market.complete') : $t('market.partial')}</span><span>{$t('market.source')}: {data.source}</span>{/if}</footer>
</section>
