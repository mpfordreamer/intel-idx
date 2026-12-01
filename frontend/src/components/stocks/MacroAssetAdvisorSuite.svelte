<script lang="ts">
  import { onMount } from 'svelte';
  import { language } from '../../lib/i18n';
  import { apiFetchSWR, getSyncCache } from '../../services/apiClient';
  import CategorizedNewsSummarySection from './CategorizedNewsSummarySection.svelte';
  import {
    ArrowsClockwise,
    SlidersHorizontal,
    ArrowUp,
    ArrowDown,
    Eye,
    EyeSlash,
    Bank,
    TrendUp,
    ShieldCheck,
  } from 'phosphor-svelte';

  export let onSelectInstrument: (ticker: string) => void = () => {};

  type HomeBlockId = 'verdict' | 'telemetry' | 'subagents' | 'news';
  interface HomeLayoutPrefs {
    order: HomeBlockId[];
    hidden: Record<HomeBlockId, boolean>;
    columns: 1 | 2 | 3;
    compact: boolean;
  }

  const STORAGE_KEY = 'home_layout_prefs_v1';
  const DEFAULT_PREFS: HomeLayoutPrefs = {
    order: ['verdict', 'telemetry', 'subagents', 'news'],
    hidden: { verdict: false, telemetry: false, subagents: false, news: false },
    columns: 3,
    compact: false,
  };

  let layoutPrefs: HomeLayoutPrefs = { ...DEFAULT_PREFS, hidden: { ...DEFAULT_PREFS.hidden }, order: [...DEFAULT_PREFS.order] };
  let showCustomizePanel: boolean = false;

  let advisorData: any = null;
  let isLoading: boolean = true;
  let isRefreshing: boolean = false;
  let errorMsg: string | null = null;
  let horizonFilter: 'ALL' | 'SHORT_TERM' | 'LONG_TERM' = 'ALL';
  let expandedAsset: string | null = null;

  const ASSET_LOGOS: Record<string, string> = {
    IDX_EQUITIES: '/assets/logos/idx-logo.webp',
    US_EQUITIES: '/assets/logos/snp500-logo.webp',
    GOLD_BULLION: '/assets/logos/xau.webp',
    COMMODITIES: '/assets/logos/cme-group.webp',
    CRYPTO_BTC: '/assets/logos/btc.webp',
  };

  const ASSET_LABELS_ID: Record<string, string> = {
    IDX_EQUITIES: 'Saham IDX',
    US_EQUITIES: 'US Equities',
    GOLD_BULLION: 'Emas XAU',
    COMMODITIES: 'Komoditas',
    CRYPTO_BTC: 'Bitcoin BTC',
    BONDS_CASH: 'Obligasi & Kas',
  };

  const ASSET_LABELS_EN: Record<string, string> = {
    IDX_EQUITIES: 'IDX Equities',
    US_EQUITIES: 'US Equities',
    GOLD_BULLION: 'Gold XAU',
    COMMODITIES: 'Commodities',
    CRYPTO_BTC: 'Bitcoin BTC',
    BONDS_CASH: 'Bonds & Cash',
  };

  const BLOCK_LABELS_ID: Record<HomeBlockId, string> = {
    verdict: 'Rekomendasi AI Expert',
    telemetry: 'Makro Kini vs Proyeksi',
    subagents: '6 Sub-Agent Sektor',
    news: '6 Kategori Berita',
  };

  const BLOCK_LABELS_EN: Record<HomeBlockId, string> = {
    verdict: 'AI Expert Verdict',
    telemetry: 'Current vs Forecast',
    subagents: '6 Sector Sub-Agents',
    news: '6 News Categories',
  };

  function persistPrefs(next: HomeLayoutPrefs) {
    layoutPrefs = next;
    if (typeof window !== 'undefined') {
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      } catch {}
    }
  }

  function loadPrefs() {
    if (typeof window === 'undefined') return;
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw);
      const validIds: HomeBlockId[] = ['verdict', 'telemetry', 'subagents', 'news'];
      const order: HomeBlockId[] = Array.isArray(parsed?.order)
        ? parsed.order.filter((id: any) => validIds.includes(id))
        : [...DEFAULT_PREFS.order];
      for (const id of validIds) {
        if (!order.includes(id)) order.push(id);
      }
      layoutPrefs = {
        order,
        hidden: { ...DEFAULT_PREFS.hidden, ...(parsed?.hidden || {}) },
        columns: [1, 2, 3].includes(parsed?.columns) ? parsed.columns : 3,
        compact: Boolean(parsed?.compact),
      };
    } catch {}
  }

  function moveBlock(id: HomeBlockId, dir: -1 | 1) {
    const idx = layoutPrefs.order.indexOf(id);
    const target = idx + dir;
    if (idx === -1 || target < 0 || target >= layoutPrefs.order.length) return;
    const nextOrder = [...layoutPrefs.order];
    [nextOrder[idx], nextOrder[target]] = [nextOrder[target], nextOrder[idx]];
    persistPrefs({ ...layoutPrefs, order: nextOrder });
  }

  function toggleBlock(id: HomeBlockId) {
    persistPrefs({
      ...layoutPrefs,
      hidden: { ...layoutPrefs.hidden, [id]: !layoutPrefs.hidden[id] },
    });
  }

  function setColumns(cols: 1 | 2 | 3) {
    persistPrefs({ ...layoutPrefs, columns: cols });
  }

  function toggleCompact() {
    persistPrefs({ ...layoutPrefs, compact: !layoutPrefs.compact });
  }

  function resetLayout() {
    persistPrefs({
      order: [...DEFAULT_PREFS.order],
      hidden: { ...DEFAULT_PREFS.hidden },
      columns: 3,
      compact: false,
    });
  }

  function formatAssetList(keys: string[] = []): string {
    const map = $language === 'en' ? ASSET_LABELS_EN : ASSET_LABELS_ID;
    if (!keys || keys.length === 0) return '-';
    return keys.map((k) => map[k] || k).join(' · ');
  }

  function actionBadgeLabel(action: string): string {
    switch (String(action || 'WAIT_AND_SEE').toUpperCase()) {
      case 'BUY':
        return 'BUY';
      case 'ACCUMULATION':
        return 'ACCUMULATION';
      case 'BE_CAREFUL':
        return 'BE CAREFUL';
      case 'SELL':
        return 'SELL';
      default:
        return 'WAIT & SEE';
    }
  }

  function actionBadgeClass(action: string): string {
    switch (String(action || 'WAIT_AND_SEE').toUpperCase()) {
      case 'BUY':
        return 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35';
      case 'ACCUMULATION':
        return 'bg-sky-500/15 text-sky-300 border-sky-500/35';
      case 'BE_CAREFUL':
        return 'bg-amber-500/15 text-amber-300 border-amber-500/35';
      case 'SELL':
        return 'bg-rose-500/15 text-rose-300 border-rose-500/35';
      default:
        return 'bg-slate-800 text-slate-300 border-white/15';
    }
  }

  $: subGridClass =
    layoutPrefs.columns === 1
      ? 'grid-cols-1'
      : layoutPrefs.columns === 2
      ? 'grid-cols-1 md:grid-cols-2'
      : 'grid-cols-1 md:grid-cols-2 lg:grid-cols-3';

  async function loadAdvisor(force: boolean = false) {
    if (!force) {
      const cached = getSyncCache<any>('/api/v1/macro/advisor');
      if (cached && Array.isArray(cached.sub_agent_reports)) {
        advisorData = cached;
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
      } else if (!advisorData) {
        errorMsg = $language === 'en' ? 'Unable to load advisor data.' : 'Gagal memuat data advisor.';
      }
    } catch (err: any) {
      if (!advisorData) {
        errorMsg = err?.message || ($language === 'en' ? 'Connection error.' : 'Kendala koneksi.');
      }
    } finally {
      isLoading = false;
      isRefreshing = false;
    }
  }

  onMount(() => {
    loadPrefs();
    loadAdvisor(false);
  });
