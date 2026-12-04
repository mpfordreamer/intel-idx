<script lang="ts">
  import { language } from '../../lib/i18n';
  import { calculateRSISignalMA, type MAReversalOutput } from '../../utils/technicalIndicators';

  export let showRSI: boolean = true;
  export let showMAReversal: boolean = true;
  export let rsiSeries: (number | null)[] = [];
  export let maReversal: MAReversalOutput;
  export let totalBars: number = 0;
  export let chartType: 'line' | 'candlestick' = 'candlestick';
  export let hoverIndex: number | null = null;
  export let svgWidth: number = 1000;
  export let paddingLeft: number = 20;
  export let paddingRight: number = 88;
  export let chartWidth: number = 892;

  function xAt(idx: number): number {
    if (totalBars <= 1) return paddingLeft;
    if (chartType === 'candlestick') {
      const slot = chartWidth / totalBars;
      return paddingLeft + (idx + 0.5) * slot;
    }
    return paddingLeft + (idx / Math.max(1, totalBars - 1)) * chartWidth;
  }

  $: rsiMaSeries = calculateRSISignalMA(rsiSeries, 14);

  $: latestRsi = (() => {
    for (let i = rsiSeries.length - 1; i >= 0; i--) {
      if (rsiSeries[i] !== null) return rsiSeries[i] as number;
    }
    return null;
  })();

  $: latestRsiMa = (() => {
    for (let i = rsiMaSeries.length - 1; i >= 0; i--) {
      if (rsiMaSeries[i] !== null) return rsiMaSeries[i] as number;
    }
    return null;
  })();

  $: activeRsi =
    hoverIndex !== null && rsiSeries[hoverIndex] !== null
      ? (rsiSeries[hoverIndex] as number)
      : latestRsi;

  $: activeRsiMa =
    hoverIndex !== null && rsiMaSeries[hoverIndex] !== null
      ? (rsiMaSeries[hoverIndex] as number)
      : latestRsiMa;

  $: activeDist =
    hoverIndex !== null && maReversal?.distance[hoverIndex] !== null
      ? (maReversal.distance[hoverIndex] as number)
      : maReversal?.latestDistance ?? null;

  function buildRsiPath(series: (number | null)[]): string {
    const pts: string[] = [];
    for (let i = 0; i < series.length; i++) {
      const v = series[i];
      if (v === null) continue;
      const x = xAt(i);
      const y = 10 + (1 - Math.max(0, Math.min(100, v)) / 100) * 66;
      pts.push(`${pts.length === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`);
    }
    return pts.join(' ');
  }

  $: rsiPathD = buildRsiPath(rsiSeries);
  $: rsiMaPathD = buildRsiPath(rsiMaSeries);

  $: rsiBandTopY = 10 + (1 - 70 / 100) * 66;
  $: rsiBandBottomY = 10 + (1 - 30 / 100) * 66;

  $: revRange = (() => {
    const vals: number[] = [0];
    for (const v of maReversal?.distance || []) if (v !== null) vals.push(v);
    for (const v of maReversal?.extensionMa || []) if (v !== null) vals.push(v);
    const minV = Math.min(...vals);
    const maxV = Math.max(...vals);
    const pad = Math.max(0.25, (maxV - minV) * 0.12);
    return { min: minV - pad, max: maxV + pad };
  })();

  function revY(val: number): number {
    const span = revRange.max - revRange.min || 1;
    return 10 + (1 - (val - revRange.min) / span) * 76;
  }

  $: zeroY = revY(0);
  $: revBarWidth = Math.max(2, Math.min(10, (chartWidth / Math.max(1, totalBars)) * 0.58));

  $: extMaPathD = (() => {
    const arr = maReversal?.extensionMa || [];
    const pts: string[] = [];
    for (let i = 0; i < arr.length; i++) {
      const v = arr[i];
      if (v === null) continue;
      const x = xAt(i);
      const y = revY(v);
      pts.push(`${pts.length === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`);
    }
    return pts.join(' ');
  })();
</script>

