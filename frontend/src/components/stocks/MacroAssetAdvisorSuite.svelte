<script lang="ts">
  import { onMount } from 'svelte';
  import { language } from '../../lib/i18n';
  import { apiFetchSWR, getSyncCache } from '../../services/apiClient';
  import { ArrowsClockwise, Compass, TrendUp, ShieldCheck } from 'phosphor-svelte';

  export let digests: any[] = [];
  export let isLoading: boolean = true;
  export let onSelectInstrument: (ticker: string) => void = () => {};

  let advisorData: any = null;
  let isRefreshing: boolean = false;
  let errorMsg: string | null = null;
  let horizonFilter: 'ALL' | 'SHORT_TERM' | 'LONG_TERM' = 'ALL';
  let expandedAsset: string | null = null;

  const ASSET_LABELS_ID: Record<string, string> = {
    IDX_EQUITIES: 'Saham IDX',
    US_EQUITIES: 'Saham Global AS',
    GOLD_BULLION: 'Emas (XAU)',
    COMMODITIES: 'Komoditas',
    CRYPTO_BTC: 'Kripto BTC',
    BONDS_CASH: 'Obligasi & Kas',
  };

  const ASSET_LABELS_EN: Record<string, string> = {
    IDX_EQUITIES: 'IDX Equities',
    US_EQUITIES: 'US Equities',
    GOLD_BULLION: 'Gold Bullion',
    COMMODITIES: 'Commodities',
    CRYPTO_BTC: 'Crypto BTC',
    BONDS_CASH: 'Bonds & Cash',
  };

  function formatAssetList(keys: string[] = []): string {
    const map = $language === 'en' ? ASSET_LABELS_EN : ASSET_LABELS_ID;
    if (!keys || keys.length === 0) return $language === 'en' ? 'None' : 'Tidak Ada';
    return keys.map((k) => map[k] || k).join(' · ');
  }

  function actionBadgeLabel(action: string): string {
    switch (String(action || 'WAIT_AND_SEE').toUpperCase()) {
      case 'BUY':
        return $language === 'en' ? 'Buy' : 'Buy / Beli';
      case 'ACCUMULATION':
        return $language === 'en' ? 'Accumulation' : 'Accumulation / Akumulasi';
      case 'BE_CAREFUL':
        return $language === 'en' ? 'Be Careful' : 'Be Careful / Waspada';
      case 'SELL':
        return $language === 'en' ? 'Sell' : 'Sell / Kurangi';
      default:
        return 'Wait & See';
    }
  }

  function actionBadgeClass(action: string): string {
    switch (String(action || 'WAIT_AND_SEE').toUpperCase()) {
      case 'BUY':
        return 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30';
      case 'ACCUMULATION':
        return 'bg-sky-500/15 text-sky-300 border-sky-500/30';
      case 'BE_CAREFUL':
        return 'bg-amber-500/15 text-amber-300 border-amber-500/30';
      case 'SELL':
        return 'bg-rose-500/15 text-rose-300 border-rose-500/30';
      default:
        return 'bg-slate-800 text-slate-300 border-white/10';
    }
  }

  async function loadAdvisor(force: boolean = false) {
    if (!force) {
      const cached = getSyncCache<any>('/api/v1/macro/advisor');
      if (cached && Array.isArray(cached.sub_agent_reports)) {
        advisorData = cached;
        digests = cached.categorized_news_digests || [];
        isLoading = false;
      }
    }

    if (force) isRefreshing = true;
    else if (!advisorData) isLoading = true;
    errorMsg = null;

    try {
      const url = force ? '/api/v1/macro/advisor?force_refresh=true' : '/api/v1/macro/advisor';
      const res = await apiFetchSWR<any>(url, { forceRefresh: force });
      if (res && Array.isArray(res.sub_agent_reports)) {
        advisorData = res;
        digests = res.categorized_news_digests || [];
      } else if (!advisorData) {
        errorMsg = $language === 'en'
          ? 'Unable to load AI Expert multi-asset analysis.'
          : 'Gagal memuat analisis AI Expert lintas aset.';
      }
    } catch (err: any) {
      if (!advisorData) {
        errorMsg = err?.message || ($language === 'en' ? 'Network error loading advisor.' : 'Terjadi kendala koneksi saat memuat data.');
      }
    } finally {
      isLoading = false;
      isRefreshing = false;
    }
  }

  onMount(() => {
    loadAdvisor(false);
  });
</script>

