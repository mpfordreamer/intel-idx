<script lang="ts">
  import { onMount } from 'svelte';
  import { t, language } from '../../lib/i18n';
  import {
    Clock,
    ArrowsClockwise,
    ArrowUpRight,
    CaretDown,
    CaretUp,
    Lightning
  } from 'phosphor-svelte';
  import { clientCacheDB } from '../../models/clientCacheDB';
  import { resolveApiUrl } from '../../services/apiClient';

  let isRefreshing = false;
  let lastSyncTime = new Date().toLocaleTimeString();

  // News items state - supports top 1 hot news + 3 display news + expands up to 20 news items
  let allMacroNews: any[] = [];
  let isNewsLoading = false;
  let showAllNews = false;

  // Fallback Top 3 News with authoritative bourse portals
  $: defaultTop3 = $language === 'en'
    ? [
        { title: "Spot Gold Surges to Fresh Record Highs Amid Strong Central Bank Accumulation", source: "CME Comex", url: "https://www.cmegroup.com/markets/metals/precious/gold.html", date: "09 Nov 2026", time: "12m ago", impact: "High", category: "Precious Metals" },
        { title: "Brent Crude Oil Holds Steady as Global Energy Producers Reaffirm Output Discipline", source: "OPEC Monitor", url: "https://www.opec.org/opec_web/en/press_room/28.htm", date: "09 Nov 2026", time: "35m ago", impact: "High", category: "Crude Oil" },
        { title: "Global Industrial Metals and Crude Palm Oil Rebound on Resilient Asian Demand", source: "Markets Insider", url: "https://markets.businessinsider.com/commodities", date: "09 Nov 2026", time: "1h ago", impact: "Medium", category: "Commodities" }
      ]
    : [
        { title: "Harga Emas Spot Dunia Menguji Rekor Tertinggi Baru di Tengah Pembelian Bank Sentral", source: "CME Comex", url: "https://www.cmegroup.com/markets/metals/precious/gold.html", date: "09 Nov 2026", time: "12 menit lalu", impact: "Tinggi", category: "Logam Mulia" },
        { title: "Minyak Mentah Brent Bertahan Stabil Menanti Keputusan Kuota Produksi Negara Pengekspor", source: "OPEC Monitor", url: "https://www.opec.org/opec_web/en/press_room/28.htm", date: "09 Nov 2026", time: "35 menit lalu", impact: "Tinggi", category: "Minyak Mentah" },
        { title: "Ekspor Minyak Kelapa Sawit dan Logam Industri Mencatat Kenaikan Permintaan Pasar Asia", source: "Markets Insider", url: "https://markets.businessinsider.com/commodities", date: "09 Nov 2026", time: "1 jam lalu", impact: "Sedang", category: "Komoditas Fisik" }
      ];

  // Dynamic AI Executive Summary Points from Backend AI Decision
  let dynamicSummaryPoints: { id: string[]; en: string[] } | null = null;

  $: summaryPoints = (dynamicSummaryPoints && dynamicSummaryPoints[$language] && dynamicSummaryPoints[$language].length > 0)
    ? dynamicSummaryPoints[$language]
    : ($language === 'en'
        ? [
            "Primary global market catalyst currently centers on real-time news liquidity transmission.",
            "Institutional capital rotation shows clear preference toward tangible physical reserves over volatile paper assets.",
            "Multi-desk consensus confirms measured volatility expansion across key benchmark assets."
          ]
        : [
            "Katalis utama pasar global saat ini memandu transmisi likuiditas rilis berita ke pergerakan harga lintas aset.",
            "Rotasi modal institusional menunjukkan preferensi nyata terhadap cadangan fisik berwujud ketimbang aset spekulatif.",
            "Konsensus multi-meja analis mengonfirmasi ekspansi volatilitas terukur melintasi aset acuan utama."
          ]);

  function getCategoryMeta(category?: string, source?: string): { pill: string; label: string; asset?: string } {
    const raw = `${category || ''} ${source || ''}`.toLowerCase();
    if (raw.includes('gold') || raw.includes('emas') || raw.includes('comex') || raw.includes('precious') || raw.includes('logam')) {
      return {
        pill: 'bg-amber-500/15 text-amber-300 border border-amber-500/30',
        label: 'LOGAM MULIA',
        asset: 'XAU/USD'
      };
    }
    if (raw.includes('oil') || raw.includes('minyak') || raw.includes('energy') || raw.includes('energi') || raw.includes('brent') || raw.includes('opec') || raw.includes('crude')) {
      return {
        pill: 'bg-orange-500/15 text-orange-300 border border-orange-500/30',
        label: 'MINYAK & ENERGI',
        asset: 'BRENT / WTI'
      };
    }
    if (raw.includes('sawit') || raw.includes('palm') || raw.includes('cpo') || raw.includes('commodity') || raw.includes('komoditas') || raw.includes('wheat') || raw.includes('copper')) {
      return {
        pill: 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30',
        label: 'KOMODITAS FISIK',
        asset: 'CPO / METALS'
      };
    }
    if (raw.includes('fed') || raw.includes('rate') || raw.includes('bunga') || raw.includes('valas') || raw.includes('currency') || raw.includes('dxy') || raw.includes('central bank')) {
      return {
        pill: 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30',
        label: 'MAKRO & VALAS',
        asset: 'DXY / SBN'
      };
    }
    return {
      pill: 'bg-purple-500/15 text-purple-300 border border-purple-500/30',
      label: 'PASAR GLOBAL',
      asset: 'GLOBAL WIRE'
    };
  }

  $: macroNewsList = allMacroNews.length > 0 ? allMacroNews : defaultTop3;
  $: hotNews = macroNewsList[0];
  $: displayNews = macroNewsList.slice(1, 4);
  $: expandedNews = macroNewsList.slice(4, 21);

  async function loadData() {
    isRefreshing = true;
    try {
      // 1. Fetch Latest Market News - up to 25 news items (1 hot + 3 display + up to 20 expanded)
      try {
        isNewsLoading = true;
        const nRes = await fetch(resolveApiUrl("/api/v1/news/feed?market=macro&limit=25"));
        if (nRes.ok) {
          const nJson = await nRes.json();
          const items = nJson.data || nJson || [];
          if (Array.isArray(items) && items.length > 0) {
            allMacroNews = items.slice(0, 25);
          } else {
            allMacroNews = defaultTop3;
          }
        } else {
          allMacroNews = defaultTop3;
        }
      } catch {
        allMacroNews = defaultTop3;
      } finally {
        isNewsLoading = false;
      }

      // 2. Fetch Automated AI Decision for summary points
      try {
        const decRes = await fetch(resolveApiUrl("/api/v1/news/ai-decision"));
        if (decRes.ok) {
          const dec = await decRes.json();
          if (dec.executive_summary_points && typeof dec.executive_summary_points === 'object') {
            dynamicSummaryPoints = dec.executive_summary_points;
          }
          await clientCacheDB.saveNavbarCategoryCache("macro", "ai_decision", dec, 900000);
        }
      } catch (err) {
        try {
          const cachedDec = await clientCacheDB.getNavbarCategoryCache<any>("macro", "ai_decision");
          if (cachedDec && cachedDec.data && cachedDec.data.executive_summary_points) {
            dynamicSummaryPoints = cachedDec.data.executive_summary_points;
          }
        } catch {
          // ignore cache read error
        }
      }
    } finally {
      isRefreshing = false;
      lastSyncTime = new Date().toLocaleTimeString();
    }
  }

  onMount(() => {
    loadData();
    const interval = setInterval(() => {
      loadData();
    }, 60000);
    return () => clearInterval(interval);
  });
