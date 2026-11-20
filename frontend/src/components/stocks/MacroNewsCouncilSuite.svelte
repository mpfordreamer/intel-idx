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

<div class="w-full mt-8 pt-8 border-t border-slate-800/80 text-white font-inter">
  <!-- Section 1: Kawat Berita Makro Global & Komoditas (Editorial Split Layout Antislop) -->
  <div class="mb-10">
    <div class="flex items-center justify-between gap-3 mb-4 flex-wrap">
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
          class="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-900/90 hover:bg-slate-800 text-slate-300 hover:text-white text-xs font-semibold border border-slate-700/80 transition-all cursor-pointer shadow-sm disabled:opacity-50"
        >
          <ArrowsClockwise size={13} class={isRefreshing ? "animate-spin text-purple-400" : "text-slate-400"} />
          <span>{isRefreshing ? $t("macro.verdict.refreshing") : $t("macro.verdict.refreshBtn")}</span>
        </button>
      </div>
    </div>

    <!-- 1. Hot News Highlight (Featured Lead Story on Top) -->
    {#if hotNews}
      <div class="bg-[#0A0E17] border border-white/10 hover:border-purple-500/40 rounded-2xl p-5 md:p-6 transition-all group shadow-lg mb-4">
        <div class="flex items-center justify-between gap-2 mb-3 flex-wrap text-[11px] font-mono">
          <div class="flex items-center gap-2">
            <span class="px-2.5 py-0.5 rounded-md bg-[#E1242E]/15 text-[#E1242E] border border-[#E1242E]/30 font-bold uppercase tracking-wider flex items-center gap-1">
              <Lightning size={12} class="animate-pulse" />
              HOT NEWS
            </span>
            <span class="px-2.5 py-0.5 rounded-md bg-purple-500/15 text-purple-300 border border-purple-500/30 font-bold uppercase tracking-wider">
              {hotNews.source || "Global Macro News"}
            </span>
          </div>
          <span class="flex items-center gap-1 text-slate-400">
            <Clock size={12} class="text-purple-400" />
            <span>{hotNews.time || hotNews.date || "Baru saja"}</span>
          </span>
        </div>

        {#if hotNews.url || hotNews.source_url}
          <a
            href={hotNews.url || hotNews.source_url}
            target="_blank"
            rel="noopener noreferrer"
            class="inline-block font-outfit font-extrabold text-base md:text-xl text-white group-hover:text-purple-300 leading-snug transition-colors cursor-pointer mb-2.5"
          >
            <span>{hotNews.title}</span>
            <ArrowUpRight size={16} class="inline ml-1 text-slate-500 group-hover:text-purple-400" />
          </a>
        {:else}
          <h4 class="font-outfit font-extrabold text-base md:text-xl text-white group-hover:text-purple-300 leading-snug mb-2.5">
            {hotNews.title}
          </h4>
        {/if}

        <p class="text-xs text-slate-400 leading-relaxed max-w-3xl mb-4">
          {$language === 'en'
            ? 'Key global macroeconomic catalyst guiding real-time headline liquidity transmission into cross-asset price action and institutional capital flows.'
            : 'Katalis makro global utama saat ini memandu transmisi likuiditas rilis berita resmi bursa ke pergerakan harga lintas aset dan arus modal institusional.'}
        </p>

        <!-- 3 Executive Takeaways -->
        <div class="pt-3 border-t border-white/5 grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-[11px]">
          {#each summaryPoints.slice(0, 3) as point, pIdx}
            <div class="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800/80 text-slate-300 flex items-start gap-2">
              <span class="w-4 h-4 rounded bg-[#E1242E]/20 text-[#E1242E] font-bold text-[9px] flex items-center justify-center shrink-0 mt-0.5">
                {pIdx + 1}
              </span>
              <span class="line-clamp-2 text-[10px] leading-tight">{point}</span>
            </div>
          {/each}
        </div>
      </div>
    {/if}

    <!-- 2. 3 Display News (Under Hot News) -->
    <div class="grid grid-cols-1 md:grid-cols-3 gap-3 mb-3">
      {#each displayNews as item}
        <div class="bg-[#0A0E17] hover:bg-[#0E1422] border border-white/10 hover:border-purple-500/30 rounded-xl p-4 transition-all group flex flex-col justify-between shadow-sm">
          <div>
            <div class="flex items-center justify-between gap-1 text-[10px] text-slate-400 font-mono mb-2">
              <span class="px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700 font-semibold uppercase tracking-wider text-[9px]">
                {item.source || "Market Wire"}
              </span>
              <span class="text-[9px] font-bold px-1.5 py-0.2 rounded border {item.impact === 'High' || item.impact === 'Tinggi' ? 'bg-rose-500/15 text-rose-300 border-rose-500/30' : 'bg-slate-800 text-slate-400 border-slate-700'}">
                {item.impact || "High"}
              </span>
            </div>

            {#if item.url || item.source_url}
              <a
                href={item.url || item.source_url}
                target="_blank"
                rel="noopener noreferrer"
                class="block text-xs md:text-sm font-semibold text-slate-200 group-hover:text-purple-300 leading-snug transition-colors line-clamp-2 mb-2"
              >
                {item.title}
              </a>
            {:else}
              <h4 class="text-xs md:text-sm font-semibold text-slate-200 group-hover:text-white leading-snug line-clamp-2 mb-2">
                {item.title}
              </h4>
            {/if}
          </div>

          <div class="text-[10px] text-slate-500 font-mono pt-2 border-t border-white/5 flex items-center justify-between">
            <span>{item.date || item.time || "Baru saja"}</span>
            {#if item.category}
              <span class="text-slate-400 text-[9px]">{item.category}</span>
            {/if}
          </div>
        </div>
      {/each}
    </div>

    <!-- 3. Expanded News (Up to 20 News Items) -->
    {#if showAllNews && expandedNews.length > 0}
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 mb-3">
        {#each expandedNews as item}
          <div class="bg-[#0A0E17]/90 hover:bg-[#0E1422] border border-white/10 hover:border-purple-500/30 rounded-xl p-3.5 transition-all group flex flex-col justify-between shadow-sm">
            <div>
              <div class="flex items-center justify-between gap-1 text-[10px] text-slate-400 font-mono mb-1.5">
                <span class="px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700 font-semibold uppercase tracking-wider text-[9px]">
                  {item.source || "Market Wire"}
                </span>
                <span class="text-[9px] font-bold px-1.5 py-0.2 rounded border {item.impact === 'High' || item.impact === 'Tinggi' ? 'bg-rose-500/15 text-rose-300 border-rose-500/30' : 'bg-slate-800 text-slate-400 border-slate-700'}">
                  {item.impact || "High"}
                </span>
              </div>

              {#if item.url || item.source_url}
                <a
                  href={item.url || item.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  class="block text-xs font-semibold text-slate-200 group-hover:text-purple-300 leading-snug transition-colors line-clamp-2 mb-1.5"
                >
                  {item.title}
                </a>
              {:else}
                <h4 class="text-xs font-semibold text-slate-200 group-hover:text-white leading-snug line-clamp-2 mb-1.5">
                  {item.title}
                </h4>
              {/if}
            </div>

            <div class="text-[10px] text-slate-500 font-mono pt-2 border-t border-white/5 flex items-center justify-between">
              <span>{item.date || item.time || "Baru saja"}</span>
            </div>
          </div>
        {/each}
      </div>
    {/if}

    <!-- Toggle Expander Button -->
    {#if macroNewsList.length > 4}
      <button
        type="button"
        on:click={() => (showAllNews = !showAllNews)}
        class="w-full flex items-center justify-center gap-1.5 py-2.5 rounded-xl bg-slate-900/60 hover:bg-slate-800 border border-slate-800 text-xs font-semibold text-slate-300 hover:text-white transition-all cursor-pointer"
      >
        {#if showAllNews}
          <CaretUp size={14} class="text-purple-400" />
          <span>{$t("macro.news.collapse") || "Tampilkan Lebih Sedikit"}</span>
        {:else}
          <CaretDown size={14} class="text-purple-400" />
          <span>{$t("macro.news.expand") || "Lihat Selengkapnya"} ({Math.min(expandedNews.length, 17)} Berita Lainnya)</span>
        {/if}
      </button>
    {/if}
  </div>

  <!-- Section 2: Gold Analysis Single Executive Card / Menu -->
  <div class="mt-8 mb-6">
    <div class="bg-[#0A0E17] border border-amber-500/30 hover:border-amber-500/50 rounded-2xl p-5 md:p-6 transition-all shadow-xl flex flex-col md:flex-row md:items-center justify-between gap-5">
      <div class="flex-1">
        <div class="flex items-center gap-2.5 mb-2 flex-wrap">
          <div class="w-2.5 h-6 bg-gradient-to-b from-amber-400 to-amber-600 rounded-full shadow-[0_0_8px_rgba(251,191,36,0.4)]"></div>
          <h3 class="text-lg md:text-xl font-bold font-outfit text-white tracking-tight">
            {$t("macro.xau_analysis.title")}
          </h3>
          <span class="px-2.5 py-0.5 text-[10px] md:text-[11px] font-extrabold rounded-md bg-amber-500/15 text-amber-300 border border-amber-500/30 font-mono tracking-wider shadow-sm">
            MESIN ARBITRASE 4 DATA
          </span>
        </div>
        <p class="text-xs text-slate-400 leading-relaxed max-w-2xl">
          {$language === 'en'
            ? 'Unified Spot Gold (XAU/USD) quantitative intelligence: 4-data divergence evaluation, Expert AI Agent consensus, and official economic calendar.'
            : 'Pusat analisis terpadu Spot Gold (XAU/USD): evaluasi divergensi 4 rilis data simultan, konsensus Expert AI Agent, dan kalender ekonomi resmi.'}
        </p>
      </div>

      <!-- Right: Single CTA Button to New Dedicated Page -->
      <div class="shrink-0 flex items-center">
        <a
          href="/gold-analysis"
          class="inline-flex items-center justify-center px-5 py-2.5 rounded-xl text-xs font-bold transition-all cursor-pointer shadow-lg bg-amber-500 hover:bg-amber-400 text-slate-950 font-extrabold shadow-amber-500/20 no-underline"
        >
          <span>Buka Gold Analysis Suite</span>
        </a>
      </div>
    </div>
  </div>
</div>
