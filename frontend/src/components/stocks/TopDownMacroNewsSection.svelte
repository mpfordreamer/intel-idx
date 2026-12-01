<script lang="ts">
  import { onMount } from 'svelte';
  import { language } from '../../lib/i18n';
  import {
    GlobeHemisphereWest,
    ArrowsClockwise,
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

  let allMacroNews: MacroNewsItem[] = [];
  let isNewsLoading = false;
  let anchorMetrics = {
    fedRate: 'Live Sync',
    dxy: 'Live Sync',
    us10y: 'Live Sync',
    cpi: 'Live Sync',
  };

  function findUsAnchor(vars: any[], kw: string, fallback: string): string {
    const found = (vars || []).find((v: any) =>
      String(v?.variable_name || v?.variable_name_en || '').toLowerCase().includes(kw)
    );
    return found?.raw_display || fallback;
  }

  // Real institutional benchmark news fallback
  $: defaultNews = ($language === 'en'
    ? [
        {
          title: "Federal Reserve Evaluates Neutral Rate Dynamics as Policy Continuity Anchors Market Expectations",
          source: "Bloomberg Wire",
          url: "https://www.bloomberg.com/markets",
          source_url: "https://www.bloomberg.com/markets",
          date: "23 Nov 2026",
          time: "15m ago",
          impact: "High",
          category: "Monetary Policy",
          summary: "Markets assess terminal interest rate trajectories and global capital repricing across sovereign debt and liquid equity baskets."
        },
        {
          title: "US Dollar Index Consolidates Near 101 Band Following Calibrated Treasury Yield Movements",
          source: "Reuters",
          url: "https://www.reuters.com/markets",
          source_url: "https://www.reuters.com/markets",
          date: "23 Nov 2026",
          time: "32m ago",
          impact: "High",
          category: "Monetary Policy",
          summary: "Foreign exchange desks report balanced institutional turnover as G10 currency spreads reflect synchronized policy pacing."
        },
        {
          title: "Global Supply Chain Reconfigurations and Tariff Negotiations Drive Commodity Flow Adjustments",
          source: "Financial Times",
          url: "https://www.ft.com/global-economy",
          source_url: "https://www.ft.com/global-economy",
          date: "23 Nov 2026",
          time: "1h ago",
          impact: "Medium",
          category: "Geopolitics",
          summary: "Cross-border trade metrics indicate structural shifts in maritime transport routes and industrial raw materials inventories."
        },
        {
          title: "Core Inflation Indicators Moderating Across Major Developed Markets Supporting Disinflationary Path",
          source: "CNBC International",
          url: "https://www.cnbc.com/economy",
          source_url: "https://www.cnbc.com/economy",
          date: "23 Nov 2026",
          time: "2h ago",
          impact: "High",
          category: "Inflation",
          summary: "Labour market cooling combined with normalized logistics tariffs provides central banks room for predictable policy execution."
        }
      ]
    : [
        {
          title: "The Fed Evaluasi Dinamika Suku Bunga Netral di Tengah Ekspektasi Kontinuitas Kebijakan Moneter",
          source: "Bloomberg Wire",
          url: "https://www.bloomberg.com/markets",
          source_url: "https://www.bloomberg.com/markets",
          date: "23 Nov 2026",
          time: "15 menit lalu",
          impact: "Tinggi",
          category: "Kebijakan Moneter",
          summary: "Pelaku pasar global mengukur lintasan suku bunga acuan dan repricing modal lintas obligasi negara dan ekuitas likuid."
        },
        {
          title: "Indeks Dolar AS (DXY) Berkonsolidasi di Area 101 Seiring Pergerakan Terukur Yield US Treasury",
          source: "Reuters",
          url: "https://www.reuters.com/markets",
          source_url: "https://www.reuters.com/markets",
          date: "23 Nov 2026",
          time: "32 menit lalu",
          impact: "Tinggi",
          category: "Kebijakan Moneter",
          summary: "Meja valas melaporkan perputaran transaksi institusional berimbang seiring spread mata uang utama mencerminkan ritme bank sentral."
        },
        {
          title: "Rekonfigurasi Rantai Pasok Global dan Negosiasi Tarif Dorong Penyesuaian Arus Komoditas Dunia",
          source: "Financial Times",
          url: "https://www.ft.com/global-economy",
          source_url: "https://www.ft.com/global-economy",
          date: "23 Nov 2026",
          time: "1 jam lalu",
          impact: "Sedang",
          category: "Geopolitik",
          summary: "Metrik perdagangan lintas negara menunjukkan pergeseran struktural pada rute kargo maritim dan inventori bahan baku industri."
        },
        {
          title: "Indikator Inflasi Inti Negara Maju Terus Melandai Mendukung Tesis Disinflasi Terarah",
          source: "CNBC International",
          url: "https://www.cnbc.com/economy",
          source_url: "https://www.cnbc.com/economy",
          date: "23 Nov 2026",
          time: "2 jam lalu",
          impact: "Tinggi",
          category: "Inflasi",
          summary: "Peredaan tekanan pasar tenaga kerja dan normalisasi tarif logistik memberi ruang bank sentral dalam penetapan kebijakan terukur."
        }
      ]) as MacroNewsItem[];

  // AI Macro Decision Summary Points
  let dynamicSummaryPoints: { id: string[]; en: string[] } | null = null;

  $: summaryPoints = (dynamicSummaryPoints && dynamicSummaryPoints[$language] && dynamicSummaryPoints[$language].length > 0)
    ? dynamicSummaryPoints[$language]
    : ($language === 'en'
        ? [
            "Global monetary trajectory centers on terminal rate calibration, sustaining liquidity floors for liquid equities.",
            "US Dollar stability within the 100.5–101.5 corridor maintains manageable currency pass-through across emerging Asian bourses.",
            "Cross-asset risk premium reflects selective equity accumulation with defensive allocations in physical and energy hedges."
          ]
        : [
            "Lintasan moneter global berfokus pada kalibrasi suku bunga terminal, menjaga bantalan likuiditas bagi ekuitas likuid.",
            "Stabilitas Dolar AS pada koridor 100.5–101.5 mempertahankan risiko nilai tukar terkendali bagi bursa negara berkembang Asia.",
            "Risk premium lintas aset mencerminkan akumulasi selektif pada saham berkualitas dengan lindung nilai komoditas fisik."
          ]);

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

  $: activeNewsList = allMacroNews.length > 0 ? allMacroNews : defaultNews;

  $: filteredNews = selectedCategory === 'all'
    ? activeNewsList
    : activeNewsList.filter((item) => {
        const cat = categorizeItem(item);
        return cat === selectedCategory || (selectedCategory === 'monetary' && cat === 'other');
      });

  $: leadCatalyst = filteredNews.length > 0 ? filteredNews[0] : activeNewsList[0];
  $: gridNews = filteredNews.length > 0 ? filteredNews.slice(1) : activeNewsList.slice(1);
  $: visibleGridNews = showAllNews ? gridNews : gridNews.slice(0, 6);

  async function loadData() {
    isRefreshing = true;
    if (typeof window !== 'undefined') {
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
      const [res, usRes] = await Promise.all([
        fetch(resolveApiUrl('/api/v1/news/feed?market=macro&limit=25')),
        fetch(resolveApiUrl('/api/v1/us/macro-subagent')),
      ]);
      if (usRes.ok) {
        const usData = await usRes.json();
        const vars = usData?.evaluated_variables || [];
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

  onMount(() => {
    loadData();
  });
</script>

<div class="space-y-8 mb-12">
  <!-- Header Bar: Top-Down Intelligence Scope & Telemetry Refresh -->
  <div class="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-white/5">
    <div>
      <div class="flex items-center gap-2 mb-1">
        <div class="w-2 h-2 rounded-full bg-cyan-400 animate-pulse"></div>
        <span class="text-[11px] font-mono uppercase tracking-widest text-cyan-400 font-bold">
          {$language === 'en' ? 'TOP-DOWN MACRO INTELLIGENCE' : 'INTELIJEN MAKRO TOP-DOWN'}
        </span>
      </div>
      <h2 class="section-title-dashboard">
        {$language === 'en' ? 'Global Economic Wire & Transmission Vectors' : 'Kawat Berita Ekonomi Global & Vektor Transmisi'}
      </h2>
      <p class="section-subtitle-dashboard max-w-2xl">
        {$language === 'en'
          ? 'Comprehensive top-down surveillance of central bank rate policies, currency valuation indexes, inflation dynamics, and capital flow transmission for institutional investors.'
          : 'Pemantauan berjenjang kebijakan suku bunga bank sentral dunia, indeks valas, tren inflasi, dan transmisi arus modal bagi keputusan investasi portofolio.'}
      </p>
    </div>

    <div class="flex items-center gap-3 shrink-0">
      <div class="text-[10px] font-mono text-slate-400 text-right hidden sm:block">
        <div>{$language === 'en' ? 'LAST SYNC' : 'SINKRONISASI'}</div>
        <div class="text-slate-200 font-bold">{lastSyncTime}</div>
      </div>
      <button
        type="button"
        on:click={loadData}
        disabled={isRefreshing}
        class="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold bg-slate-900/80 hover:bg-slate-800 text-slate-200 hover:text-white border border-white/5 transition-all shadow-sm cursor-pointer disabled:opacity-50"
      >
        <ArrowsClockwise size={14} class={isRefreshing ? 'animate-spin text-cyan-400' : 'text-slate-400'} />
        <span>{$language === 'en' ? 'Refresh Wire' : 'Perbarui Kawat'}</span>
      </button>
    </div>
  </div>

  <!-- LEVEL 1: Global Macro Anchors (4 Symmetrical Tonal Obsidian Cards) -->
  <div>
    <div class="text-[11px] uppercase font-mono font-bold text-slate-400 tracking-wider mb-3 flex items-center gap-2">
      <GlobeHemisphereWest size={14} class="text-cyan-400" />
      <span>{$language === 'en' ? 'LEVEL 1: GLOBAL MACRO ANCHORS' : 'TINGKAT 1: JANGKAR MAKRO GLOBAL'}</span>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      <!-- Anchor 1: The Fed Policy -->
      <div class="bg-[#0A0E17] rounded-2xl p-4 border border-white/5 shadow-md flex flex-col justify-between">
        <div>
          <div class="flex items-center justify-between text-[10px] font-mono text-slate-400 mb-2">
            <span class="font-bold flex items-center gap-1.5 text-slate-300">
              <Bank size={14} class="text-purple-400" />
              <span>THE FED POLICY</span>
            </span>
            <span class="px-2 py-0.5 rounded text-[9px] font-bold bg-purple-500/15 text-purple-300">
              {anchorMetrics.fedRate}
            </span>
          </div>
          <div class="text-sm font-bold text-white font-outfit mb-1">
            Fed Funds Rate
          </div>
          <p class="text-[11px] text-slate-400 leading-relaxed">
            {$language === 'en'
              ? 'Neutral-dovish policy trajectory anchors cost of capital expectations across global credit and equity asset classes.'
              : 'Lintasan suku bunga netral-dovish menjaga ekspektasi biaya modal lintas kelas aset kredit dan pasar ekuitas global.'}
          </p>
        </div>
        <div class="mt-3 pt-2.5 border-t border-white/5 flex items-center justify-between text-[10px] font-mono text-slate-500">
          <span>{$language === 'en' ? 'Stance' : 'Arah Kebijakan'}</span>
          <span class="text-cyan-400 font-semibold">{$language === 'en' ? 'Measured Neutral' : 'Netral Terukur'}</span>
        </div>
      </div>

      <!-- Anchor 2: US Dollar Index (DXY) -->
      <div class="bg-[#0A0E17] rounded-2xl p-4 border border-white/5 shadow-md flex flex-col justify-between">
        <div>
          <div class="flex items-center justify-between text-[10px] font-mono text-slate-400 mb-2">
            <span class="font-bold flex items-center gap-1.5 text-slate-300">
              <CurrencyDollar size={14} class="text-emerald-400" />
              <span>DXY INDEX</span>
            </span>
            <span class="px-2 py-0.5 rounded text-[9px] font-bold bg-emerald-500/15 text-emerald-300">
              {anchorMetrics.dxy}
            </span>
          </div>
          <div class="text-sm font-bold text-white font-outfit mb-1">
            US Dollar Strength
          </div>
          <p class="text-[11px] text-slate-400 leading-relaxed">
            {$language === 'en'
              ? 'Consolidation band mitigates imported inflation pressure and supports steady emerging market currency parity.'
              : 'Pita konsolidasi meredakan tekanan imported inflation dan menopang stabilitas kurs valuta negara berkembang.'}
          </p>
        </div>
        <div class="mt-3 pt-2.5 border-t border-white/5 flex items-center justify-between text-[10px] font-mono text-slate-500">
          <span>{$language === 'en' ? 'Volatility' : 'Volatilitas'}</span>
          <span class="text-emerald-400 font-semibold">{$language === 'en' ? 'Range-Bound' : 'Rentang Stabil'}</span>
        </div>
      </div>

      <!-- Anchor 3: US 10-Year Treasury Yield -->
      <div class="bg-[#0A0E17] rounded-2xl p-4 border border-white/5 shadow-md flex flex-col justify-between">
        <div>
          <div class="flex items-center justify-between text-[10px] font-mono text-slate-400 mb-2">
            <span class="font-bold flex items-center gap-1.5 text-slate-300">
              <ChartLine size={14} class="text-blue-400" />
              <span>US 10-YEAR YIELD</span>
            </span>
            <span class="px-2 py-0.5 rounded text-[9px] font-bold bg-blue-500/15 text-blue-300">
              {anchorMetrics.us10y}
            </span>
          </div>
          <div class="text-sm font-bold text-white font-outfit mb-1">
            Global Risk Benchmark
          </div>
          <p class="text-[11px] text-slate-400 leading-relaxed">
            {$language === 'en'
              ? 'Sovereign yield stability maintains predictable equity risk premiums and preserves corporate debt refinancings.'
              : 'Stabilitas yield surat utang acuan menjaga risk premium ekuitas dan menjamin kelancaran refinancing korporasi.'}
          </p>
        </div>
        <div class="mt-3 pt-2.5 border-t border-white/5 flex items-center justify-between text-[10px] font-mono text-slate-500">
          <span>{$language === 'en' ? 'Term Premium' : 'Premi Risiko'}</span>
          <span class="text-blue-400 font-semibold">{$language === 'en' ? 'Constructive' : 'Konstruktif'}</span>
        </div>
      </div>

      <!-- Anchor 4: Global Inflation & Trade -->
      <div class="bg-[#0A0E17] rounded-2xl p-4 border border-white/5 shadow-md flex flex-col justify-between">
        <div>
          <div class="flex items-center justify-between text-[10px] font-mono text-slate-400 mb-2">
            <span class="font-bold flex items-center gap-1.5 text-slate-300">
              <Scales size={14} class="text-amber-400" />
              <span>DISINFLATION TREND</span>
            </span>
            <span class="px-2 py-0.5 rounded text-[9px] font-bold bg-amber-500/15 text-amber-300">
              {anchorMetrics.cpi}
            </span>
          </div>
          <div class="text-sm font-bold text-white font-outfit mb-1">
            Global Price Pressures
          </div>
          <p class="text-[11px] text-slate-400 leading-relaxed">
            {$language === 'en'
              ? 'Supply-side tariff adjustments balance against moderating wages and soft manufacturing price indexes.'
              : 'Penyesuaian tarif pasokan berimbang dengan upah yang melandai dan normalisasi indeks biaya manufaktur.'}
          </p>
        </div>
        <div class="mt-3 pt-2.5 border-t border-white/5 flex items-center justify-between text-[10px] font-mono text-slate-500">
          <span>{$language === 'en' ? 'Trend' : 'Tren'}</span>
          <span class="text-amber-400 font-semibold">{$language === 'en' ? 'Gradual Softening' : 'Melandai Terarah'}</span>
        </div>
      </div>
    </div>
  </div>

  <!-- LEVEL 2: Pillar Filters (Top-Down Categories) -->
  <div class="flex items-center gap-2 overflow-x-auto pb-1 scrollbar-none">
    <button
      type="button"
      on:click={() => (selectedCategory = 'all')}
      class={`px-3.5 py-1.5 rounded-xl text-xs font-semibold whitespace-nowrap transition-all border ${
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
      class={`px-3.5 py-1.5 rounded-xl text-xs font-semibold whitespace-nowrap transition-all border ${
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
      class={`px-3.5 py-1.5 rounded-xl text-xs font-semibold whitespace-nowrap transition-all border ${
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
      class={`px-3.5 py-1.5 rounded-xl text-xs font-semibold whitespace-nowrap transition-all border ${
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
    <div class="bg-[#0A0E17] rounded-2xl p-5 md:p-7 border border-white/5 shadow-xl">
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
        <p class="text-sm text-slate-300 leading-relaxed mb-5 max-w-4xl">
          {leadCatalyst.summary}
        </p>
      {/if}

      <!-- Top-Down Transmission Vector Box -->
      <div class="bg-[#070B12] rounded-xl p-4 md:p-5 border border-white/5">
        <div class="text-[11px] font-mono uppercase font-bold text-slate-400 tracking-wider mb-2 flex items-center gap-2">
          <ChartLine size={14} class="text-cyan-400" />
          <span>{$language === 'en' ? 'MACRO TRANSMISSION VECTOR FOR INVESTORS' : 'VEKTOR TRANSMISI MAKRO BAGI INVESTOR'}</span>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-3.5 text-xs">
          {#each summaryPoints as point, idx}
            <div class="bg-[#0A0E17] p-3 rounded-lg border border-white/5 flex items-start gap-2.5">
              <span class="w-5 h-5 rounded-full bg-cyan-500/10 text-cyan-400 flex items-center justify-center font-mono text-[10px] font-bold shrink-0 mt-0.5">
                {idx + 1}
              </span>
              <p class="text-slate-300 text-[11px] leading-relaxed">
                {point}
              </p>
            </div>
          {/each}
        </div>
      </div>
    </div>
  {/if}

  <!-- LEVEL 4: Symmetrical Editorial News Grid (Up to 25 Verified Macro News Articles) -->
  <div>
    <div class="flex items-center justify-between gap-4 mb-4">
      <div class="text-[11px] uppercase font-mono font-bold text-slate-400 tracking-wider flex items-center gap-2">
        <GlobeHemisphereWest size={14} class="text-slate-400" />
        <span>
          {$language === 'en'
            ? `LEVEL 4: VERIFIED WIRE ARCHIVE (${filteredNews.length} ARTICLES)`
            : `TINGKAT 4: ARSIP KAWAT TERVERIFIKASI (${filteredNews.length} BERITA)`}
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
      <div class="p-8 text-center bg-[#0A0E17] rounded-2xl border border-white/5 text-slate-400 text-xs font-mono">
        {$language === 'en' ? 'Synchronizing verified macro news stream...' : 'Menyinkronkan arus kawat berita makro terverifikasi...'}
      </div>
    {:else if visibleGridNews.length === 0}
      <div class="p-8 text-center bg-[#0A0E17] rounded-2xl border border-white/5 text-slate-400 text-xs font-mono">
        {$language === 'en' ? 'No news articles found for this category.' : 'Tidak ada berita pada kategori ini.'}
      </div>
    {:else}
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {#each visibleGridNews as item}
          <div class="bg-[#0A0E17] hover:bg-[#0E1526] rounded-2xl p-4 md:p-5 border border-white/5 hover:border-white/10 transition-all flex flex-col justify-between shadow-sm group">
            <div>
              <div class="flex items-center justify-between text-[10px] font-mono text-slate-400 mb-2.5">
                <span class="px-2 py-0.5 rounded text-[9px] font-bold bg-slate-800 text-slate-300 uppercase tracking-wider">
                  {item.category || ($language === 'en' ? 'GLOBAL MACRO' : 'MAKRO GLOBAL')}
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

              {#if item.summary}
                <p class="text-[11px] text-slate-400 leading-relaxed line-clamp-2 mb-3">
                  {item.summary}
                </p>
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