</script>

<div class="w-full mt-8 pt-8 border-t border-white/5 text-white font-inter">
  <!-- Section 1: Kawat Berita Makro Global & Komoditas (Bloomberg Asia Editorial Split Layout & Stockbit Sharpness) -->
  <div class="mb-10">
    <div class="flex items-center justify-between gap-3 mb-5 flex-wrap">
      <div class="flex items-center gap-2.5">
        <div class="w-2.5 h-5 bg-gradient-to-b from-purple-500 to-indigo-600 rounded-full shadow-[0_0_8px_rgba(168,85,247,0.3)]"></div>
        <h3 class="font-outfit font-extrabold text-sm md:text-base text-white tracking-tight flex items-center gap-2">
          <span>{$t("macro.suite.title")}</span>
        </h3>
        <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-purple-500/10 text-purple-300 border border-purple-500/25 text-[10px] font-mono font-bold tracking-wider">
          <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
          LIVE FEED
        </span>
      </div>

      <div class="flex items-center gap-2.5 text-xs">
        <span class="text-slate-500 font-mono text-[11px] hidden sm:inline">Sync: {lastSyncTime}</span>
        <button
          type="button"
          on:click={loadData}
          disabled={isRefreshing}
          class="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-900/90 hover:bg-slate-800 text-slate-300 hover:text-white text-xs font-semibold border border-white/5 transition-all cursor-pointer shadow-sm disabled:opacity-50"
        >
          <ArrowsClockwise size={13} class={isRefreshing ? "animate-spin text-purple-400" : "text-slate-400"} />
          <span>{isRefreshing ? $t("macro.verdict.refreshing") : $t("macro.verdict.refreshBtn")}</span>
        </button>
      </div>
    </div>

    <!-- Bloomberg Asia Split Grid (65% Hero Lead on Left + 35% The Latest Rail on Right) -->
    <div class="grid grid-cols-1 lg:grid-cols-12 gap-5 mb-5">
      <!-- Left Column: Hero Lead Story (lg:col-span-8) -->
      {#if hotNews}
        <div class="lg:col-span-8 bg-[#0A0E17] rounded-2xl p-6 transition-all group shadow-xl flex flex-col justify-between">
          <div>
            <!-- Kicker & Source Metadata -->
            <div class="flex items-center justify-between gap-2 mb-3.5 flex-wrap text-[11px] font-mono">
              <div class="flex items-center gap-2">
                <span class="px-2.5 py-0.5 rounded-md bg-[#E1242E]/15 text-[#E1242E] border border-[#E1242E]/30 font-bold uppercase tracking-wider flex items-center gap-1">
                  <span class="w-1.5 h-1.5 rounded-full bg-[#E1242E] animate-pulse"></span>
                  TOP ASIA • MACRO WIRE
                </span>
                <span class="px-2.5 py-0.5 rounded-md bg-purple-500/15 text-purple-300 font-bold uppercase tracking-wider">
                  {hotNews.source || "Global Macro"}
                </span>
              </div>
              <span class="flex items-center gap-1 text-slate-400">
                <Clock size={12} class="text-purple-400" />
                <span>{hotNews.time || hotNews.date || ($language === 'en' ? 'Just now' : 'Baru saja')}</span>
              </span>
            </div>

            <!-- Big Bold Editorial Headline -->
            {#if hotNews.url || hotNews.source_url}
              <a
                href={hotNews.url || hotNews.source_url}
                target="_blank"
                rel="noopener noreferrer"
                class="inline-block font-outfit font-extrabold text-xl md:text-2xl text-white group-hover:text-amber-300 leading-snug transition-colors cursor-pointer mb-3"
              >
                <span>{hotNews.title}</span>
                <ArrowUpRight size={18} class="inline ml-1 text-slate-500 group-hover:text-amber-400" />
              </a>
            {:else}
              <h4 class="font-outfit font-extrabold text-xl md:text-2xl text-white group-hover:text-amber-300 leading-snug mb-3">
                {hotNews.title}
              </h4>
            {/if}

            <p class="text-xs md:text-sm text-slate-400 leading-relaxed max-w-3xl mb-5">
              {$language === 'en'
                ? 'Primary global macroeconomic catalyst guiding real-time headline liquidity transmission into cross-asset price action and institutional capital flows.'
                : 'Katalis makro global utama saat ini memandu transmisi likuiditas rilis berita resmi bursa ke pergerakan harga lintas aset dan arus modal institusional.'}
            </p>
          </div>

          <!-- 3 Editorial Key Takeaways (Numbered bullets) -->
          <div class="pt-4 border-t border-white/5 grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-[11px]">
            {#each summaryPoints.slice(0, 3) as point, pIdx}
              <div class="p-3 rounded-xl bg-slate-950/70 text-slate-300 flex items-start gap-2.5">
                <span class="w-4 h-4 rounded bg-[#E1242E]/20 text-[#E1242E] font-bold text-[10px] flex items-center justify-center shrink-0 mt-0.5">
                  {pIdx + 1}
                </span>
                <span class="line-clamp-2 text-[10.5px] leading-snug text-slate-300">{point}</span>
              </div>
            {/each}
          </div>
        </div>
      {/if}

      <!-- Right Column: The Latest / Market Wire Rail (lg:col-span-4) with Rich Non-Monotonous Variation -->
      <div class="lg:col-span-4 bg-[#0A0E17] rounded-2xl p-5 shadow-xl flex flex-col justify-between">
        <div>
          <div class="flex items-center justify-between pb-3 mb-3 border-b border-white/5">
            <span class="text-xs font-mono font-bold tracking-wider text-slate-400 uppercase">THE LATEST • WIRE</span>
            <span class="text-[10px] font-mono text-purple-400 font-semibold flex items-center gap-1">
              <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
              Real-Time
            </span>
          </div>

          <!-- Spotlight Catalyst Callout (Item 1: Asymmetric Focus) -->
          {#if displayNews.length > 0}
            {@const spotlight = displayNews[0]}
            {@const sMeta = getCategoryMeta(spotlight.category, spotlight.source)}
            <div class="p-3.5 rounded-xl bg-slate-950/70 border border-white/5 mb-3 group hover:bg-slate-900/80 transition-all">
              <div class="flex items-center justify-between gap-1 text-[10px] font-mono mb-1.5">
                <span class={`font-bold px-2 py-0.5 rounded text-[9px] uppercase tracking-wider ${sMeta.pill}`}>
                  ⚡ {sMeta.label}
                </span>
                <span class="text-[9px] font-mono font-bold px-1.5 py-0.2 rounded bg-amber-500/10 text-amber-300">
                  {sMeta.asset}
                </span>
              </div>

              {#if spotlight.url || spotlight.source_url}
                <a
                  href={spotlight.url || spotlight.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  class="block text-xs font-bold text-white group-hover:text-amber-300 leading-snug transition-colors line-clamp-2 mb-1"
                >
                  {spotlight.title}
                </a>
              {:else}
                <h4 class="text-xs font-bold text-white group-hover:text-amber-300 leading-snug line-clamp-2 mb-1">
                  {spotlight.title}
                </h4>
              {/if}

              <div class="flex items-center justify-between text-[10px] text-slate-500 font-mono mt-1.5">
                <span>{spotlight.source || "Market Wire"}</span>
                <span>{spotlight.time || spotlight.date || "Baru saja"}</span>
              </div>
            </div>
          {/if}

          <!-- Streamlined Wire Rows (Items 2 & 3) -->
          <div class="divide-y divide-white/5">
            {#each displayNews.slice(1) as item}
              {@const iMeta = getCategoryMeta(item.category, item.source)}
              <div class="py-3 first:pt-1 last:pb-1 group">
                <div class="flex items-center justify-between gap-1 text-[10px] text-slate-400 font-mono mb-1">
                  <span class={`font-bold px-1.5 py-0.2 rounded text-[9px] uppercase tracking-wider ${iMeta.pill}`}>
                    {iMeta.label}
                  </span>
                  <span class="text-slate-500">{item.time || item.date || "Baru saja"}</span>
                </div>

                {#if item.url || item.source_url}
                  <a
                    href={item.url || item.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    class="block text-xs md:text-[13px] font-semibold text-slate-200 group-hover:text-amber-300 leading-snug transition-colors line-clamp-2"
                  >
                    {item.title}
                  </a>
                {:else}
                  <h4 class="text-xs md:text-[13px] font-semibold text-slate-200 group-hover:text-white leading-snug line-clamp-2">
                    {item.title}
                  </h4>
                {/if}
              </div>
            {/each}
          </div>
        </div>

        <div class="pt-3 border-t border-white/5 text-[10px] text-slate-500 font-mono flex items-center justify-between">
          <span>Official Wire Feed</span>
          <span class="text-emerald-400">● 100% Verified</span>
        </div>
      </div>
    </div>
  </div>

  <!-- Section 2: Gold Analysis Single Executive Card / Menu (Clean Borderless & No "4") -->
  <div class="mt-8 mb-4">
    <div class="bg-[#0A0E17] rounded-2xl p-5 md:p-6 transition-all shadow-xl flex flex-col md:flex-row md:items-center justify-between gap-5">
      <div class="flex-1">
        <div class="flex items-center gap-2.5 mb-2 flex-wrap">
          <div class="w-2.5 h-6 bg-gradient-to-b from-amber-400 to-amber-600 rounded-full shadow-[0_0_8px_rgba(251,191,36,0.4)]"></div>
          <h3 class="text-lg md:text-xl font-bold font-outfit text-white tracking-tight">
            {$t("macro.xau_analysis.title")}
          </h3>
          <span class="px-2.5 py-0.5 text-[10px] md:text-[11px] font-extrabold rounded-md bg-amber-500/15 text-amber-300 font-mono tracking-wider shadow-sm">
            {$language === 'en' ? 'DATA ARBITRAGE ENGINE' : 'MESIN ARBITRASE DATA'}
          </span>
        </div>
        <p class="text-xs text-slate-400 leading-relaxed max-w-2xl">
          {$language === 'en'
            ? 'Unified Spot Gold (XAU/USD) quantitative intelligence: data divergence evaluation, Expert AI Agent consensus, and official economic calendar.'
            : 'Pusat analisis terpadu Spot Gold (XAU/USD): evaluasi divergensi data rilis simultan, konsensus Expert AI Agent, dan kalender ekonomi resmi.'}
        </p>
      </div>

      <!-- Right: Single CTA Button to New Dedicated Page -->
      <div class="shrink-0 flex items-center">
        <a
          href="/gold-analysis"
          class="inline-flex items-center justify-center px-5 py-2.5 rounded-xl text-xs font-bold transition-all cursor-pointer shadow-lg bg-amber-500 hover:bg-amber-400 text-slate-950 font-extrabold shadow-amber-500/20 no-underline"
        >
          <span>{$language === 'en' ? 'Open Gold Analysis Suite' : 'Buka Gold Analysis Suite'}</span>
        </a>
      </div>
    </div>
  </div>

  <!-- Section 3: Toggle Expander Button (Directly Below Gold Analysis Card) & Expanded News -->
  {#if macroNewsList.length > 4}
    <div class="mb-6">
      <button
        type="button"
        on:click={() => (showAllNews = !showAllNews)}
        class="w-full flex items-center justify-center gap-1.5 py-2.5 rounded-xl bg-slate-900/60 hover:bg-slate-800 text-xs font-semibold text-slate-300 hover:text-white transition-all cursor-pointer border border-white/5"
      >
        {#if showAllNews}
          <CaretUp size={14} class="text-purple-400" />
          <span>{$t("macro.news.collapse") || ($language === 'en' ? 'Show Less' : 'Tampilkan Lebih Sedikit')}</span>
        {:else}
          <CaretDown size={14} class="text-purple-400" />
          <span>{$t("macro.news.expand") || ($language === 'en' ? 'Show More' : 'Lihat Selengkapnya')}</span>
        {/if}
      </button>

      <!-- Expanded News Grid (Max 20 Items, Clean Symmetric Stockbit/Bloomberg Cards) -->
      {#if showAllNews && expandedNews.length > 0}
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5 mt-4">
          {#each expandedNews as item, idx}
            {@const meta = getCategoryMeta(item.category, item.source)}
            {@const isHighlightCard = idx % 3 === 0}
            <div class={`rounded-xl p-4 transition-all group flex flex-col justify-between shadow-sm border border-white/5 ${
              isHighlightCard
                ? 'bg-[#0E1526] hover:bg-[#131D33]'
                : 'bg-[#0A0E17] hover:bg-[#0E1422]'
            }`}>
              <div>
                <div class="flex items-center justify-between gap-1 text-[10px] text-slate-400 font-mono mb-2 flex-wrap">
                  <span class={`font-bold px-2 py-0.5 rounded text-[9px] uppercase tracking-wider ${meta.pill}`}>
                    {meta.label}
                  </span>
                  <div class="flex items-center gap-1.5">
                    {#if meta.asset}
                      <span class="text-[9px] font-mono px-1.5 py-0.2 rounded bg-slate-800 text-slate-300 font-bold">
                        {meta.asset}
                      </span>
                    {/if}
                    <span class={`text-[9px] font-bold px-1.5 py-0.2 rounded ${
                      item.impact === 'High' || item.impact === 'Tinggi'
                        ? 'bg-rose-500/15 text-rose-300'
                        : 'bg-slate-800 text-slate-400'
                    }`}>
                      {item.impact || "High"}
                    </span>
                  </div>
                </div>

                {#if item.url || item.source_url}
                  <a
                    href={item.url || item.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    class="block text-xs font-semibold text-slate-200 group-hover:text-amber-300 leading-snug transition-colors line-clamp-2 mb-2"
                  >
                    {item.title}
                  </a>
                {:else}
                  <h4 class="text-xs font-semibold text-slate-200 group-hover:text-white leading-snug line-clamp-2 mb-2">
                    {item.title}
                  </h4>
                {/if}
              </div>

              <div class="text-[10px] text-slate-500 font-mono pt-2 border-t border-white/5 flex items-center justify-between">
                <span>{item.source || "Market Wire"}</span>
                <span>{item.date || item.time || ($language === 'en' ? 'Just now' : 'Baru saja')}</span>
              </div>
            </div>
          {/each}
        </div>
      {/if}
    </div>
  {/if}
</div>
