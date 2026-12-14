<script lang="ts">
  import { t, language } from '../../lib/i18n';
  import { Sparkle } from 'phosphor-svelte';
  import MarketSparkline from './MarketSparkline.svelte';
  import { formatMarketNumber, formatMarketPercent, formatMarketTime } from '../../utils/marketPanels';
  import type { ChartInstrumentDescriptor, MarketMoverRow, StockMoversResponse } from '../../models/stockGrid.types';
  export let data: StockMoversResponse | null = null;
  export let market: 'idx' | 'us' | 'all' | 'macro' = 'idx';
  export let loading = false;
  export let error: string | null = null;
  export let onRetry: () => void = () => {};
  export let onSelectInstrument: (instrument: ChartInstrumentDescriptor) => void = () => {};
  let showAll = false;
  $: _marketScope = market;
  $: sides = [
    { key: 'gainers' as const, rows: data?.gainers ?? [] },
    { key: 'losers' as const, rows: data?.losers ?? [] },
  ];
  function rowPrecision(row: MarketMoverRow): number {
    return row.precision ?? (row.currency === 'IDR' ? 0 : 2);
  }
  function select(row: MarketMoverRow) {
    const mappedMarket = row.market === 'macro' ? 'forex' : row.market === 'all' ? 'index' : row.market;
    onSelectInstrument({
      symbol: row.symbol,
      market: mappedMarket,
      name: row.name,
      currency: row.currency,
      precision: rowPrecision(row),
      price: row.price,
      change_pct: row.change_pct,
      source: row.source,
      as_of: row.as_of,
    });
  }
  function price(row: MarketMoverRow) {
    return formatMarketNumber(row.price, $language, rowPrecision(row), $t('market.na'), true);
  }
  function percent(value: number) { return formatMarketPercent(value, $t('market.na')); }
  function time(value: number | null | undefined) { return formatMarketTime(value, $language, $t('market.na')); }
</script>

<section class="space-y-3" aria-busy={loading} data-market={_marketScope}>
  <h2 class="section-title-dashboard flex items-center gap-2">
    <Sparkle size={20} weight="fill" class="text-[#E1242E] shrink-0" />
    <span>{$t('market.movers')}</span>
  </h2>

  <div class="bg-[#0A0E17] rounded-xl p-4 sm:p-5 space-y-4">
    {#if error}
      <div class="flex flex-wrap items-center justify-between gap-2 text-xs text-rose-300 bg-rose-500/10 rounded-lg px-3 py-2" role="alert">
        <span>{$t('market.error')}: {error}</span>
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
    {#if data && data.availability !== 'available'}<p class="text-xs text-amber-300 bg-amber-500/10 rounded-lg px-3 py-2" role="status">{$t(`market.${data.availability}`)}</p>{/if}
    {#if loading && !data}<p class="text-xs text-slate-400" role="status">{$t('market.loading')}</p>{/if}

    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
      {#each sides as side}
        <section class="bg-[#060911] rounded-xl p-4 space-y-3">
        <div class="flex items-center justify-between gap-2 pb-2 border-b border-white/5">
          <h3 class={`text-sm font-semibold ${side.key === 'gainers' ? 'text-emerald-400' : 'text-rose-400'}`}>
            {$t(`market.${side.key}`)}
          </h3>
          <span class="text-xs font-mono text-slate-400 tabular-nums">{side.rows.length}</span>
        </div>

        {#if !side.rows.length}
          <p class="text-xs text-slate-400 py-4">{loading ? $t('market.loading') : $t('market.noMovers')}</p>
        {:else}
          <ol class="divide-y divide-white/5">
            {#each side.rows as row, i (row.symbol)}
              <li class={i >= 5 && !showAll ? 'hidden sm:grid grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-3 py-2.5' : 'grid grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-3 py-2.5'}>
                <button type="button" class="text-left min-w-0 group cursor-pointer" on:click={() => select(row)}>
                  <span class="block text-xs font-mono font-bold text-white group-hover:text-sky-300 truncate">{row.symbol}</span>
                  <span class="block text-[11px] text-slate-400 truncate">{row.name}</span>
                </button>
                <div class="hidden sm:flex items-center gap-3">
                  <div class="w-20"><MarketSparkline points={row.sparkline} name={row.symbol} precision={rowPrecision(row)} /></div>
                  <div class="text-right font-mono text-xs tabular-nums text-slate-200 whitespace-nowrap">
                    {price(row)} <span class="text-[10px] text-slate-500">{row.currency}</span>
                  </div>
                </div>
                <div class="flex items-center gap-2 sm:justify-end">
                  <span class="sm:hidden text-xs font-mono tabular-nums text-slate-200 whitespace-nowrap">{price(row)}</span>
                  <span class={`px-2 py-1 rounded text-xs font-mono font-bold tabular-nums whitespace-nowrap ${side.key === 'gainers' ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30' : 'bg-rose-500/15 text-rose-400 border border-rose-500/30'}`}>
                    {percent(row.change_pct)}
                  </span>
                </div>
              </li>
            {/each}
          </ol>
        {/if}
      </section>
    {/each}
  </div>

  {#if sides.some((side) => side.rows.length > 5)}
    <button
      type="button"
      class="sm:hidden w-full py-2.5 rounded-lg bg-[#060911] hover:bg-slate-900 text-xs font-semibold text-slate-200 cursor-pointer min-h-[40px]"
      aria-expanded={showAll}
      on:click={() => (showAll = !showAll)}
    >
      {showAll ? $t('market.showLess') : $t('market.showAll')}
    </button>
  {/if}

  <footer class="pt-3 border-t border-white/5 flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-slate-400">
    <span>{$t('market.asOf')}: {time(data?.as_of)}</span>
    {#if data}
      <span>{$t('market.coverage')}: {data.coverage.received}{data.coverage.expected == null ? '' : ` / ${data.coverage.expected}`} · {data.coverage.complete ? $t('market.complete') : $t('market.partial')}</span>
      <span>{$t('market.source')}: {data.source}</span>
    {/if}
  </footer>
  </div>
</section>
