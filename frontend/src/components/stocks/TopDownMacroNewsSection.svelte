<script lang="ts">
  import { onMount } from 'svelte';
  import { language } from '../../lib/i18n';
  import { formatCleanLabel } from '../../lib/utils/format';
  import {
    GlobeHemisphereWest,
    ArrowUpRight,
    CaretDown,
    CaretUp,
    TrendUp,
    TrendDown,
    Bank,
    CurrencyDollar,
    ChartLine,
    Scales
  } from 'phosphor-svelte';
  import { advisorRefreshTick } from '../../lib/stores/layoutPreferences';
  import { resolveApiUrl } from '../../services/apiClient';

  let isRefreshing = false;
  let lastSyncTime = new Date().toLocaleTimeString();
  let selectedCategory: 'all' | 'monetary' | 'inflation' | 'geopolitics' = 'all';
  let showAllNews = false;

  interface MacroNewsItem {
    title: string;
    source: string;
    url?: string;
    source_url?: string;
    date?: string;
    time?: string;
    impact?: string;
    category?: string;
    summary?: string;
  }

  interface AnchorMetric {
    value: string;
    status: string;
    delta: string;
  }

  let allMacroNews: MacroNewsItem[] = [];
  let isNewsLoading = false;
  let anchorMetrics: Record<'fedRate' | 'dxy' | 'us10y' | 'cpi', AnchorMetric> = {
    fedRate: { value: 'Live Sync', status: '', delta: '' },
    dxy: { value: 'Live Sync', status: '', delta: '' },
    us10y: { value: 'Live Sync', status: '', delta: '' },
    cpi: { value: 'Live Sync', status: '', delta: '' },
  };

  function mapAnchorStatus(health: string | undefined, isEn: boolean): string {
    const h = String(health || '').toUpperCase();
    if (h === 'SEHAT') return isEn ? 'Constructive' : 'Konstruktif';
    if (h === 'WASPADA') return isEn ? 'Elevated' : 'Waspada';
    if (h === 'MODERAT') return isEn ? 'Range-Bound' : 'Stabil';
    return isEn ? 'Syncing' : 'Sinkron';
  }

  function findUsAnchor(vars: any[], kw: string, prev: AnchorMetric): AnchorMetric {
    const found = (vars || []).find((v: any) =>
      String(
        v?.indicator_name ||
        v?.indicator_name_en ||
        v?.variable_name ||
        v?.variable_name_en ||
        ''
      )
        .toLowerCase()
        .includes(kw)
    );
    if (!found?.raw_display) return prev;
    return {
      value: String(found.raw_display),
      status: String(found.health_status || ''),
      delta: String(found.delta_display || ''),
    };
  }

  let dynamicSummaryPoints: { id: string[]; en: string[] } | null = null;
  $: summaryPoints = (dynamicSummaryPoints && dynamicSummaryPoints[$language] && dynamicSummaryPoints[$language].length > 0)
    ? dynamicSummaryPoints[$language]
    : [];

  function categorizeItem(item: MacroNewsItem): 'monetary' | 'inflation' | 'geopolitics' | 'other' {
    const text = `${item.title} ${item.category || ''} ${item.summary || ''}`.toLowerCase();
    if (text.includes('fed') || text.includes('rate') || text.includes('moneter') || text.includes('bunga') || text.includes('dxy') || text.includes('dollar') || text.includes('dolar') || text.includes('central bank') || text.includes('treasury') || text.includes('yield')) {
      return 'monetary';
    }
    if (text.includes('inflation') || text.includes('inflasi') || text.includes('cpi') || text.includes('pce') || text.includes('labour') || text.includes('labor') || text.includes('tenaga kerja') || text.includes('upah') || text.includes('wage')) {
      return 'inflation';
    }
    if (text.includes('tariff') || text.includes('tarif') || text.includes('trade') || text.includes('perdagangan') || text.includes('china') || text.includes('geopolitik') || text.includes('war') || text.includes('sanction') || text.includes('supply chain')) {
      return 'geopolitics';
    }
    return 'other';
  }

  $: activeNewsList = allMacroNews;

  $: filteredNews = selectedCategory === 'all'
    ? activeNewsList
    : activeNewsList.filter((item) => {
        const cat = categorizeItem(item);
        return cat === selectedCategory || (selectedCategory === 'monetary' && cat === 'other');
      });

  $: leadCatalyst = filteredNews.length > 0 ? filteredNews[0] : activeNewsList[0];
  $: gridNews = filteredNews.length > 0 ? filteredNews.slice(1) : activeNewsList.slice(1);
  $: visibleGridNews = showAllNews ? gridNews : gridNews.slice(0, 6);

  async function loadData(forceRefresh: boolean = false) {
    isRefreshing = true;
    if (!forceRefresh && typeof window !== 'undefined') {
      try {
        const cachedRaw = sessionStorage.getItem('macro_news_top_down');
        if (cachedRaw) {
          const parsed = JSON.parse(cachedRaw);
          if (Array.isArray(parsed) && parsed.length > 0) {
            allMacroNews = parsed;
          }
        }
      } catch {
        // sessionStorage fallback
      }
    }

    try {
      isNewsLoading = true;
      const usUrl = forceRefresh ? '/api/v1/us/macro-subagent?force_refresh=true' : '/api/v1/us/macro-subagent';
      const [res, usRes] = await Promise.all([
        fetch(resolveApiUrl('/api/v1/news/feed?market=macro&limit=25')),
        fetch(resolveApiUrl(usUrl)),
      ]);
      if (usRes.ok) {
        const usData = await usRes.json();
        const vars = usData?.evaluated_indicators || usData?.evaluated_variables || [];
        anchorMetrics = {
          fedRate: findUsAnchor(vars, 'fed', anchorMetrics.fedRate),
          dxy: findUsAnchor(vars, 'dxy', anchorMetrics.dxy),
          us10y: findUsAnchor(vars, '10y', anchorMetrics.us10y),
          cpi: findUsAnchor(vars, 'cpi', anchorMetrics.cpi),
        };
      }
      if (res.ok) {
        const data = await res.json();
        const newsItems = data?.news || data?.data || (Array.isArray(data) ? data : []);
        if (newsItems.length > 0) {
          allMacroNews = newsItems;
          if (typeof window !== 'undefined') {
            try {
              sessionStorage.setItem('macro_news_top_down', JSON.stringify(newsItems));
            } catch {
              // sessionStorage fallback
            }
          }
        }
      }
    } catch {
      // Network graceful degradation
    } finally {
      isNewsLoading = false;
    }

    try {
      const aiRes = await fetch(resolveApiUrl('/api/v1/news/ai-decision'));
      if (aiRes.ok) {
        const aiData = await aiRes.json();
        const points = aiData?.executive_summary_points || aiData?.summary_points;
        if (points?.id && points?.en) {
          dynamicSummaryPoints = points;
        }
      }
    } catch {
      // Dynamic AI summary fallback
    }

    lastSyncTime = new Date().toLocaleTimeString();
    isRefreshing = false;
  }

  let lastRefreshTick = 0;

  onMount(() => {
    lastRefreshTick = $advisorRefreshTick;
    loadData();
  });

  $: if (typeof window !== 'undefined' && $advisorRefreshTick > lastRefreshTick) {
    lastRefreshTick = $advisorRefreshTick;
    loadData(true);
  }
