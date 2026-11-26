<script lang="ts">
  import { language } from '../../lib/i18n';
  import { TrendUp, TrendDown, Minus, Lightning, ArrowsLeftRight } from 'phosphor-svelte';

  export let matrix: any = null;
  export let catalystName: string = "Macro Release";

  $: bullishList = matrix?.bullish_instruments || [];
  $: bearishList = matrix?.bearish_instruments || [];
  $: neutralList = matrix?.neutral_instruments || [];
</script>

<div class="w-full font-mono mb-8">
  <!-- Section Title & Macro Transmission Context -->
  <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4 pb-3 border-b border-white/5">
    <div>
      <div class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-cyan-500/10 border border-cyan-500/30 text-cyan-300 text-[11px] font-bold uppercase tracking-wider mb-1">
        <ArrowsLeftRight size={13} class="text-cyan-400" />
        <span>{$language === 'en' ? 'Cross-Asset Impact Matrix' : 'Matriks Proyeksi Dampak Lintas Aset'}</span>
      </div>
      <h3 class="subsection-title-dashboard">
        {$language === 'en' ? `Transmission Outlook: ${catalystName}` : `Transmisi Efek: ${catalystName}`}
      </h3>
    </div>
    <div class="text-xs text-slate-400 font-sans">
      {$language === 'en' ? 'Projected directional moves across asset classes based on macro data divergence.' : 'Proyeksi arah instrumen keuangan global pasca rilis data & evaluasi arbitrase.'}
    </div>
  </div>

  <!-- 2-Column Responsive Symmetrical Grid (Hide empty placeholder boxes when pure consolidation) -->
  {#if bullishList.length > 0 || bearishList.length > 0}
  <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
    <!-- Column 1: Bullish Instruments (Diproyeksikan Naik) -->
    <div class="rounded-2xl bg-[#070B12]/90 border border-emerald-500/20 p-4 sm:p-5 shadow-xl shadow-emerald-950/20 flex flex-col justify-between">
      <div>
        <div class="flex items-center justify-between pb-3 mb-3 border-b border-emerald-500/20">
          <div class="flex items-center gap-2">
            <div class="w-7 h-7 rounded-xl bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
              <TrendUp size={16} />
            </div>
            <div>
              <span class="text-xs font-bold text-emerald-400 uppercase tracking-wide">
                {$language === 'en' ? 'Bullish Expansion' : 'Diproyeksikan Naik'}
              </span>
              <span class="text-[10px] text-slate-400 block font-sans">
                {$language === 'en' ? 'Inflow & Reversal Beneficiaries' : 'Aset Penerima Arus Dana Inflow'}
              </span>
            </div>
          </div>
          <span class="px-2 py-0.5 rounded-md bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs font-bold font-mono">
            {bullishList.length} {$language === 'en' ? 'Assets' : 'Aset'}
          </span>
        </div>

        {#if bullishList.length > 0}
          <div class="space-y-3">
            {#each bullishList as item}
              <div class="rounded-xl bg-slate-900/70 border border-white/5 hover:border-emerald-500/40 p-3 transition-all">
                <div class="flex items-center justify-between gap-2 mb-1.5">
                  <div class="flex items-center gap-2">
                    <span class="font-outfit font-extrabold text-sm text-white">{item.ticker}</span>
                    <span class="text-[10px] text-slate-400 font-sans truncate max-w-[120px] sm:max-w-[160px]">{item.name}</span>
                  </div>
                  <div class="flex items-center gap-1.5">
                    <span class="px-2 py-0.5 rounded bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 font-bold text-xs">
                      {item.expected_move}
                    </span>
                    {#if item.target_pips}
                      <span class="text-[10px] px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 font-bold border border-amber-500/30">
                        {item.target_pips}
                      </span>
                    {/if}
                  </div>
                </div>
                <p class="text-[11px] text-slate-300 font-sans leading-relaxed">
                  {item.transmission_reason}
                </p>
                <div class="mt-2 pt-2 border-t border-white/5 flex items-center justify-between text-[10px] text-slate-500">
                  <span class="uppercase tracking-wider font-bold text-slate-400">{item.asset_class}</span>
                  <span class="text-emerald-400 font-bold font-mono">BIAS: BULLISH</span>
                </div>
              </div>
            {/each}
          </div>
        {:else}
          <div class="p-6 text-center text-xs text-slate-500 italic">
            {$language === 'en' ? 'No bullish transmission projected for this setup.' : 'Tidak ada instrumen yang terproyeksi menguat pada skenario ini.'}
          </div>
        {/if}
      </div>
    </div>

    <!-- Column 2: Bearish Instruments (Diproyeksikan Turun) -->
    <div class="rounded-2xl bg-[#070B12]/90 border border-rose-500/20 p-4 sm:p-5 shadow-xl shadow-rose-950/20 flex flex-col justify-between">
      <div>
        <div class="flex items-center justify-between pb-3 mb-3 border-b border-rose-500/20">
          <div class="flex items-center gap-2">
            <div class="w-7 h-7 rounded-xl bg-rose-500/15 border border-rose-500/30 flex items-center justify-center text-rose-400">
              <TrendDown size={16} />
            </div>
            <div>
              <span class="text-xs font-bold text-rose-400 uppercase tracking-wide">
                {$language === 'en' ? 'Bearish Pressure' : 'Diproyeksikan Turun'}
              </span>
              <span class="text-[10px] text-slate-400 block font-sans">
                {$language === 'en' ? 'Outflow & Liquidation Targets' : 'Aset Mengalami Tekanan Outflow'}
              </span>
            </div>
          </div>
          <span class="px-2 py-0.5 rounded-md bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs font-bold font-mono">
            {bearishList.length} {$language === 'en' ? 'Assets' : 'Aset'}
          </span>
        </div>

        {#if bearishList.length > 0}
          <div class="space-y-3">
            {#each bearishList as item}
              <div class="rounded-xl bg-slate-900/70 border border-white/5 hover:border-rose-500/40 p-3 transition-all">
                <div class="flex items-center justify-between gap-2 mb-1.5">
                  <div class="flex items-center gap-2">
                    <span class="font-outfit font-extrabold text-sm text-white">{item.ticker}</span>
                    <span class="text-[10px] text-slate-400 font-sans truncate max-w-[120px] sm:max-w-[160px]">{item.name}</span>
                  </div>
                  <div class="flex items-center gap-1.5">
                    <span class="px-2 py-0.5 rounded bg-rose-500/15 border border-rose-500/30 text-rose-400 font-bold text-xs">
                      {item.expected_move}
                    </span>
                    {#if item.target_pips}
                      <span class="text-[10px] px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 font-bold border border-amber-500/30">
                        {item.target_pips}
                      </span>
                    {/if}
                  </div>
                </div>
                <p class="text-[11px] text-slate-300 font-sans leading-relaxed">
                  {item.transmission_reason}
                </p>
                <div class="mt-2 pt-2 border-t border-white/5 flex items-center justify-between text-[10px] text-slate-500">
                  <span class="uppercase tracking-wider font-bold text-slate-400">{item.asset_class}</span>
                  <span class="text-rose-400 font-bold font-mono">BIAS: BEARISH</span>
                </div>
              </div>
            {/each}
          </div>
        {:else}
          <div class="p-6 text-center text-xs text-slate-500 italic">
            {$language === 'en' ? 'No bearish pressure projected for this setup.' : 'Tidak ada instrumen yang terproyeksi tertekan pada skenario ini.'}
          </div>
        {/if}
      </div>
    </div>
  </div>
  {/if}

  <!-- Neutral / Sideways Range (if present) -->
  {#if neutralList.length > 0}
    <div class="mt-4 rounded-xl bg-slate-900/50 border border-white/5 p-3.5">
      <div class="flex items-center gap-2 mb-2">
        <Minus size={14} class="text-slate-400" />
        <span class="text-xs font-bold text-slate-300 uppercase tracking-wide">
          {$language === 'en' ? 'Neutral / Range-Bound Assets' : 'Aset Bergerak Sideways / Netral'}
        </span>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
        {#each neutralList as item}
          <div class="p-2.5 rounded-lg bg-slate-950/60 border border-white/5 flex items-center justify-between text-xs">
            <span class="font-bold text-white">{item.ticker} ({item.name})</span>
            <span class="text-slate-400 font-mono text-[11px]">{item.expected_move}</span>
          </div>
        {/each}
      </div>
    </div>
  {/if}
</div>