</script>

<div class={`w-full font-inter ${layoutPrefs.compact ? 'space-y-3' : 'space-y-4'}`}>
  <!-- Top Sharp Control Bar -->
  <div class="bg-[#0A0E17] border border-white/10 rounded-md px-4 py-3 flex flex-wrap items-center justify-between gap-3">
    <div class="flex items-center gap-2.5 flex-wrap">
      <h2 class="text-base sm:text-lg font-outfit font-bold text-white tracking-tight">
        {$language === 'en' ? 'Cross-Asset AI Advisor' : 'Keputusan Investasi Lintas Aset'}
      </h2>
      {#if advisorData}
        <span class="px-2 py-0.5 rounded bg-[#060911] border border-white/10 text-[11px] font-mono text-slate-200">
          {$language === 'en' ? advisorData.macro_regime_label_en : advisorData.macro_regime_label_id}
        </span>
      {/if}
    </div>

    <div class="flex items-center gap-1.5">
      <button
        type="button"
        on:click={() => (showCustomizePanel = !showCustomizePanel)}
        aria-label={$language === 'en' ? 'Customize layout' : 'Atur tata letak'}
        title={$language === 'en' ? 'Customize layout' : 'Atur tata letak'}
        class={`w-8 h-8 rounded flex items-center justify-center border transition-colors cursor-pointer ${
          showCustomizePanel
            ? 'bg-[#E1242E] text-white border-[#E1242E]'
            : 'bg-[#060911] text-slate-300 hover:text-white border-white/10 hover:bg-slate-800'
        }`}
      >
        <SlidersHorizontal size={15} />
      </button>

      <button
        type="button"
        on:click={() => loadAdvisor(true)}
        disabled={isRefreshing}
        aria-label={$language === 'en' ? 'Refresh AI analysis' : 'Perbarui analisis'}
        title={$language === 'en' ? 'Refresh AI analysis' : 'Perbarui analisis'}
        class="w-8 h-8 rounded flex items-center justify-center bg-[#060911] hover:bg-slate-800 text-slate-300 hover:text-white border border-white/10 transition-colors cursor-pointer disabled:opacity-50"
      >
        <ArrowsClockwise size={15} class={isRefreshing ? 'animate-spin text-emerald-400' : ''} />
      </button>
    </div>
  </div>

  <!-- Flexible Layout Customizer Strip -->
  {#if showCustomizePanel}
    <div class="bg-[#0A0E17] border border-white/15 rounded-md p-3.5 space-y-3 text-xs font-mono">
      <div class="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-white/10">
        <span class="text-white font-bold">
          {$language === 'en' ? 'Layout Settings' : 'Pengaturan Tata Letak'}
        </span>
        <div class="flex flex-wrap items-center gap-1.5">
          {#each [1, 2, 3] as col}
            <button
              type="button"
              on:click={() => setColumns(col as 1 | 2 | 3)}
              class={`px-2 py-0.5 rounded border cursor-pointer ${
                layoutPrefs.columns === col
                  ? 'bg-[#E1242E] text-white border-[#E1242E] font-bold'
                  : 'bg-[#060911] text-slate-400 border-white/10 hover:text-white'
              }`}
            >
              {col} {$language === 'en' ? 'Col' : 'Kol'}
            </button>
          {/each}
          <button
            type="button"
            on:click={toggleCompact}
            class={`px-2 py-0.5 rounded border cursor-pointer ${
              layoutPrefs.compact
                ? 'bg-sky-500/20 text-sky-300 border-sky-500/40 font-bold'
                : 'bg-[#060911] text-slate-400 border-white/10 hover:text-white'
            }`}
          >
            {layoutPrefs.compact ? 'Compact' : 'Standard'}
          </button>
          <button
            type="button"
            on:click={resetLayout}
            class="px-2 py-0.5 rounded border border-white/10 bg-[#060911] text-slate-300 hover:text-white cursor-pointer"
          >
            Reset
          </button>
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
        {#each layoutPrefs.order as blockId, idx}
          {@const isHidden = layoutPrefs.hidden[blockId]}
          <div class="flex items-center justify-between gap-2 bg-[#060911] border border-white/10 rounded px-2.5 py-1.5">
            <span class={isHidden ? 'text-slate-500 line-through truncate' : 'text-slate-200 truncate'}>
              {$language === 'en' ? BLOCK_LABELS_EN[blockId] : BLOCK_LABELS_ID[blockId]}
            </span>
            <div class="flex items-center gap-1 shrink-0">
              <button
                type="button"
                disabled={idx === 0}
                on:click={() => moveBlock(blockId, -1)}
                aria-label="Move up"
                class="p-1 rounded bg-slate-900 text-slate-400 hover:text-white disabled:opacity-30 cursor-pointer"
              >
                <ArrowUp size={12} />
              </button>
              <button
                type="button"
                disabled={idx === layoutPrefs.order.length - 1}
                on:click={() => moveBlock(blockId, 1)}
                aria-label="Move down"
                class="p-1 rounded bg-slate-900 text-slate-400 hover:text-white disabled:opacity-30 cursor-pointer"
              >
                <ArrowDown size={12} />
              </button>
              <button
                type="button"
                on:click={() => toggleBlock(blockId)}
                aria-label="Toggle visibility"
                class={`p-1 rounded cursor-pointer ${isHidden ? 'bg-slate-900 text-slate-500' : 'bg-slate-900 text-emerald-400'}`}
              >
                {#if isHidden}
                  <EyeSlash size={12} />
                {:else}
                  <Eye size={12} />
                {/if}
              </button>
            </div>
          </div>
        {/each}
      </div>
    </div>
  {/if}

  {#if errorMsg && !advisorData}
    <div class="bg-[#0A0E17] border border-rose-500/30 rounded-md p-4 text-xs font-mono text-rose-300">
      {errorMsg}
    </div>
  {:else if isLoading && !advisorData}
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-3">
      <div class="h-32 rounded-md bg-[#0A0E17] border border-white/10 animate-pulse"></div>
      <div class="h-32 rounded-md bg-[#0A0E17] border border-white/10 animate-pulse"></div>
    </div>
  {:else if advisorData}
    {#each layoutPrefs.order as blockId (blockId)}
      {#if !layoutPrefs.hidden[blockId]}
        {#if blockId === 'verdict'}
          <!-- Block: AI Expert Recommendation (Short-Term & Long-Term) -->
          <section class="grid grid-cols-1 lg:grid-cols-2 gap-3">
            {#each [advisorData.short_term_decision, advisorData.long_term_decision] as dec}
              {#if dec}
                <div class={`bg-[#0A0E17] border border-white/10 rounded-md flex flex-col justify-between gap-2.5 ${layoutPrefs.compact ? 'p-3.5' : 'p-4'}`}>
                  <div class="flex items-center justify-between gap-2 border-b border-white/10 pb-2">
                    <div class="flex items-center gap-2 text-xs font-mono font-bold text-slate-300 uppercase">
                      {#if dec.horizon === 'SHORT_TERM'}
                        <TrendUp size={15} class="text-sky-400" />
                      {:else}
                        <ShieldCheck size={15} class="text-emerald-400" />
                      {/if}
                      <span>{$language === 'en' ? dec.horizon_label_en : dec.horizon_label_id}</span>
                    </div>
                    <div class="flex items-center gap-2">
                      <span class="text-[11px] font-semibold text-slate-400">
                        {$language === 'en' ? 'AI Expert Recommendation:' : 'Rekomendasi AI Expert:'}
                      </span>
                      <span class={`px-2 py-0.5 rounded text-[11px] font-mono font-bold border ${actionBadgeClass(dec.headline_action)}`}>
                        {actionBadgeLabel(dec.headline_action)}
                      </span>
                    </div>
                  </div>

                  <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs font-mono">
                    <div class="bg-[#060911] border border-white/10 rounded px-2.5 py-2">
                      <div class="text-[10px] text-slate-500 mb-0.5">{$language === 'en' ? 'PRIMARY' : 'UTAMA'}</div>
                      <div class="text-emerald-300 font-semibold truncate" title={formatAssetList(dec.primary_asset_classes)}>
                        {formatAssetList(dec.primary_asset_classes)}
                      </div>
                    </div>
                    <div class="bg-[#060911] border border-white/10 rounded px-2.5 py-2">
                      <div class="text-[10px] text-slate-500 mb-0.5">{$language === 'en' ? 'ACCUMULATE' : 'AKUMULASI'}</div>
                      <div class="text-sky-300 font-semibold truncate" title={formatAssetList(dec.accumulate_on_weakness_classes)}>
                        {formatAssetList(dec.accumulate_on_weakness_classes)}
                      </div>
                    </div>
                    <div class="bg-[#060911] border border-white/10 rounded px-2.5 py-2">
                      <div class="text-[10px] text-slate-500 mb-0.5">{$language === 'en' ? 'AVOID' : 'WASPADA'}</div>
                      <div class="text-amber-300 font-semibold truncate" title={formatAssetList(dec.cautious_or_avoid_classes)}>
                        {formatAssetList(dec.cautious_or_avoid_classes)}
                      </div>
                    </div>
                  </div>

                  {#if dec.key_catalysts && dec.key_catalysts.length > 0}
                    <div class="text-[11px] font-mono text-slate-400 truncate">
                      <span class="text-slate-500 mr-1">{$language === 'en' ? 'Catalyst:' : 'Katalis:'}</span>
                      {dec.key_catalysts.join(' · ')}
                    </div>
                  {/if}
                </div>
              {/if}
            {/each}
          </section>
        {:else if blockId === 'telemetry' && advisorData.current_vs_forecast?.length > 0}
          <!-- Block: Current vs Forecast Telemetry Strip -->
          <section class="grid grid-cols-2 lg:grid-cols-4 gap-3">
            {#each advisorData.current_vs_forecast as item}
              <div class={`bg-[#0A0E17] border border-white/10 rounded-md font-mono ${layoutPrefs.compact ? 'p-3' : 'p-3.5'}`}>
                <div class="text-[11px] font-sans font-bold text-slate-300 truncate mb-1">
                  {$language === 'en' ? item.label_en : item.label_id}
                </div>
                <div class="text-sm font-bold text-white tabular-nums truncate">
                  {item.current_display}
                </div>
                <div class="text-[11px] text-amber-300 tabular-nums truncate mt-0.5">
                  Est: {item.forecast_display}
                </div>
              </div>
            {/each}
          </section>
        {:else if blockId === 'subagents'}
          <!-- Block: 6 Sector & Asset-Class Sub-Agents -->
          <section class={`bg-[#0A0E17] border border-white/10 rounded-md ${layoutPrefs.compact ? 'p-3.5' : 'p-4 sm:p-5'}`}>
            <div class="flex flex-wrap items-center justify-between gap-2 pb-3 mb-3 border-b border-white/10">
              <span class="text-xs font-mono font-bold uppercase tracking-wider text-slate-300">
                {$language === 'en' ? 'Sector & Asset-Class Sub-Agents' : 'Sub-Agent Sektor & Kelas Aset'}
              </span>
              <div class="flex items-center gap-1 text-[11px]">
                {#each [
                  { key: 'ALL', labelId: 'Semua', labelEn: 'All' },
                  { key: 'SHORT_TERM', labelId: 'Jangka Pendek', labelEn: 'Short-Term' },
                  { key: 'LONG_TERM', labelId: 'Jangka Panjang', labelEn: 'Long-Term' },
                ] as tab}
                  <button
                    type="button"
                    on:click={() => (horizonFilter = tab.key as any)}
                    class={`px-2.5 py-1 rounded font-semibold border transition-colors cursor-pointer ${
                      horizonFilter === tab.key
                        ? 'bg-[#E1242E] text-white border-[#E1242E]'
                        : 'bg-[#060911] text-slate-400 border-white/10 hover:text-white'
                    }`}
                  >
                    {$language === 'en' ? tab.labelEn : tab.labelId}
                  </button>
                {/each}
              </div>
            </div>

            <div class={`grid ${subGridClass} gap-3`}>
              {#each advisorData.sub_agent_reports as rep}
                {@const activeDecision =
                  horizonFilter === 'SHORT_TERM'
                    ? rep.short_term_decision
                    : horizonFilter === 'LONG_TERM'
                    ? rep.long_term_decision
                    : rep.index_decision}
                {@const isExpanded = expandedAsset === rep.asset_class}
                {@const logoSrc = ASSET_LOGOS[rep.asset_class]}

                <div class={`bg-[#060911] border border-white/10 rounded flex flex-col justify-between gap-2.5 ${layoutPrefs.compact ? 'p-3' : 'p-3.5'}`}>
                  <div>
                    <div class="flex items-center justify-between gap-2 mb-2.5">
                      <div class="flex items-center gap-2 min-w-0">
                        {#if logoSrc}
                          <img
                            src={logoSrc}
                            alt={rep.benchmark_ticker}
                            class="w-7 h-7 rounded bg-[#0A0E17] border border-white/10 p-0.5 object-contain shrink-0"
                          />
                        {:else}
                          <div class="w-7 h-7 rounded bg-[#0A0E17] border border-white/10 flex items-center justify-center text-sky-400 shrink-0">
                            <Bank size={15} weight="bold" />
                          </div>
                        {/if}
                        <div class="min-w-0">
                          <h3 class="text-sm font-outfit font-bold text-white truncate">
                            {$language === 'en' ? rep.display_name_en : rep.display_name_id}
                          </h3>
                          <div class="text-[10px] font-mono text-slate-500">
                            {rep.benchmark_ticker}
                          </div>
                        </div>
                      </div>
                      <span class={`px-2 py-0.5 rounded text-[10px] font-mono font-bold border shrink-0 ${actionBadgeClass(activeDecision)}`}>
                        {actionBadgeLabel(activeDecision)}
                      </span>
                    </div>

                    <!-- Sharp Telemetry Row -->
                    <div class="grid grid-cols-4 gap-1 bg-[#0A0E17] border border-white/5 rounded px-2 py-1.5 text-[10px] font-mono tabular-nums text-center">
                      <div>
                        <span class="text-slate-500 block">ST</span>
                        <span class="text-slate-200 font-bold">{rep.short_term_decision === 'WAIT_AND_SEE' ? 'WAIT' : rep.short_term_decision === 'ACCUMULATION' ? 'ACCUM' : rep.short_term_decision === 'BE_CAREFUL' ? 'CARE' : rep.short_term_decision}</span>
                      </div>
                      <div>
                        <span class="text-slate-500 block">LT</span>
                        <span class="text-slate-200 font-bold">{rep.long_term_decision === 'WAIT_AND_SEE' ? 'WAIT' : rep.long_term_decision === 'ACCUMULATION' ? 'ACCUM' : rep.long_term_decision === 'BE_CAREFUL' ? 'CARE' : rep.long_term_decision}</span>
                      </div>
                      <div>
                        <span class="text-slate-500 block">RSI</span>
                        <span class="text-white font-bold">{rep.technical_summary ? rep.technical_summary.rsi_14.toFixed(1) : '-'}</span>
                      </div>
                      <div>
                        <span class="text-slate-500 block">MA21</span>
                        <span class={rep.technical_summary && rep.technical_summary.ma_distance_pct >= 0 ? 'text-amber-300 font-bold' : 'text-emerald-300 font-bold'}>
                          {rep.technical_summary ? `${rep.technical_summary.ma_distance_pct >= 0 ? '+' : ''}${rep.technical_summary.ma_distance_pct.toFixed(1)}%` : '-'}
                        </span>
                      </div>
                    </div>

                    {#if isExpanded}
                      <div class="mt-2 pt-2 border-t border-white/10 text-[11px] font-mono text-slate-300 space-y-1">
                        <div>SMC: {rep.technical_summary?.smc_bias || '-'}</div>
                        <div class="text-slate-400">{$language === 'en' ? rep.reasoning_en : rep.reasoning_id}</div>
                      </div>
                    {/if}
                  </div>

                  <div class="flex items-center justify-between gap-2 pt-2 border-t border-white/10">
                    <div class="flex flex-wrap gap-1">
                      {#each rep.example_instruments || [] as inst}
                        <button
                          type="button"
                          on:click={() => onSelectInstrument(inst)}
                          class="px-1.5 py-0.5 rounded bg-[#0A0E17] hover:bg-slate-800 border border-white/10 text-[10px] font-mono text-slate-300 hover:text-white cursor-pointer"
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
                      {isExpanded ? '-' : '+'}
                    </button>
                  </div>
                </div>
              {/each}
            </div>
          </section>
        {:else if blockId === 'news'}
          <CategorizedNewsSummarySection
            digests={advisorData.categorized_news_digests || []}
            isLoading={isLoading}
            gridColumns={layoutPrefs.columns}
            compact={layoutPrefs.compact}
          />
        {/if}
      {/if}
    {/each}
  {/if}
</div>