<section class="bg-[#0A0E17] border border-white/5 rounded-2xl p-5 sm:p-6 shadow-xl font-inter space-y-6">
  <!-- Header & Sync Control -->
  <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-white/5 pb-4">
    <div class="flex items-center gap-3">
      <div class="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400 shrink-0">
        <Compass size={20} />
      </div>
      <div>
        <h2 class="text-lg sm:text-xl font-outfit font-bold text-white tracking-tight">
          {$language === 'en'
            ? 'Cross-Asset Macro & Commodity AI Advisor'
            : 'Keputusan Investasi Lintas Aset (Makro & Komoditas)'}
        </h2>
        <p class="text-xs text-slate-400 mt-0.5">
          {$language === 'en'
            ? 'Powered by Hermes AI · Daily 06:15 WIB Sync · 6 Sector Sub-Agents + RSI, MA Reversals & SMC S&R'
            : 'Ditenagai Hermes AI · Sinkronisasi Harian 06:15 WIB · 6 Sub-Agent Sektor + RSI, MA Reversals & SMC S&R'}
        </p>
      </div>
    </div>

    <div class="flex items-center gap-2 self-start sm:self-auto">
      {#if advisorData}
        <span class="px-3 py-1.5 rounded-xl bg-[#060911] border border-white/10 text-[11px] font-mono font-semibold text-slate-200">
          {$language === 'en' ? advisorData.macro_regime_label_en : advisorData.macro_regime_label_id}
        </span>
      {/if}
      <button
        type="button"
        on:click={() => loadAdvisor(true)}
        disabled={isRefreshing}
        title={$language === 'en' ? 'Refresh AI Analysis' : 'Perbarui Analisis AI'}
        class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-slate-900 hover:bg-slate-800 text-slate-200 border border-white/10 transition-all cursor-pointer disabled:opacity-50"
      >
        <ArrowsClockwise size={14} class={isRefreshing ? 'animate-spin text-emerald-400' : ''} />
        <span>{$language === 'en' ? 'Refresh' : 'Perbarui'}</span>
      </button>
    </div>
  </div>

  {#if errorMsg && !advisorData}
    <div class="rounded-xl bg-[#060911] border border-rose-500/20 p-4 text-xs text-rose-300">
      {errorMsg}
    </div>
  {:else if isLoading && !advisorData}
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <div class="h-44 rounded-xl bg-[#060911]/80 border border-white/5 animate-pulse"></div>
      <div class="h-44 rounded-xl bg-[#060911]/80 border border-white/5 animate-pulse"></div>
    </div>
  {:else if advisorData}
    <!-- Hermes Macro News Synthesis Strip -->
    <div class="bg-[#060911]/80 border border-white/5 rounded-xl px-4 py-3 text-xs text-slate-300 leading-relaxed">
      <span class="text-amber-400 font-mono font-bold mr-1.5">
        {$language === 'en' ? 'Macro Synthesis:' : 'Sintesis Makro:'}
      </span>
      <span>{$language === 'en' ? advisorData.macro_news_synthesis_en : advisorData.macro_news_synthesis_id}</span>
    </div>

    <!-- Dual-Horizon AI Expert Recommendation Cards -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
      {#each [advisorData.short_term_decision, advisorData.long_term_decision] as dec}
        {#if dec}
          <div class="bg-[#060911]/90 border border-white/5 rounded-xl p-4 sm:p-5 flex flex-col justify-between gap-3">
            <div>
              <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
                <div class="flex items-center gap-2 text-xs font-mono font-bold text-slate-300 uppercase tracking-wider">
                  {#if dec.horizon === 'SHORT_TERM'}
                    <TrendUp size={15} class="text-sky-400" />
                  {:else}
                    <ShieldCheck size={15} class="text-emerald-400" />
                  {/if}
                  <span>{$language === 'en' ? dec.horizon_label_en : dec.horizon_label_id}</span>
                </div>
              </div>

              <div class="flex flex-wrap items-center gap-2 mb-3">
                <span class="text-xs font-semibold text-slate-300">
                  {$language === 'en' ? 'AI Expert Recommendation:' : 'Rekomendasi AI Expert:'}
                </span>
                <span class={`px-2.5 py-1 rounded-lg text-xs font-mono font-bold border ${actionBadgeClass(dec.headline_action)}`}>
                  {actionBadgeLabel(dec.headline_action)}
                </span>
              </div>

              <div class="space-y-1.5 text-xs mb-3">
                <div class="flex flex-wrap gap-1.5">
                  <span class="text-slate-500 min-w-[130px]">
                    {$language === 'en' ? 'Primary Focus:' : 'Prioritas Utama:'}
                  </span>
                  <span class="text-emerald-300 font-semibold">{formatAssetList(dec.primary_asset_classes)}</span>
                </div>
                <div class="flex flex-wrap gap-1.5">
                  <span class="text-slate-500 min-w-[130px]">
                    {$language === 'en' ? 'Accumulate Dips:' : 'Akumulasi Koreksi:'}
                  </span>
                  <span class="text-sky-300 font-semibold">{formatAssetList(dec.accumulate_on_weakness_classes)}</span>
                </div>
                <div class="flex flex-wrap gap-1.5">
                  <span class="text-slate-500 min-w-[130px]">
                    {$language === 'en' ? 'Cautious / Avoid:' : 'Waspada / Hindari:'}
                  </span>
                  <span class="text-amber-300 font-semibold">{formatAssetList(dec.cautious_or_avoid_classes)}</span>
                </div>
              </div>

              <p class="text-xs text-slate-300 leading-relaxed">
                {$language === 'en' ? dec.tactical_guidance_en : dec.tactical_guidance_id}
              </p>
            </div>

            {#if dec.key_catalysts && dec.key_catalysts.length > 0}
              <div class="pt-2.5 border-t border-white/5 text-[11px] font-mono text-slate-400">
                <span class="text-slate-500">{$language === 'en' ? 'Catalysts:' : 'Katalis:'}</span>
                {dec.key_catalysts.join(' · ')}
              </div>
            {/if}
          </div>
        {/if}
      {/each}
    </div>

    <!-- Current vs Forecast Macro & Commodity Strip -->
    {#if advisorData.current_vs_forecast && advisorData.current_vs_forecast.length > 0}
      <div>
        <div class="text-[11px] font-mono font-bold uppercase tracking-wider text-slate-400 mb-2.5">
          {$language === 'en' ? 'Current vs Forecast Telemetry' : 'Radar Kondisi Saat Ini vs Proyeksi'}
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {#each advisorData.current_vs_forecast as item}
            <div class="bg-[#060911]/85 border border-white/5 rounded-xl p-3.5">
              <div class="text-xs font-bold text-white mb-1.5">
                {$language === 'en' ? item.label_en : item.label_id}
              </div>
              <div class="text-[11px] font-mono text-slate-300">
                <span class="text-slate-500">{$language === 'en' ? 'Now:' : 'Kini:'}</span>
                <span class="font-semibold text-white">{item.current_display}</span>
              </div>
              <div class="text-[11px] font-mono text-amber-300 mt-0.5">
                <span class="text-slate-500">{$language === 'en' ? 'Est:' : 'Proyeksi:'}</span>
                <span>{item.forecast_display}</span>
              </div>
              <p class="text-[11px] text-slate-400 mt-2 leading-snug">
                {$language === 'en' ? item.impact_note_en : item.impact_note_id}
              </p>
            </div>
          {/each}
        </div>
      </div>
    {/if}

    <!-- 6 Sector & Index Sub-Agents Grid -->
    <div>
      <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div class="text-[11px] font-mono font-bold uppercase tracking-wider text-slate-400">
          {$language === 'en' ? '6 Sector & Asset-Class Sub-Agents' : 'Analisis 6 Sub-Agent Sektor & Kelas Aset'}
        </div>
        <div class="flex items-center gap-1.5 text-xs">
          {#each [
            { key: 'ALL', labelId: 'Semua', labelEn: 'All' },
            { key: 'SHORT_TERM', labelId: 'Fokus Jangka Pendek', labelEn: 'Short-Term View' },
            { key: 'LONG_TERM', labelId: 'Fokus Jangka Panjang', labelEn: 'Long-Term View' },
          ] as tab}
            <button
              type="button"
              on:click={() => (horizonFilter = tab.key as any)}
              class={`px-2.5 py-1 rounded-lg font-semibold border transition-all cursor-pointer ${
                horizonFilter === tab.key
                  ? 'bg-[#E1242E] text-white border-[#E1242E]'
                  : 'bg-[#060911] text-slate-400 border-white/5 hover:text-white'
              }`}
            >
              {$language === 'en' ? tab.labelEn : tab.labelId}
            </button>
          {/each}
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {#each advisorData.sub_agent_reports as rep}
          {@const activeDecision =
            horizonFilter === 'SHORT_TERM'
              ? rep.short_term_decision
              : horizonFilter === 'LONG_TERM'
              ? rep.long_term_decision
              : rep.index_decision}
          {@const isExpanded = expandedAsset === rep.asset_class}
          <div class="bg-[#060911]/85 border border-white/5 rounded-xl p-4 flex flex-col justify-between gap-3">
            <div>
              <div class="flex items-start justify-between gap-2 mb-2">
                <div>
                  <h3 class="text-sm font-outfit font-bold text-white">
                    {$language === 'en' ? rep.display_name_en : rep.display_name_id}
                  </h3>
                  <div class="text-[10px] font-mono text-slate-500 mt-0.5">
                    {$language === 'en' ? 'Benchmark:' : 'Acuan:'} {rep.benchmark_ticker}
                    {#if rep.source_conclusion_ref === '/api/v1/idx/macro-subagent'}
                      · IHSG Endpoint
                    {/if}
                  </div>
                </div>
                <span class={`px-2 py-0.5 rounded-lg text-[10px] font-mono font-bold border whitespace-nowrap ${actionBadgeClass(activeDecision)}`}>
                  {actionBadgeLabel(activeDecision)}
                </span>
              </div>

              <!-- Horizon Decision Comparison Pills -->
              <div class="flex flex-wrap items-center gap-1.5 mb-2.5 text-[10px] font-mono">
                <span class="px-2 py-0.5 rounded bg-slate-900 border border-white/5 text-slate-300">
                  ST: <strong class="text-white">{rep.short_term_decision}</strong>
                </span>
                <span class="px-2 py-0.5 rounded bg-slate-900 border border-white/5 text-slate-300">
                  LT: <strong class="text-white">{rep.long_term_decision}</strong>
                </span>
              </div>

              <!-- Technical Indicators Snapshot (RSI, MA Reversal, MindRisk SMC S&R) -->
              {#if rep.technical_summary}
                <div class="rounded-lg bg-slate-950/75 border border-white/5 px-2.5 py-2 mb-2.5 text-[10px] font-mono space-y-1">
                  <div class="flex items-center justify-between text-slate-300">
                    <span>RSI(14): <strong>{rep.technical_summary.rsi_14.toFixed(1)}</strong></span>
                    <span>
                      MA(21):
                      <strong class={rep.technical_summary.ma_distance_pct >= 0 ? 'text-amber-300' : 'text-emerald-300'}>
                        {rep.technical_summary.ma_distance_pct >= 0 ? '+' : ''}{rep.technical_summary.ma_distance_pct.toFixed(2)}%
                      </strong>
                    </span>
                  </div>
                  <div class="text-slate-400 truncate" title={rep.technical_summary.liquidity_note}>
                    SMC: {rep.technical_summary.smc_bias}
                    {#if rep.technical_summary.nearest_fresh_support}
                      · Sup {rep.technical_summary.nearest_fresh_support}
                    {/if}
                  </div>
                </div>
              {/if}

              <p class="text-xs text-slate-300 leading-relaxed">
                {$language === 'en' ? rep.reasoning_en : rep.reasoning_id}
              </p>

              {#if isExpanded}
                <div class="mt-2.5 pt-2.5 border-t border-white/5 text-[11px] text-slate-400 space-y-1">
                  <div>
                    <strong class="text-slate-300">{$language === 'en' ? 'Current Signal:' : 'Kondisi Terkini:'}</strong>
                    {$language === 'en' ? rep.current_signal_en : rep.current_signal_id}
                  </div>
                  <div>
                    <strong class="text-slate-300">{$language === 'en' ? 'Forecast:' : 'Proyeksi:'}</strong>
                    {$language === 'en' ? rep.forecast_outlook_en : rep.forecast_outlook_id}
                  </div>
                </div>
              {/if}
            </div>

            <div class="flex items-center justify-between gap-2 pt-2 border-t border-white/5">
              <div class="flex flex-wrap gap-1">
                {#each rep.example_instruments || [] as inst}
                  <button
                    type="button"
                    on:click={() => onSelectInstrument(inst)}
                    class="px-2 py-0.5 rounded bg-slate-900 hover:bg-slate-800 border border-white/10 text-[10px] font-mono text-slate-300 hover:text-white cursor-pointer transition-colors"
                  >
                    {inst}
                  </button>
                {/each}
              </div>
              <button
                type="button"
                on:click={() => (expandedAsset = isExpanded ? null : rep.asset_class)}
                class="text-[10px] font-mono text-slate-400 hover:text-white cursor-pointer shrink-0"
              >
                {isExpanded ? ($language === 'en' ? 'Less' : 'Ringkas') : ($language === 'en' ? 'Details' : 'Detail')}
              </button>
            </div>
          </div>
        {/each}
      </div>
    </div>
  {/if}
</section>
