<script lang="ts">
  import { t, language } from '../../lib/i18n';
  import type { MarketSeriesPoint } from '../../models/stockGrid.types';

  export let points: MarketSeriesPoint[] = [];
  export let name: string = '';
  export let precision = 2;
  let active: number | null = null;
  $: series = points.filter(p => Number.isFinite(p.time) && p.time > 0 && Number.isFinite(p.close))
    .slice().sort((a, b) => a.time - b.time);
  $: min = Math.min(...series.map(p => p.close));
  $: max = Math.max(...series.map(p => p.close));
  $: first = series[0]?.time ?? 0;
  $: last = series[series.length - 1]?.time ?? first;
  $: path = series.map((p, i) => `${i === 0 ? 'M' : 'L'} ${x(p.time)} ${y(p.close)}`).join(' ');
  $: selected = active == null ? null : series[Math.min(active, series.length - 1)];
  function x(time: number) { return 3 + (last > first ? (time - first) / (last - first) : 0.5) * 114; }
  function y(value: number) { return max > min ? 33 - (value - min) / (max - min) * 28 : 19; }
  function move(event: MouseEvent) {
    const bounds = event.currentTarget instanceof HTMLElement ? event.currentTarget.getBoundingClientRect() : null;
    if (!bounds || !series.length) return;
    const time = first + Math.max(0, Math.min(1, (event.clientX - bounds.left) / bounds.width)) * (last - first);
    active = series.reduce((best, p, i) => Math.abs(p.time - time) < Math.abs(series[best].time - time) ? i : best, 0);
  }
  function key(event: KeyboardEvent) {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
    event.preventDefault();
    active = Math.max(0, Math.min(series.length - 1, (active ?? 0) + (event.key === 'ArrowRight' ? 1 : -1)));
  }
  function date(time: number) { return new Date(time * 1000).toLocaleDateString($language === 'id' ? 'id-ID' : 'en-US'); }
</script>

<div class="market-sparkline">
  {#if series.length}
    <button type="button" class="market-sparkline-plot"
      aria-label={`${name}: ${$t('market.sparkline')}. ${$t('market.sparklineKeys')}`}
      on:mousemove={move} on:mouseleave={() => active = null} on:keydown={key}
      on:focus={() => active = series.length - 1} on:blur={() => active = null} on:click={move}>
    <svg viewBox="0 0 120 38" aria-hidden="true">
      {#if series.length > 1}<path d={path} fill="none" stroke="currentColor" stroke-width="1.8" />
      {:else}<circle cx={x(series[0].time)} cy={y(series[0].close)} r="3" fill="currentColor" />{/if}
      {#if selected}
        <line x1={x(selected.time)} x2={x(selected.time)} y1="3" y2="35" stroke="currentColor" stroke-dasharray="2 3" />
        <circle cx={x(selected.time)} cy={y(selected.close)} r="3" fill="currentColor" />
      {/if}
    </svg></button>
    {#if selected}<span class="market-sparkline-readout" role="status">{date(selected.time)}: {selected.close.toFixed(precision)}</span>{/if}
    <details class="market-series-details">
      <summary>{$t('market.data')}</summary>
      <dl>{#each series as point}<div><dt>{date(point.time)}</dt><dd>{point.close.toFixed(precision)}</dd></div>{/each}</dl>
    </details>
  {:else}<span class="market-muted">{$t('market.noHistory')}</span>{/if}
</div>