{#if (showRSI || showMAReversal) && totalBars >= 3}
  <div class="mt-3 space-y-2.5 border-t border-white/5 pt-3 select-none font-inter">
    {#if showRSI}
      <div class="bg-[#060911]/85 border border-white/5 rounded-xl px-3 py-2.5">
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-3 items-center">
          <div class="lg:col-span-8 min-w-0">
            <div class="flex flex-wrap items-center justify-between gap-2 text-[11px] mb-1.5">
              <div class="flex flex-wrap items-center gap-2">
                <span class="text-slate-200 font-bold">RSI (14)</span>
                {#if activeRsi !== null}
                  <span
                    class={`px-1.5 py-0.5 rounded font-mono tabular-nums font-bold ${
                      activeRsi >= 70
                        ? 'bg-rose-500/15 text-rose-300'
                        : activeRsi <= 30
                        ? 'bg-emerald-500/15 text-emerald-300'
                        : 'bg-sky-500/15 text-sky-300'
                    }`}
                  >
                    {activeRsi.toFixed(2)}
                  </span>
                {/if}
                {#if activeRsiMa !== null}
                  <span class="px-1.5 py-0.5 rounded bg-yellow-500/10 text-yellow-300 font-mono tabular-nums font-bold">
                    MA: {activeRsiMa.toFixed(2)}
                  </span>
                {/if}
                {#if activeRsi !== null}
                  <span class="text-slate-400 text-[10px] font-medium">
                    {activeRsi >= 70
                      ? ($language === 'en' ? 'Overbought' : 'Jenuh Beli')
                      : activeRsi <= 30
                      ? ($language === 'en' ? 'Oversold' : 'Jenuh Jual')
                      : ($language === 'en' ? 'Neutral' : 'Netral')}
                  </span>
                {/if}
              </div>
              <span class="text-[10px] font-mono tabular-nums text-slate-500">OB 70 · Mid 50 · OS 30</span>
            </div>

            <svg viewBox={`0 0 ${svgWidth} 86`} class="w-full h-20 overflow-visible block">
              <rect
                x={paddingLeft}
                y={rsiBandTopY}
                width={svgWidth - paddingLeft - paddingRight}
                height={rsiBandBottomY - rsiBandTopY}
                fill="rgba(148, 163, 184, 0.05)"
              />

              {#each [70, 50, 30] as lvl}
                {@const ly = 10 + (1 - lvl / 100) * 66}
                <line
                  x1={paddingLeft}
                  y1={ly}
                  x2={svgWidth - paddingRight}
                  y2={ly}
                  stroke={lvl === 50 ? '#334155' : '#475569'}
                  stroke-dasharray="3 4"
                  stroke-opacity="0.55"
                />
                <text
                  x={svgWidth - paddingRight + 10}
                  y={ly + 3}
                  fill="#94A3B8"
                  font-size="11"
                  font-family="monospace"
                >
                  {lvl}
                </text>
              {/each}

              {#if rsiMaPathD}
                <path d={rsiMaPathD} fill="none" stroke="#FACC15" stroke-width="1.5" stroke-linecap="round" />
              {/if}

              {#if rsiPathD}
                <path d={rsiPathD} fill="none" stroke="#38BDF8" stroke-width="1.8" stroke-linecap="round" />
              {/if}

              {#if hoverIndex !== null && hoverIndex < totalBars}
                {@const hx = xAt(hoverIndex)}
                <line x1={hx} y1="6" x2={hx} y2="80" stroke="#94A3B8" stroke-dasharray="3 3" stroke-width="1" />
              {/if}
            </svg>
          </div>

          <div class="lg:col-span-4 min-w-0 py-1 text-[11px] space-y-1.5 leading-snug">
            <div class="flex items-center gap-2 text-slate-300">
              <span class="w-2.5 h-2.5 bg-sky-400 shrink-0" aria-hidden="true"></span>
              <span>
                <strong class="text-slate-100">RSI:</strong>
                {$language === 'en' ? 'Buy/sell momentum.' : 'Momentum beli/jual.'}
              </span>
            </div>
            <div class="flex items-center gap-2 text-slate-300">
              <span class="w-2.5 h-2.5 bg-yellow-400 shrink-0" aria-hidden="true"></span>
              <span>
                <strong class="text-slate-100">MA:</strong>
                {$language === 'en' ? 'RSI average line.' : 'Garis rata-rata RSI.'}
              </span>
            </div>
            <div class="flex items-center gap-2 text-slate-300">
              <span class="w-2.5 h-2.5 bg-rose-400 shrink-0" aria-hidden="true"></span>
              <span>
                <strong class="text-slate-100 font-mono tabular-nums">≥ 70:</strong>
                {$language === 'en' ? 'Overbought.' : 'Jenuh beli.'}
              </span>
            </div>
            <div class="flex items-center gap-2 text-slate-300">
              <span class="w-2.5 h-2.5 bg-emerald-400 shrink-0" aria-hidden="true"></span>
              <span>
                <strong class="text-slate-100 font-mono tabular-nums">≤ 30:</strong>
                {$language === 'en' ? 'Oversold.' : 'Jenuh jual.'}
              </span>
            </div>
          </div>
        </div>
      </div>
    {/if}

    {#if showMAReversal && maReversal}
      <div class="bg-[#060911]/85 border border-white/5 rounded-xl px-3 py-2.5">
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-3 items-center">
          <div class="lg:col-span-8 min-w-0">
            <div class="flex flex-wrap items-center justify-between gap-2 text-[11px] mb-1.5">
              <div class="flex flex-wrap items-center gap-2">
                <span class="text-slate-200 font-bold">
                  Moving Average Reversals ({maReversal.maType} {maReversal.maLength})
                </span>
                {#if activeDist !== null}
                  <span
                    class={`px-1.5 py-0.5 rounded font-mono tabular-nums font-bold ${
                      activeDist >= 0 ? 'bg-rose-500/10 text-rose-300' : 'bg-emerald-500/10 text-emerald-300'
                    }`}
                  >
                    {$language === 'en' ? 'Dist:' : 'Jarak:'} {activeDist >= 0 ? '+' : ''}{activeDist.toFixed(2)}%
                  </span>
                {/if}
              </div>
              <span class="text-[10px] font-mono text-slate-500">252-Bar Ext</span>
            </div>

            <svg viewBox={`0 0 ${svgWidth} 96`} class="w-full h-24 overflow-visible block">
              {#each maReversal.distance as _, i}
                {#if maReversal.isHighestExt[i] || maReversal.isLowestExt[i]}
                  {@const x = xAt(i)}
                  <rect
                    x={x - revBarWidth / 2 - 1}
                    y="6"
                    width={revBarWidth + 2}
                    height="84"
                    fill={maReversal.isHighestExt[i] ? 'rgba(128, 0, 0, 0.30)' : 'rgba(6, 182, 212, 0.22)'}
                  />
                {/if}
              {/each}

              <line
                x1={paddingLeft}
                y1={zeroY}
                x2={svgWidth - paddingRight}
                y2={zeroY}
                stroke="#475569"
                stroke-dasharray="3 3"
              />
              <text
                x={svgWidth - paddingRight + 10}
                y={zeroY + 3}
                fill="#94A3B8"
                font-size="11"
                font-family="monospace"
              >
                0%
              </text>

              {#each maReversal.distance as d, i}
                {#if d !== null}
                  {@const x = xAt(i)}
                  {@const barY = revY(d)}
                  {@const topY = Math.min(zeroY, barY)}
                  {@const barH = Math.max(1.5, Math.abs(barY - zeroY))}
                  <rect
                    x={x - revBarWidth / 2}
                    y={topY}
                    width={revBarWidth}
                    height={barH}
                    fill={maReversal.barColors[i] || '#10B981'}
                    rx="1"
                  />
                {/if}
              {/each}

              {#if extMaPathD}
                <path d={extMaPathD} fill="none" stroke="#F59E0B" stroke-width="1.8" stroke-linecap="round" />
              {/if}

              {#if hoverIndex !== null && hoverIndex < totalBars}
                {@const hx = xAt(hoverIndex)}
                <line x1={hx} y1="6" x2={hx} y2="90" stroke="#94A3B8" stroke-dasharray="3 3" stroke-width="1" />
              {/if}
            </svg>
          </div>

          <div class="lg:col-span-4 min-w-0 py-1 text-[11px] space-y-1.5 leading-snug">
            <div class="flex items-center gap-2 text-slate-300">
              <span class="w-2.5 h-2.5 bg-emerald-400 shrink-0" aria-hidden="true"></span>
              <span>
                <strong class="text-slate-100 font-mono tabular-nums">≤ 0%:</strong>
                {$language === 'en' ? 'Near/below MA.' : 'Area wajar.'}
              </span>
            </div>
            <div class="flex items-center gap-2 text-slate-300">
              <span class="w-2.5 h-2.5 bg-rose-500 shrink-0" aria-hidden="true"></span>
              <span>
                <strong class="text-slate-100 font-mono tabular-nums">&gt; 0%:</strong>
                {$language === 'en' ? 'Overextended.' : 'Jauh di atas MA.'}
              </span>
            </div>
            <div class="flex items-center gap-2 text-slate-300">
              <span class="flex items-center gap-1 shrink-0" aria-hidden="true">
                <span class="w-2.5 h-2.5 bg-cyan-400"></span>
                <span class="w-2.5 h-2.5 bg-red-900"></span>
              </span>
              <span>
                <strong class="text-slate-100">{$language === 'en' ? 'Extreme:' : 'Ekstrem:'}</strong>
                {$language === 'en' ? 'Low vs peak zone.' : 'Diskon vs pucuk.'}
              </span>
            </div>
          </div>
        </div>
      </div>
    {/if}
  </div>
{/if}