</script>

<div class="space-y-8 mb-12">
  <!-- Header Bar: Top-Down Intelligence Scope & Telemetry Refresh -->
  <div class="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-white/5">
    <div>
      <div class="flex items-center gap-2 mb-1">
        <div class="w-2 h-2 rounded-full bg-cyan-400 animate-pulse"></div>
        <span class="text-[11px] font-mono uppercase tracking-widest text-cyan-400 font-bold">
          {$language === 'en' ? 'GLOBAL MACRO' : 'MAKRO GLOBAL'}
        </span>
      </div>
      <h2 class="section-title-dashboard">
        {$language === 'en' ? 'Global Macro Wire' : 'Berita Makro Global'}
      </h2>
    </div>

    <div class="flex items-center gap-3 shrink-0">
      <div class="text-[10px] font-mono text-slate-400 text-right hidden sm:block">
        <div>{$language === 'en' ? 'LAST SYNC' : 'SINKRONISASI'}</div>
        <div class="text-slate-200 font-bold">{lastSyncTime}</div>
      </div>
    </div>
  </div>

  <!-- LEVEL 1: Global Macro Anchors (4 Symmetrical Tonal Obsidian Cards) -->
  <div>
    <div class="text-[11px] uppercase font-mono font-bold text-slate-400 tracking-wider mb-3 flex items-center gap-2">
      <GlobeHemisphereWest size={14} class="text-cyan-400" />
      <span>{$language === 'en' ? 'MACRO ANCHORS' : 'INDIKATOR MAKRO'}</span>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
      <div class="bg-[#0A0E17] rounded p-4 border border-white/5 flex flex-col justify-between gap-2.5">
        <div class="flex items-center justify-between text-[10px] font-mono text-slate-400">
          <span class="font-bold flex items-center gap-1.5 text-slate-300">
            <Bank size={14} class="text-purple-400" />
            <span>THE FED POLICY</span>
          </span>
          <span class="text-cyan-400 font-semibold">{anchorMetrics.fedRate.delta || mapAnchorStatus(anchorMetrics.fedRate.status, $language === 'en')}</span>
        </div>
        <div class="text-lg font-bold text-white font-mono tabular-nums">{anchorMetrics.fedRate.value}</div>
      </div>

      <div class="bg-[#0A0E17] rounded p-4 border border-white/5 flex flex-col justify-between gap-2.5">
        <div class="flex items-center justify-between text-[10px] font-mono text-slate-400">
          <span class="font-bold flex items-center gap-1.5 text-slate-300">
            <CurrencyDollar size={14} class="text-emerald-400" />
            <span>DXY INDEX</span>
          </span>
          <span class="text-emerald-400 font-semibold">{anchorMetrics.dxy.delta || mapAnchorStatus(anchorMetrics.dxy.status, $language === 'en')}</span>
        </div>
        <div class="text-lg font-bold text-white font-mono tabular-nums">{anchorMetrics.dxy.value}</div>
      </div>

      <div class="bg-[#0A0E17] rounded p-4 border border-white/5 flex flex-col justify-between gap-2.5">
        <div class="flex items-center justify-between text-[10px] font-mono text-slate-400">
          <span class="font-bold flex items-center gap-1.5 text-slate-300">
            <ChartLine size={14} class="text-blue-400" />
            <span>US 10Y YIELD</span>
          </span>
          <span class="text-blue-400 font-semibold">{anchorMetrics.us10y.delta || mapAnchorStatus(anchorMetrics.us10y.status, $language === 'en')}</span>
        </div>
        <div class="text-lg font-bold text-white font-mono tabular-nums">{anchorMetrics.us10y.value}</div>
      </div>

      <div class="bg-[#0A0E17] rounded p-4 border border-white/5 flex flex-col justify-between gap-2.5">
        <div class="flex items-center justify-between text-[10px] font-mono text-slate-400">
          <span class="font-bold flex items-center gap-1.5 text-slate-300">
            <Scales size={14} class="text-amber-400" />
            <span>CPI INFLATION</span>
          </span>
          <span class="text-amber-400 font-semibold">{anchorMetrics.cpi.delta || mapAnchorStatus(anchorMetrics.cpi.status, $language === 'en')}</span>
        </div>
        <div class="text-lg font-bold text-white font-mono tabular-nums">{anchorMetrics.cpi.value}</div>
      </div>
    </div>
  </div>

  <!-- LEVEL 2: Pillar Filters (Top-Down Categories) -->
  <div class="flex items-center gap-2 overflow-x-auto pb-1 scrollbar-none">
    <button
      type="button"
      on:click={() => (selectedCategory = 'all')}
      class={`px-3.5 py-1.5 rounded text-xs font-semibold whitespace-nowrap transition-all border ${
        selectedCategory === 'all'
          ? 'bg-cyan-500 text-slate-950 font-bold border-cyan-400 shadow-sm'
          : 'bg-slate-900/70 text-slate-300 hover:text-white border-white/5 hover:border-white/10'
      }`}
    >
      {$language === 'en' ? 'All Macro News' : 'Semua Berita Makro'}
    </button>
    <button
      type="button"
      on:click={() => (selectedCategory = 'monetary')}
      class={`px-3.5 py-1.5 rounded text-xs font-semibold whitespace-nowrap transition-all border ${
        selectedCategory === 'monetary'
          ? 'bg-cyan-500 text-slate-950 font-bold border-cyan-400 shadow-sm'
          : 'bg-slate-900/70 text-slate-300 hover:text-white border-white/5 hover:border-white/10'
      }`}
    >
      {$language === 'en' ? 'Central Banks & The Fed' : 'Bank Sentral & The Fed'}
    </button>
    <button
      type="button"
      on:click={() => (selectedCategory = 'inflation')}
      class={`px-3.5 py-1.5 rounded text-xs font-semibold whitespace-nowrap transition-all border ${
        selectedCategory === 'inflation'
          ? 'bg-cyan-500 text-slate-950 font-bold border-cyan-400 shadow-sm'
          : 'bg-slate-900/70 text-slate-300 hover:text-white border-white/5 hover:border-white/10'
      }`}
    >
      {$language === 'en' ? 'Inflation & Labour Data' : 'Inflasi & Tenaga Kerja'}
    </button>
    <button
      type="button"
      on:click={() => (selectedCategory = 'geopolitics')}
      class={`px-3.5 py-1.5 rounded text-xs font-semibold whitespace-nowrap transition-all border ${
        selectedCategory === 'geopolitics'
          ? 'bg-cyan-500 text-slate-950 font-bold border-cyan-400 shadow-sm'
          : 'bg-slate-900/70 text-slate-300 hover:text-white border-white/5 hover:border-white/10'
      }`}
    >
      {$language === 'en' ? 'Geopolitics & Global Trade' : 'Geopolitik & Perdagangan Global'}
    </button>
  </div>

  <!-- LEVEL 3: Lead Catalyst Feature Card with Transmission Mechanism -->
  {#if leadCatalyst}
    <div class="bg-[#0A0E17] rounded p-5 md:p-7 border border-white/5 shadow-xl">
      <div class="flex items-center justify-between gap-2 mb-3 flex-wrap">
        <div class="flex items-center gap-2">
          <span class="px-2.5 py-0.5 rounded text-[10px] font-mono font-bold bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
            {$language === 'en' ? 'LEAD MACRO CATALYST' : 'KATALIS MAKRO UTAMA'}
          </span>
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-rose-500/15 text-rose-300">
            {$language === 'en' ? 'HIGH MARKET IMPACT' : 'DAMPAK PASAR TINGGI'}
          </span>
        </div>
        <div class="text-[11px] font-mono text-slate-400">
          <span>{leadCatalyst.source || 'Bloomberg Wire'}</span> • <span>{leadCatalyst.time || leadCatalyst.date || ($language === 'en' ? 'Live Wire' : 'Kawat Terkini')}</span>
        </div>
      </div>

      {#if leadCatalyst.url || leadCatalyst.source_url}
        <a
          href={leadCatalyst.url || leadCatalyst.source_url}
          target="_blank"
          rel="noopener noreferrer"
          class="group inline-flex items-start gap-2 text-lg md:text-2xl font-bold font-outfit text-white hover:text-cyan-400 transition-colors leading-tight mb-3"
        >
          <span>{leadCatalyst.title}</span>
          <ArrowUpRight size={18} class="shrink-0 text-slate-400 group-hover:text-cyan-400 transition-colors mt-1" />
        </a>
      {:else}
        <h3 class="text-lg md:text-2xl font-bold font-outfit text-white leading-tight mb-3">
          {leadCatalyst.title}
        </h3>
      {/if}

      {#if leadCatalyst.summary}
        <div class="text-xs sm:text-sm text-slate-300 leading-relaxed mb-4 line-clamp-2 max-w-4xl">
          {leadCatalyst.summary}
        </div>
      {/if}

      {#if summaryPoints.length > 0}
        <div class="bg-[#070B12] rounded p-4 border border-white/5">
          <div class="text-[11px] font-mono uppercase font-bold text-slate-400 tracking-wider mb-2 flex items-center gap-2">
            <ChartLine size={14} class="text-cyan-400" />
            <span>{$language === 'en' ? 'KEY POINTS' : 'POIN UTAMA'}</span>
          </div>
          <div class="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            {#each summaryPoints as point, idx}
              <div class="bg-[#0A0E17] p-3 rounded border border-white/5 flex items-start gap-2.5">
                <span class="w-5 h-5 rounded-full bg-cyan-500/10 text-cyan-400 flex items-center justify-center font-mono text-[10px] font-bold shrink-0 mt-0.5">
                  {idx + 1}
                </span>
                <span class="text-slate-300 text-[11px] leading-snug line-clamp-2">
                  {point}
                </span>
              </div>
            {/each}
          </div>
        </div>
      {/if}
    </div>
  {/if}

  <!-- LEVEL 4: Symmetrical Editorial News Grid (Up to 25 Verified Macro News Articles) -->
  <div>
    <div class="flex items-center justify-between gap-4 mb-4">
      <div class="text-[11px] uppercase font-mono font-bold text-slate-400 tracking-wider flex items-center gap-2">
        <GlobeHemisphereWest size={14} class="text-slate-400" />
        <span>
          {$language === 'en'
            ? `MACRO NEWS (${filteredNews.length})`
            : `BERITA MAKRO (${filteredNews.length})`}
        </span>
      </div>
      {#if gridNews.length > 6}
        <button
          type="button"
          on:click={() => (showAllNews = !showAllNews)}
          class="text-xs font-semibold text-cyan-400 hover:text-cyan-300 flex items-center gap-1 transition-colors cursor-pointer"
        >
          <span>{showAllNews ? ($language === 'en' ? 'Show Less' : 'Tampilkan Lebih Sedikit') : ($language === 'en' ? `View All (${gridNews.length})` : `Lihat Semua (${gridNews.length})`)}</span>
          {#if showAllNews}
            <CaretUp size={14} />
          {:else}
            <CaretDown size={14} />
          {/if}
        </button>
      {/if}
    </div>

    {#if isNewsLoading && visibleGridNews.length === 0}
      <div class="p-8 text-center bg-[#0A0E17] rounded border border-white/5 text-slate-400 text-xs font-mono">
        {$language === 'en' ? 'Synchronizing verified macro news stream...' : 'Menyinkronkan arus kawat berita makro terverifikasi...'}
      </div>
    {:else if visibleGridNews.length === 0}
      <div class="p-8 text-center bg-[#0A0E17] rounded border border-white/5 text-slate-400 text-xs font-mono">
        {$language === 'en' ? 'No news articles found for this category.' : 'Tidak ada berita pada kategori ini.'}
      </div>
    {:else}
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {#each visibleGridNews as item}
          <div class="bg-[#0A0E17] hover:bg-[#0E1526] rounded p-4 md:p-5 border border-white/5 hover:border-white/10 transition-all flex flex-col justify-between shadow-sm group">
            <div>
              <div class="flex items-center justify-between text-[10px] font-mono text-slate-400 mb-2.5">
                <span class="px-2 py-0.5 rounded text-[9px] font-bold bg-slate-800 text-slate-300 uppercase tracking-wider">
                  {formatCleanLabel(item.category || ($language === 'en' ? 'GLOBAL MACRO' : 'MAKRO GLOBAL'))}
                </span>
                <span class={`px-1.5 py-0.2 rounded text-[9px] font-bold ${
                  item.impact === 'High' || item.impact === 'Tinggi'
                    ? 'bg-rose-500/15 text-rose-300'
                    : 'bg-slate-800 text-slate-400'
                }`}>
                  {item.impact || 'High'}
                </span>
              </div>

              {#if item.url || item.source_url}
                <a
                  href={item.url || item.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  class="block text-xs md:text-sm font-semibold text-slate-200 group-hover:text-cyan-300 leading-snug transition-colors line-clamp-3 mb-2"
                >
                  {item.title}
                </a>
              {:else}
                <h4 class="text-xs md:text-sm font-semibold text-slate-200 group-hover:text-white leading-snug line-clamp-3 mb-2">
                  {item.title}
                </h4>
              {/if}
            </div>

            <div class="text-[10px] font-mono text-slate-500 pt-2.5 border-t border-white/5 flex items-center justify-between">
              <span>{item.source || 'Market Wire'}</span>
              <span>{item.date || item.time || ($language === 'en' ? 'Verified Wire' : 'Kawat Terverifikasi')}</span>
            </div>
          </div>
        {/each}
      </div>
    {/if}
  </div>
</div>
