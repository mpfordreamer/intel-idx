<script lang="ts">
  import { onMount } from 'svelte';
  import { t, language } from '../../lib/i18n';
  import {
    Sparkle,
    Clock,
    Tag,
    Globe,
    ArrowsClockwise,
    CaretRight,
    CaretLeft,
    Newspaper,
    Buildings,
    ShieldCheck,
    ChartBar,
    TrendUp,
    TrendDown,
    ArrowUpRight,
    ArrowDownRight,
    Minus,
    CaretDown,
    CaretUp,
    CalendarBlank
  } from 'phosphor-svelte';
  import { clientCacheDB } from '../../models/clientCacheDB';

  let activeTab: 'auto-verdict' | 'calendar' | 'council' = 'auto-verdict';
  let isRefreshing = false;
  let lastSyncTime = new Date().toLocaleTimeString();

  // News items state - supports top 3 by default and expands up to max 10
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

  // Automated Scraped News and AI Decision State
  let autoVerdict = {
    headline: "Rilis Data Ketenagakerjaan dan Penurunan Suku Bunga Global",
    sentiment: "BULLISH BIAS",
    recommendation: "🎯 Rekomendasi : STRONG BUY AKUMULASI",
    tradingAction: "MOMENTUM BREAKOUT BUY",
    tradingActionDesc: "Eksekusi beli instan pada breakout level kunci atau akumulasi cepat saat harga menguji batas order block likuiditas pasca rilis berita.",
    pipsEstimate: "+180 s/d +320 Pips Ekspansi Harga",
    tacticalPlaybook: "Akumulasi bertahap pada batas likuiditas harga saat terjadi retest koreksi minor di sesi New York.",
    bullishCount: 11,
    bearishCount: 2,
    neutralCount: 2,
    latestNewsTitle: "US Initial Jobless Claims dan Aktivitas Serapan ETF Spot Wall Street",
    newsSource: "Global Macro Institutional Feed",
    scrapedAgo: "3 menit lalu"
  };

  let expertSynthesisSummary: any = null;

  // Economic Calendar Events
  let calendarEvents: any[] = [];
  let calendarLoading = false;
  let selectedImpactFilter: number | null = null;
  let selectedCurrencyFilter: string = "ALL";
  let calendarTimeRange: 'all' | 'upcoming' | 'today' | 'week' = 'all';

  const todayIsoDate = new Date().toISOString().split('T')[0];

  $: displayedNews = showAllNews
    ? (allMacroNews.length > 0 ? allMacroNews.slice(0, 10) : defaultTop3)
    : (allMacroNews.length > 0 ? allMacroNews.slice(0, 3) : defaultTop3);

  // Dynamic AI Specialist Desks from Scraped News Analysis
  let dynamicDesksFromAI: any[] = [];

  const defaultEnDesks = [
    { id: 1, name: "Dean Vance", title: "50-Yr Macro Dean", bias: "BULLISH", conviction: 95, pips: "+250 Pips", thesis: "Global liquidity expansion and falling sovereign yields pave the way for a structural expansion rally across reserve assets." },
    { id: 2, name: "Macro Interest Rates Analyst", title: "US Yields & Dollar Specialist", bias: "BEARISH", conviction: 78, pips: "-120 Pips", thesis: "Potential yield spikes above consensus could elevate the dollar index, testing asset prices near key support." },
    { id: 3, name: "Global Geopolitics Analyst", title: "Regional Risk & Conflict Specialist", bias: "BULLISH", conviction: 91, pips: "+200 Pips", thesis: "Maritime transit friction and trade fragmentation sustain a high safe-haven risk premium regardless of short-term noise." },
    { id: 4, name: "Risk Management Analyst", title: "Market Traps & Liquidity Manager", bias: "NEUTRAL", conviction: 82, pips: "±50 Pips", thesis: "Crowded one-sided retail positioning is prone to liquidity sweeps before the primary continuation leg unfolds." },
    { id: 5, name: "Central Bank Reserves Analyst", title: "Official Sector Gold De-dollarization", bias: "BULLISH", conviction: 96, pips: "+300 Pips", thesis: "Unabated gold bullion accumulation by emerging central banks provides an unconditional structural floor." },
    { id: 6, name: "SMC & Order Flow Analyst", title: "Institutional Order Blocks & Imbalances", bias: "BULLISH", conviction: 94, pips: "+280 Pips", thesis: "Market structure confirms fresh bullish order blocks with unmitigated buy-side liquidity targets overhead." },
    { id: 7, name: "Market Volatility Analyst", title: "Options Surface & Standard Deviation", bias: "NEUTRAL", conviction: 78, pips: "±140 Pips", thesis: "Implied volatility compression ahead of major releases signals a two-way whipsaw in the knee-jerk reaction window." },
    { id: 8, name: "Commodity & Inflation Analyst", title: "Physical Energy & Real Inflation", bias: "BULLISH", conviction: 88, pips: "+170 Pips", thesis: "Rising operational extraction costs and firm energy benchmarks serve as an inflation hedge against paper currency dilution." },
    { id: 9, name: "Institutional Flows Analyst", title: "CFTC Commitments of Traders Specialist", bias: "BULLISH", conviction: 89, pips: "+210 Pips", thesis: "Commitments of Traders reporting demonstrates institutional asset managers consistently accumulating net-long exposure." },
    { id: 10, name: "Global Liquidity Analyst", title: "Central Bank Balance Sheets & M2", bias: "BULLISH", conviction: 93, pips: "+260 Pips", thesis: "Aggregate global M2 money supply growth has inflected upward, historically driving strong tailwinds for real assets." },
    { id: 11, name: "Retail Sentiment Analyst", title: "Crowd Psychology & Contrarian Fade", bias: "BULLISH", conviction: 85, pips: "+180 Pips", thesis: "Heavy retail short exposure creates an ideal wall of worry enabling smart money to drive upward continuation." },
    { id: 12, name: "News Catalyst Analyst", title: "Cross-News Sequence & Lag Specialist", bias: "NEUTRAL", conviction: 76, pips: "±110 Pips", thesis: "Catalyst chain reactions across jobs, inflation, and rate expectations require multi-week structural absorption." },
    { id: 13, name: "Chief Investment Strategist", title: "Multi-Asset Strategic Allocation", bias: "BULLISH", conviction: 90, pips: "+220 Pips", thesis: "Institutional portfolio rebalancing shows calculated capital flows from elevated paper assets to tangible stores of value." },
    { id: 14, name: "Warren Buffett", title: "Intrinsic Value & Moat Strategy", bias: "BULLISH", conviction: 94, pips: "+250 Pips", thesis: "Holding durable real assets purchased with a conservative margin of safety offers the best defense against long-term purchasing power loss." },
    { id: 15, name: "Jerome Powell", title: "Fed Monetary Policy Official", bias: "NEUTRAL", conviction: 88, pips: "-160 Pips", thesis: "Monetary policy adjustments remain strictly data-dependent on labor market health and sustainable inflation convergence." }
  ];

  const defaultIdDesks = [
    { id: 1, name: "Dean Vance", title: "Kepala Analis Makro 50 Tahun", bias: "BULLISH", conviction: 95, pips: "+250 Pips", thesis: "Siklus likuiditas global dan penurunan imbal hasil riil obligasi membuka jalan bagi reli ekspansi aset acuan." },
    { id: 2, name: "Analis Suku Bunga Makro", title: "Spesialis Imbal Hasil & Dolar AS", bias: "BEARISH", conviction: 78, pips: "-120 Pips", thesis: "Potensi lonjakan imbal hasil di atas konsensus dapat mengangkat indeks dolar dan menguji harga aset di area support." },
    { id: 3, name: "Analis Geopolitik Global", title: "Analis Risiko Kawasan & Perang", bias: "BULLISH", conviction: 91, pips: "+200 Pips", thesis: "Eskalasi logistik maritim dan fragmentasi perdagangan mempertahankan premi risiko lindung nilai tetap tinggi." },
    { id: 4, name: "Analis Manajemen Risiko", title: "Analis Jebakan Pasar & Likuiditas", bias: "NEUTRAL", conviction: 82, pips: "±50 Pips", thesis: "Posisi ritel yang terlalu searah rentan memicu sapuan likuiditas dua arah sebelum pergerakan utama berlanjut." },
    { id: 5, name: "Analis Cadangan Bank Sentral", title: "Analis Devisa Emas Bank Sentral", bias: "BULLISH", conviction: 96, pips: "+300 Pips", thesis: "Pembelian teratur cadangan devisa emas oleh bank sentral negara berkembang membentuk lantai harga struktural kokoh." },
    { id: 6, name: "Analis Teknis & Smart Money", title: "Analis Order Block & FVG", bias: "BULLISH", conviction: 94, pips: "+280 Pips", thesis: "Struktur harga mengonfirmasi pembentukan order block valid dengan target area likuiditas atas yang belum terserap." },
    { id: 7, name: "Analis Volatilitas Pasar", title: "Analis Opsi & Deviasi Standar", bias: "NEUTRAL", conviction: 78, pips: "±140 Pips", thesis: "Kompresi volatilitas tersirat sebelum rilis berita besar mengindikasikan lonjakan deviasi dua arah dalam fase awal." },
    { id: 8, name: "Analis Komoditas & Inflasi", title: "Analis Pasokan Energi & Minyak", bias: "BULLISH", conviction: 88, pips: "+170 Pips", thesis: "Kenaikan biaya produksi riil dan stabilitas harga energi menjadi jangkar proteksi terhadap penurunan daya beli uang fiat." },
    { id: 9, name: "Analis Arus Dana Institusi", title: "Analis Komitmen Pedagang COT", bias: "BULLISH", conviction: 89, pips: "+210 Pips", thesis: "Laporan komitmen pedagang membuktikan institusi besar terus menambah posisi beli bersih melampaui rata-rata historis." },
    { id: 10, name: "Analis Likuiditas Global", title: "Analis Pasokan Uang M2 Dunia", bias: "BULLISH", conviction: 93, pips: "+260 Pips", thesis: "Pertumbuhan pasokan uang beredar gabungan bank sentral utama dunia mencatat infleksi naik yang memperkuat aset riil." },
    { id: 11, name: "Analis Sentimen Pasar Ritel", title: "Analis Kontrarian Posisi Ritel", bias: "BULLISH", conviction: 85, pips: "+180 Pips", thesis: "Tingkat keraguan dan posisi jual pasar ritel menciptakan dinding keraguan ideal untuk kelanjutan tren bullish institusional." },
    { id: 12, name: "Analis Rantai Katalis Berita", title: "Pelacak Dampak Berita Berantai", bias: "NEUTRAL", conviction: 76, pips: "±110 Pips", thesis: "Efek berantai antara data inflasi, ketenagakerjaan, dan arah kebijakan suku bunga membutuhkan konfirmasi multi-pekan." },
    { id: 13, name: "Kepala Strategi Investasi", title: "Pengarah Alokasi Portofolio", bias: "BULLISH", conviction: 90, pips: "+220 Pips", thesis: "Realokasi modal institusional global secara terukur berpindah dari aset kertas mahal ke komoditas riil berwujud." },
    { id: 14, name: "Warren Buffett", title: "Tokoh Investasi Nilai Intrinsik", bias: "BULLISH", conviction: 94, pips: "+250 Pips", thesis: "Kepemilikan aset riil bermutu tinggi dengan margin keamanan memadai adalah pertahanan terbaik melawan depresiasi modal jangka panjang." },
    { id: 15, name: "Jerome Powell", title: "Pejabat Reaksi Kebijakan The Fed", bias: "NEUTRAL", conviction: 88, pips: "-160 Pips", thesis: "Arah penyesuaian suku bunga acuan sepenuhnya bergantung pada kesinambungan data tenaga kerja dan pelonggaran tekanan inflasi." }
  ];

  $: specialistDesks = (() => {
    const baseList = $language === 'en' ? defaultEnDesks : defaultIdDesks;
    if (dynamicDesksFromAI && dynamicDesksFromAI.length > 0) {
      const aiMap = new Map(dynamicDesksFromAI.map((d: any) => [d.agent_id, d]));
      return baseList.map((base) => {
        const aiItem: any = aiMap.get(base.id);
        if (aiItem) {
          return {
            ...base,
            bias: aiItem.bias || base.bias,
            conviction: aiItem.conviction_pct || base.conviction,
            pips: aiItem.pips_impact_estimate || base.pips,
            thesis: aiItem.argument_text || base.thesis
          };
        }
        return base;
      });
    }
    return baseList;
  })();

  async function loadData() {
    isRefreshing = true;
    try {
      // 1. Fetch Latest Market News - max 10 news items
      try {
        isNewsLoading = true;
        const nRes = await fetch("http://localhost:8045/api/v1/news/feed?market=macro&limit=10");
        if (nRes.ok) {
          const nJson = await nRes.json();
          const items = nJson.data || nJson || [];
          if (Array.isArray(items) && items.length > 0) {
            allMacroNews = items.slice(0, 10);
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

      // 2. Fetch Automated AI Decision
      try {
        const decRes = await fetch("http://localhost:8045/api/v1/news/ai-decision");
        if (decRes.ok) {
          const dec = await decRes.json();
          if (dec.catalyst) {
            autoVerdict.headline = dec.catalyst;
            autoVerdict.latestNewsTitle = dec.catalyst;
          }
          if (dec.news_source) autoVerdict.newsSource = dec.news_source;
          if (dec.scraped_ago) autoVerdict.scrapedAgo = dec.scraped_ago;
          if (dec.recommendation) autoVerdict.recommendation = dec.recommendation;
          if (dec.trading_action) autoVerdict.tradingAction = dec.trading_action;
          if (dec.trading_action_desc) {
            autoVerdict.tradingActionDesc = typeof dec.trading_action_desc === 'object'
              ? (dec.trading_action_desc[$language] || dec.trading_action_desc.id)
              : dec.trading_action_desc;
          }
          if (dec.estimated_move) autoVerdict.pipsEstimate = dec.estimated_move;
          if (dec.tactical_guidance) autoVerdict.tacticalPlaybook = dec.tactical_guidance;
          if (dec.expert_synthesis_summary) {
            expertSynthesisSummary = dec.expert_synthesis_summary;
          }
          if (dec.consensus) {
            autoVerdict.bullishCount = dec.consensus.bullish_count;
            autoVerdict.bearishCount = dec.consensus.bearish_count;
            autoVerdict.neutralCount = dec.consensus.neutral_count;
            autoVerdict.sentiment = dec.consensus.bullish_count >= 10 ? "BULLISH BIAS" : (dec.consensus.bearish_count >= 10 ? "BEARISH BIAS" : "NEUTRAL RANGE");
          }
          if (dec.council_arguments && Array.isArray(dec.council_arguments.arguments)) {
            dynamicDesksFromAI = dec.council_arguments.arguments;
          }
          if (dec.executive_summary_points && typeof dec.executive_summary_points === 'object') {
            dynamicSummaryPoints = dec.executive_summary_points;
          }
          autoVerdict = { ...autoVerdict };
          await clientCacheDB.saveNavbarCategoryCache("xau", "ai_decision", dec, 900000);
        }
      } catch (err) {
        console.warn("Could not fetch live AI decision, using cache fallback", err);
        try {
          const cachedDec = await clientCacheDB.getNavbarCategoryCache<any>("xau", "ai_decision");
          if (cachedDec && cachedDec.data) {
            if (cachedDec.data.catalyst) {
              autoVerdict.headline = cachedDec.data.catalyst;
              autoVerdict.latestNewsTitle = cachedDec.data.catalyst;
            }
            if (cachedDec.data.news_source) autoVerdict.newsSource = cachedDec.data.news_source;
            if (cachedDec.data.scraped_ago) autoVerdict.scrapedAgo = cachedDec.data.scraped_ago;
            if (cachedDec.data.recommendation) autoVerdict.recommendation = cachedDec.data.recommendation;
            if (cachedDec.data.trading_action) autoVerdict.tradingAction = cachedDec.data.trading_action;
            if (cachedDec.data.trading_action_desc) {
              autoVerdict.tradingActionDesc = typeof cachedDec.data.trading_action_desc === 'object'
                ? (cachedDec.data.trading_action_desc[$language] || cachedDec.data.trading_action_desc.id)
                : cachedDec.data.trading_action_desc;
            }
            if (cachedDec.data.estimated_move) autoVerdict.pipsEstimate = cachedDec.data.estimated_move;
            if (cachedDec.data.tactical_guidance) autoVerdict.tacticalPlaybook = cachedDec.data.tactical_guidance;
            if (cachedDec.data.expert_synthesis_summary) {
              expertSynthesisSummary = cachedDec.data.expert_synthesis_summary;
            }
            if (cachedDec.data.consensus) {
              autoVerdict.bullishCount = cachedDec.data.consensus.bullish_count;
              autoVerdict.bearishCount = cachedDec.data.consensus.bearish_count;
              autoVerdict.neutralCount = cachedDec.data.consensus.neutral_count;
              autoVerdict.sentiment = cachedDec.data.consensus.bullish_count >= 10 ? "BULLISH BIAS" : (cachedDec.data.consensus.bearish_count >= 10 ? "BEARISH BIAS" : "NEUTRAL RANGE");
            }
            if (cachedDec.data.council_arguments && Array.isArray(cachedDec.data.council_arguments.arguments)) {
              dynamicDesksFromAI = cachedDec.data.council_arguments.arguments;
            }
            if (cachedDec.data.executive_summary_points && typeof cachedDec.data.executive_summary_points === 'object') {
              dynamicSummaryPoints = cachedDec.data.executive_summary_points;
            }
            autoVerdict = { ...autoVerdict };
          }
        } catch {
          // ignore cache read error
        }
      }

      // 3. Fetch Economic Calendar
      calendarLoading = true;
      let res = await fetch("http://localhost:8045/api/v1/news/calendar?limit=100");
      if (!res.ok) {
        res = await fetch("http://localhost:8045/api/v1/macro/calendar?limit=100");
      }
      if (res.ok) {
        const json = await res.json();
        calendarEvents = json.events || json || [];
        await clientCacheDB.saveNavbarCategoryCache("xau", "calendar_events", calendarEvents, 1800000);
      } else {
        const cached = await clientCacheDB.getNavbarCategoryCache<any[]>("xau", "calendar_events");
        if (cached && cached.data) {
          calendarEvents = cached.data;
        }
      }
    } catch {
      const cached = await clientCacheDB.getNavbarCategoryCache<any[]>("xau", "calendar_events");
      if (cached && cached.data) {
        calendarEvents = cached.data;
      }
    } finally {
      calendarLoading = false;
      isRefreshing = false;
      lastSyncTime = new Date().toLocaleTimeString();
    }
  }

  onMount(() => {
    loadData();
  });

  $: filteredCalendarEvents = calendarEvents
    .filter((ev) => {
      if (selectedImpactFilter && ev.impact !== selectedImpactFilter) return false;
      if (selectedCurrencyFilter !== "ALL" && ev.country !== selectedCurrencyFilter) return false;
      if (calendarTimeRange === 'today') {
        return ev.date === todayIsoDate;
      }
      if (calendarTimeRange === 'week') {
        const evDate = new Date(ev.date);
        const today = new Date(todayIsoDate);
        const diffDays = (evDate.getTime() - today.getTime()) / (1000 * 3600 * 24);
        return diffDays >= -2 && diffDays <= 7;
      }
      if (calendarTimeRange === 'upcoming') {
        if (ev.date < todayIsoDate) return false;
        if (ev.date > todayIsoDate) return true;
        return !ev.actual || ev.actual === '—' || ev.actual === '-' || ev.actual === '' || ev.status_label === 'UPCOMING' || ev.status_label === 'PENDING_TODAY';
      }
      return true;
    })
    .sort((a, b) => {
      const dateA = `${a.date || ''} ${a.time || ''}`;
      const dateB = `${b.date || ''} ${b.time || ''}`;
      return dateA.localeCompare(dateB);
    });
</script>

<div class="w-full mt-8 pt-8 border-t border-slate-800/80 text-white font-inter">
  <!-- Global Market Sessions Header Strip -->
  <div class="bg-[#0B1120] border border-slate-800 rounded-2xl px-4 md:px-6 py-3 mb-6 flex flex-wrap items-center justify-between gap-3 text-xs">
    <div class="flex items-center gap-3 text-[11px]">
      <span class="text-slate-400 font-bold uppercase tracking-wider">{$t("macro.sessions.title")}</span>
      <span class="flex items-center gap-1.5 px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
        <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
        London: {$t("macro.sessions.open")}
      </span>
      <span class="flex items-center gap-1.5 px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
        <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
        New York: {$t("macro.sessions.open")}
      </span>
      <span class="hidden sm:flex items-center gap-1.5 px-2 py-0.5 rounded bg-slate-900 text-slate-500 border border-slate-800">
        <span class="w-1.5 h-1.5 rounded-full bg-slate-600"></span>
        Tokyo: {$t("macro.sessions.closed")}
      </span>
    </div>

    <div class="flex items-center gap-4 text-[11px] font-mono">
      <div><span class="text-slate-500">XAU:</span> <span class="text-amber-400 font-bold">$2,742.50</span> <span class="text-emerald-400">+0.68%</span></div>
      <div><span class="text-slate-500">DXY:</span> <span class="text-slate-200 font-bold">104.25</span> <span class="text-rose-400">-0.18%</span></div>
      <div class="hidden sm:block"><span class="text-slate-500">US10Y:</span> <span class="text-slate-200 font-bold">4.24%</span></div>
      <div><span class="text-slate-500">BTC:</span> <span class="text-amber-400 font-bold">$68,400</span> <span class="text-emerald-400">+2.1%</span></div>
    </div>
  </div>

  <!-- Suite Section Title -->
  <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
    <div>
      <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-purple-500/30 bg-purple-500/10 text-purple-300 text-xs font-semibold mb-2">
        <Globe size={14} class="text-purple-400" />
        <span>{$t("macro.suite.title")}</span>
      </div>
      <p class="text-xs md:text-sm text-slate-400">
        {$t("macro.suite.subtitle")}
      </p>
    </div>

    <div class="flex items-center gap-2 text-xs">
      <span class="text-slate-500 font-mono text-[11px]">Sync: {lastSyncTime}</span>
      <button
        type="button"
        on:click={loadData}
        disabled={isRefreshing}
        class="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium border border-slate-700 transition-all cursor-pointer"
      >
        <ArrowsClockwise size={13} class={isRefreshing ? "animate-spin text-purple-400" : ""} />
        <span>{isRefreshing ? $t("macro.verdict.refreshing") : $t("macro.verdict.refreshBtn")}</span>
      </button>
    </div>
  </div>

  <!-- AI Executive Summary and Breaking News Stack - 1 Grid Top-Bottom Layout -->
  <div class="flex flex-col gap-6 mb-8">
    <!-- Top Section: Ringkasan Eksekutif AI Makro Global - 1 Grid Full Width -->
    <div class="w-full bg-gradient-to-br from-slate-900/95 via-[#0F172A] to-slate-900/90 border border-slate-800 rounded-2xl p-5 md:p-6 shadow-xl">
      <div class="flex items-center justify-between gap-2 mb-4">
        <div class="flex items-center gap-2">
          <Sparkle size={18} class="text-amber-400 animate-pulse" />
          <h3 class="font-outfit font-bold text-sm md:text-base text-white">
            {$t("macro.summary.title")}
          </h3>
        </div>
        <span class="text-[10px] font-bold px-2.5 py-0.5 rounded-full border bg-emerald-500/15 text-emerald-300 border-emerald-500/30">
          {$t("macro.summary.badge")}
        </span>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-3 gap-3 mb-4">
        {#each summaryPoints as point, idx}
          <div class="flex items-start gap-2.5 bg-slate-950/40 p-3 rounded-xl border border-slate-800/60">
            <span class="flex items-center justify-center w-5 h-5 rounded-md bg-[#E1242E]/20 text-[#E1242E] font-bold text-[10px] shrink-0 mt-0.5">
              {idx + 1}
            </span>
            <span class="text-xs text-slate-300 leading-relaxed">{point}</span>
          </div>
        {/each}
      </div>

      <div class="pt-3 border-t border-slate-800/80 text-[10px] text-slate-500 flex items-center justify-between font-mono">
        <span>Global Macro & CME Comex Intelligence</span>
        <span class="text-emerald-400 font-semibold">100% Verified Feed</span>
      </div>
    </div>

    <!-- Bottom Section: Breaking News Cards with Selengkapnya Expander - Up to 10 News -->
    <div class="w-full flex flex-col space-y-3">
      <div class="flex items-center justify-between px-1 mb-1">
        <div class="flex items-center gap-2">
          <Newspaper size={16} class="text-purple-400" />
          <h3 class="font-outfit font-bold text-sm text-white">
            {$t("macro.top3.title")}
          </h3>
        </div>
        <span class="text-[11px] text-slate-500 font-mono">
          {$language === 'en' ? "Daily Scraper 06:00 WIB" : "Scraper Harian 06.00 WIB"}
        </span>
      </div>

      <div class="grid grid-cols-1 gap-3">
        {#each (displayedNews.length > 0 ? displayedNews : defaultTop3) as item}
          <div class="bg-slate-900/70 hover:bg-slate-900 border border-slate-800 hover:border-purple-500/40 rounded-xl p-3.5 transition-all duration-200 group flex items-start justify-between gap-3 shadow-md">
            <div class="flex-1">
              <div class="flex items-center gap-2 text-[10px] text-slate-400 font-mono mb-1.5 flex-wrap">
                {#if item.url || item.source_url}
                  <a
                    href={item.url || item.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-purple-500/15 hover:bg-purple-500/30 text-purple-300 hover:text-white border border-purple-500/30 hover:border-purple-400/60 font-bold uppercase tracking-wider transition-all cursor-pointer"
                    title={$language === 'en' ? "Open publisher article" : "Buka artikel penerbit"}
                  >
                    <span>{item.source || "Global Macro News"}</span>
                    <ArrowUpRight size={11} class="text-purple-400 group-hover:text-purple-200" />
                  </a>
                {:else}
                  <span class="px-2 py-0.5 rounded bg-purple-500/15 text-purple-300 border border-purple-500/30 font-bold uppercase tracking-wider">
                    {item.source || "Global Macro News"}
                  </span>
                {/if}
                <span>•</span>
                {#if item.date}
                  <span class="flex items-center gap-1 text-slate-300 font-mono">
                    <CalendarBlank size={11} class="text-purple-400" />
                    <span>{item.date}</span>
                  </span>
                  <span>•</span>
                {/if}
                <span class="flex items-center gap-1">
                  <Clock size={11} />
                  <span>{item.time || ($language === 'en' ? "Just now" : "Baru saja")}</span>
                </span>
                {#if item.category}
                  <span>•</span>
                  <span class="text-slate-400">{item.category}</span>
                {/if}
              </div>

              {#if item.url || item.source_url}
                <a
                  href={item.url || item.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  class="group/link inline-flex items-start gap-1.5 text-xs md:text-sm font-semibold text-slate-200 hover:text-purple-300 leading-snug transition-colors cursor-pointer"
                >
                  <span>{item.title}</span>
                  <ArrowUpRight size={13} class="shrink-0 text-slate-500 group-hover/link:text-purple-400 transition-colors mt-0.5" />
                </a>
              {:else}
                <h4 class="text-xs md:text-sm font-semibold text-slate-200 group-hover:text-white leading-snug">
                  {item.title}
                </h4>
              {/if}
            </div>

            <span class="shrink-0 text-[10px] font-bold px-2 py-0.5 rounded border {item.impact === 'High' || item.impact === 'Tinggi' ? 'bg-rose-500/15 text-rose-300 border-rose-500/30' : 'bg-purple-500/10 text-purple-300 border-purple-500/30'}">
              {item.impact || ($language === 'en' ? "High" : "Tinggi")}
            </span>
          </div>
        {/each}
      </div>

      <!-- Selengkapnya Toggle Button - Expands up to max 10 news -->
      {#if allMacroNews.length > 3}
        <div class="flex justify-center pt-2">
          <button
            type="button"
            on:click={() => (showAllNews = !showAllNews)}
            class="flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-900/80 hover:bg-slate-800 border border-slate-700/80 hover:border-purple-500/40 text-xs font-medium text-slate-300 hover:text-white transition-all cursor-pointer shadow-sm"
          >
            {#if showAllNews}
              <CaretUp size={14} class="text-purple-400" />
              <span>{$language === 'en' ? "Show Less" : "Tampilkan Lebih Sedikit"}</span>
            {:else}
              <CaretDown size={14} class="text-purple-400" />
              <span>{$language === 'en' ? "Show More News" : "Lihat Selengkapnya"}</span>
            {/if}
          </button>
        </div>
      {/if}
    </div>
  </div>

  <!-- Suite Tab Navigation -->
  <div class="flex items-center gap-2 border-b border-slate-800 mb-6 pb-2 text-xs font-semibold">
    <button
      type="button"
      on:click={() => (activeTab = 'auto-verdict')}
      class="px-4 py-2 rounded-xl transition-all cursor-pointer {activeTab === 'auto-verdict' ? 'bg-[#E1242E] text-white shadow-lg shadow-[#E1242E]/20' : 'bg-slate-900/60 text-slate-400 hover:text-white hover:bg-slate-800'}"
    >
      {$t("macro.verdict.tab")}
    </button>

    <button
      type="button"
      on:click={() => (activeTab = 'calendar')}
      class="px-4 py-2 rounded-xl transition-all cursor-pointer {activeTab === 'calendar' ? 'bg-[#E1242E] text-white shadow-lg shadow-[#E1242E]/20' : 'bg-slate-900/60 text-slate-400 hover:text-white hover:bg-slate-800'}"
    >
      {$t("macro.calendar.tab")}
    </button>

    <button
      type="button"
      on:click={() => (activeTab = 'council')}
      class="px-4 py-2 rounded-xl transition-all cursor-pointer {activeTab === 'council' ? 'bg-[#E1242E] text-white shadow-lg shadow-[#E1242E]/20' : 'bg-slate-900/60 text-slate-400 hover:text-white hover:bg-slate-800'}"
    >
      {$t("macro.council.tab")}
    </button>
  </div>

  <!-- Tab 1: Automated AI Verdict Box -->
  {#if activeTab === 'auto-verdict'}
    <div class="bg-gradient-to-br from-slate-900/90 via-[#0B101B] to-slate-950 border border-slate-800 rounded-3xl p-6 md:p-8 shadow-2xl relative overflow-hidden mb-8">
      <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-6 pb-6 border-b border-slate-800/80">
        <div>
          <div class="flex items-center gap-2 text-xs text-purple-400 font-mono mb-2">
            <span class="w-2 h-2 rounded-full bg-purple-400 animate-ping"></span>
            <span>{$t("macro.verdict.status")}</span>
          </div>
          <h2 class="text-lg md:text-2xl font-bold font-outfit text-white leading-tight">
            {autoVerdict.headline}
          </h2>
          <p class="text-xs text-slate-400 mt-1 flex items-center gap-2 font-mono">
            <span>{autoVerdict.newsSource}</span>
            <span>•</span>
            <span>{autoVerdict.scrapedAgo}</span>
          </p>
        </div>

        <!-- Consensus Bar -->
        <div class="bg-slate-950/70 border border-slate-800/90 rounded-2xl p-4 min-w-[280px]">
          <div class="flex items-center justify-between text-xs font-semibold mb-2">
            <span class="text-slate-400">{$t("macro.verdict.consensus")}</span>
            <span class="text-emerald-400 font-bold">{autoVerdict.bullishCount} Bullish vs {autoVerdict.bearishCount} Bearish</span>
          </div>
          <div class="w-full h-3 bg-slate-800 rounded-full overflow-hidden flex">
            <div style="width: {(autoVerdict.bullishCount / 15) * 100}%" class="bg-emerald-500 h-full"></div>
            <div style="width: {(autoVerdict.neutralCount / 15) * 100}%" class="bg-amber-500 h-full"></div>
            <div style="width: {(autoVerdict.bearishCount / 15) * 100}%" class="bg-rose-500 h-full"></div>
          </div>
          <div class="flex justify-between text-[10px] text-slate-500 font-mono mt-1.5">
            <span class="text-emerald-400">{autoVerdict.bullishCount} Bull</span>
            <span class="text-amber-400">{autoVerdict.neutralCount} Neutral</span>
            <span class="text-rose-400">{autoVerdict.bearishCount} Bear</span>
          </div>
        </div>
      </div>

      <!-- Recommendation Headline and Tactical Guidance -->
      <div class="grid grid-cols-1 md:grid-cols-3 gap-6 pt-6">
        <div class="bg-slate-900/60 border border-slate-800 rounded-2xl p-5 flex flex-col justify-between">
          <div>
            <div class="text-xs text-slate-500 font-semibold mb-1">{$t("macro.verdict.vance")}</div>
            <div class="text-base md:text-lg font-extrabold text-emerald-400 font-outfit">
              {autoVerdict.recommendation}
            </div>
            {#if autoVerdict.tradingAction}
              <div class="mt-2.5 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-purple-500/15 border border-purple-500/30 text-purple-300 text-xs font-bold font-mono">
                <span>⚡ Aksi Berita Trading : {autoVerdict.tradingAction}</span>
              </div>
            {/if}
            <p class="text-[11px] text-slate-300 mt-2 leading-relaxed">
              {autoVerdict.tradingActionDesc || ($language === 'en'
                ? "Official council ruling calculated from global money supply velocity and institutional ETF flows."
                : "Klasifikasi resmi dewan analis berdasarkan kalkulasi likuiditas uang beredar dunia dan arus ETF.")}
            </p>
          </div>
        </div>

        <div class="bg-slate-900/60 border border-slate-800 rounded-2xl p-5">
          <div class="text-xs text-slate-500 font-semibold mb-1">{$t("macro.verdict.volatility")}</div>
          <div class="text-base md:text-lg font-bold text-amber-400 font-mono">
            {autoVerdict.pipsEstimate}
          </div>
          <p class="text-[11px] text-slate-400 mt-2 leading-relaxed">
            {$language === 'en'
              ? "Target price expansion range for spot gold and currency benchmarks over a four-hour horizon."
              : "Rentang target ekspansi harga emas spot dan indeks mata uang dalam durasi empat jam perdagangan."}
          </p>
        </div>

        <div class="bg-slate-900/60 border border-slate-800 rounded-2xl p-5">
          <div class="text-xs text-slate-500 font-semibold mb-1">{$t("macro.verdict.guidance")}</div>
          <div class="text-xs font-medium text-slate-200 leading-relaxed">
            {autoVerdict.tacticalPlaybook}
          </div>
          <p class="text-[10px] text-purple-400 mt-2 font-mono">
            {$language === 'en' ? "Liquidity order block confirmed valid." : "Order block likuiditas terkonfirmasi valid."}
          </p>
        </div>
      </div>
    </div>
  {/if}

  <!-- Tab 2: Kalender Ekonomi 2+ Tahun -->
  {#if activeTab === 'calendar'}
    <div class="bg-slate-900/70 border border-slate-800 rounded-2xl p-5 md:p-6 mb-8">
      <!-- Calendar Filters Bar -->
      <div class="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-slate-800 mb-4 text-xs">
        <div class="flex flex-wrap items-center gap-4">
          <!-- Time Range Selector -->
          <div class="flex items-center gap-1.5">
            <span class="text-slate-400 font-semibold mr-1">{$language === 'en' ? "Time Range:" : "Periode:"}</span>
            <button
              type="button"
              on:click={() => (calendarTimeRange = 'all')}
              class="px-2.5 py-1 rounded-lg text-xs font-medium transition-all {calendarTimeRange === 'all' ? 'bg-[#E1242E] text-white shadow-sm' : 'bg-slate-800 text-slate-400 hover:text-white'}"
            >
              {$language === 'en' ? "All Releases" : "Semua Rilis"}
            </button>
            <button
              type="button"
              on:click={() => (calendarTimeRange = 'upcoming')}
              class="px-2.5 py-1 rounded-lg text-xs font-medium transition-all {calendarTimeRange === 'upcoming' ? 'bg-[#E1242E] text-white shadow-sm' : 'bg-slate-800 text-slate-400 hover:text-white'}"
            >
              {$language === 'en' ? "Upcoming" : "Mendatang"}
            </button>
            <button
              type="button"
              on:click={() => (calendarTimeRange = 'today')}
              class="px-2.5 py-1 rounded-lg text-xs font-medium transition-all {calendarTimeRange === 'today' ? 'bg-[#E1242E] text-white shadow-sm' : 'bg-slate-800 text-slate-400 hover:text-white'}"
            >
              {$language === 'en' ? "Today" : "Hari Ini"}
            </button>
            <button
              type="button"
              on:click={() => (calendarTimeRange = 'week')}
              class="px-2.5 py-1 rounded-lg text-xs font-medium transition-all {calendarTimeRange === 'week' ? 'bg-[#E1242E] text-white shadow-sm' : 'bg-slate-800 text-slate-400 hover:text-white'}"
            >
              {$language === 'en' ? "This Week" : "Pekan Ini"}
            </button>
          </div>

          <!-- Impact Selector -->
          <div class="flex items-center gap-1.5">
            <span class="text-slate-400 font-semibold mr-1">{$t("macro.calendar.impact")}:</span>
            <button
              type="button"
              on:click={() => (selectedImpactFilter = null)}
              class="px-2 py-1 rounded-lg text-xs {selectedImpactFilter === null ? 'bg-purple-500/20 text-purple-300 border border-purple-500/40' : 'bg-slate-800 text-slate-400'}"
            >
              {$t("macro.calendar.all")}
            </button>
            <button
              type="button"
              on:click={() => (selectedImpactFilter = 3)}
              class="px-2 py-1 rounded-lg text-xs {selectedImpactFilter === 3 ? 'bg-rose-500/20 text-rose-300 border border-rose-500/40' : 'bg-slate-800 text-slate-400'}"
            >
              {$t("macro.calendar.high")}
            </button>
            <button
              type="button"
              on:click={() => (selectedImpactFilter = 2)}
              class="px-2 py-1 rounded-lg text-xs {selectedImpactFilter === 2 ? 'bg-amber-500/20 text-amber-300 border border-amber-500/40' : 'bg-slate-800 text-slate-400'}"
            >
              {$t("macro.calendar.medium")}
            </button>
          </div>
        </div>

        <div class="flex items-center gap-2">
          <span class="text-slate-400 font-semibold">{$t("macro.calendar.currency")}:</span>
          <select
            bind:value={selectedCurrencyFilter}
            class="bg-slate-800 border border-slate-700 text-slate-200 text-xs rounded-lg px-2.5 py-1 outline-none"
          >
            <option value="ALL">{$language === 'en' ? "All Currencies" : "Semua Mata Uang"}</option>
            <option value="USD">USD - {$language === 'en' ? "US Dollar" : "Dolar AS"}</option>
            <option value="EUR">EUR - Euro</option>
            <option value="GBP">GBP - {$language === 'en' ? "British Pound" : "Poundsterling"}</option>
            <option value="JPY">JPY - {$language === 'en' ? "Japanese Yen" : "Yen Jepang"}</option>
            <option value="IDR">IDR - {$language === 'en' ? "Indonesian Rupiah" : "Rupiah"}</option>
          </select>
        </div>
      </div>

      <!-- Calendar Events Table or Empty State -->
      {#if calendarLoading}
        <div class="py-12 text-center text-xs text-slate-500">
          <ArrowsClockwise size={24} class="animate-spin text-[#E1242E] mx-auto mb-2" />
          <span>{$language === 'en' ? "Loading economic calendar..." : "Memuat kalender rilis ekonomi..."}</span>
        </div>
      {:else if filteredCalendarEvents.length === 0}
        {#if calendarTimeRange === 'today'}
          <div class="py-12 px-6 text-center bg-slate-950/40 rounded-2xl border border-slate-800/80 my-2">
            <div class="w-12 h-12 rounded-2xl bg-slate-800/80 border border-slate-700 flex items-center justify-center mx-auto mb-3 text-slate-400">
              <CalendarBlank size={24} />
            </div>
            <h4 class="text-sm font-semibold text-white mb-1">
              {$language === 'en' ? "No Economic Releases Scheduled For Today" : "Tidak Ada Data Rilis Peristiwa Ekonomi Pada Hari Ini"}
            </h4>
            <p class="text-xs text-slate-400 max-w-md mx-auto mb-4 leading-relaxed">
              {$language === 'en'
                ? "Global economic calendar has no major scheduled announcements for this date. You can select This Week or All Releases to inspect upcoming high-impact catalysts."
                : "Tidak terdapat agenda rilis indikator makro atau pengumuman suku bunga berdampak pada tanggal ini. Silakan pilih Pekan Ini atau Semua Rilis untuk melihat jadwal rilis berikutnya."}
            </p>
            <button
              type="button"
              on:click={() => (calendarTimeRange = 'week')}
              class="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-purple-500/15 hover:bg-purple-500/25 border border-purple-500/30 text-purple-300 text-xs font-medium transition-all cursor-pointer"
            >
              <span>{$language === 'en' ? "View This Week Schedule" : "Lihat Jadwal Pekan Ini"}</span>
              <CaretRight size={13} />
            </button>
          </div>
        {:else if calendarTimeRange === 'upcoming'}
          <div class="py-12 px-6 text-center bg-slate-950/40 rounded-2xl border border-slate-800/80 my-2">
            <div class="w-12 h-12 rounded-2xl bg-slate-800/80 border border-slate-700 flex items-center justify-center mx-auto mb-3 text-cyan-400">
              <CalendarBlank size={24} />
            </div>
            <h4 class="text-sm font-semibold text-white mb-1">
              {$language === 'en' ? "No Upcoming Releases Found" : "Tidak Ada Jadwal Rilis Mendatang"}
            </h4>
            <p class="text-xs text-slate-400 max-w-md mx-auto mb-4 leading-relaxed">
              {$language === 'en'
                ? "There are currently no scheduled future releases for the active filters. You can select All Releases to inspect historical records."
                : "Saat ini tidak terdapat agenda rilis masa depan untuk filter yang dipilih. Silakan pilih Semua Rilis untuk melihat riwayat rilis."}
            </p>
            <button
              type="button"
              on:click={() => (calendarTimeRange = 'all')}
              class="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-purple-500/15 hover:bg-purple-500/25 border border-purple-500/30 text-purple-300 text-xs font-medium transition-all cursor-pointer"
            >
              <span>{$language === 'en' ? "View All Releases" : "Lihat Semua Rilis"}</span>
              <CaretRight size={13} />
            </button>
          </div>
        {:else}
          <div class="py-12 text-center text-xs text-slate-500">
            {$language === 'en' ? "No economic events match the selected filters." : "Tidak ada peristiwa ekonomi yang cocok dengan filter yang dipilih."}
          </div>
        {/if}
      {:else}
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs border-collapse">
            <thead>
              <tr class="text-[11px] text-slate-500 border-b border-slate-800 font-mono">
                <th class="py-2.5 px-3">{$language === 'en' ? "Date & Time" : "Tanggal & Jam"}</th>
                <th class="py-2.5 px-3">{$language === 'en' ? "Country" : "Negara"}</th>
                <th class="py-2.5 px-3">{$language === 'en' ? "Impact" : "Dampak"}</th>
                <th class="py-2.5 px-3">{$language === 'en' ? "Event Name" : "Nama Peristiwa"}</th>
                <th class="py-2.5 px-3 text-right">{$t("macro.calendar.prev")}</th>
                <th class="py-2.5 px-3 text-right">{$t("macro.calendar.forecast")}</th>
                <th class="py-2.5 px-3 text-right">{$t("macro.calendar.actual")}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-800/60">
              {#each filteredCalendarEvents as ev}
                <tr class="hover:bg-slate-800/40 transition-colors">
                  <td class="py-3 px-3 font-mono text-slate-300">{ev.date || "-"} {ev.time || ""}</td>
                  <td class="py-3 px-3 font-semibold text-white">{ev.country || "USD"}</td>
                  <td class="py-3 px-3">
                    <span class="text-[10px] font-bold px-2 py-0.5 rounded border {ev.impact === 3 ? 'bg-rose-500/15 text-rose-300 border-rose-500/30' : (ev.impact === 2 ? 'bg-amber-500/15 text-amber-300 border-amber-500/30' : 'bg-slate-800 text-slate-400 border-slate-700')}">
                      {ev.impact === 3 ? ($language === 'en' ? 'High' : 'Tinggi') : (ev.impact === 2 ? ($language === 'en' ? 'Medium' : 'Sedang') : ($language === 'en' ? 'Low' : 'Rendah'))}
                    </span>
                  </td>
                  <td class="py-3 px-3 font-medium text-slate-200">{ev.title}</td>
                  <td class="py-3 px-3 text-right font-mono text-slate-400">{ev.previous || "-"}</td>
                  <td class="py-3 px-3 text-right font-mono text-slate-300">{ev.forecast || "-"}</td>
                  <td class="py-3 px-3 text-right font-mono font-bold {ev.actual && ev.actual !== '—' && ev.actual !== '-' ? 'text-emerald-400' : 'text-slate-500'}">
                    {#if ev.actual && ev.actual !== '—' && ev.actual !== '-'}
                      {ev.actual}
                    {:else if ev.status_label === 'UPCOMING' || ev.date >= todayIsoDate}
                      <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 text-[11px] font-semibold">
                        <span class="w-1.5 h-1.5 rounded-full bg-cyan-400 animate-pulse"></span>
                        {$language === 'en' ? 'Upcoming' : 'Mendatang'}
                      </span>
                    {:else}
                      {$language === 'en' ? 'Pending' : 'Menunggu'}
                    {/if}
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {/if}
    </div>
  {/if}

  <!-- Tab 3: 15 AI Specialist Council Desks -->
  {#if activeTab === 'council'}
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mb-8">
      {#each specialistDesks as desk}
        <div class="bg-slate-900/60 border border-slate-800 hover:border-slate-700 rounded-2xl p-5 flex flex-col justify-between transition-all">
          <div>
            <div class="flex items-center justify-between gap-2 mb-2">
              <span class="font-outfit font-bold text-sm text-white">{desk.name}</span>
              <span class="text-[10px] font-bold px-2 py-0.5 rounded border {desk.bias === 'BULLISH' ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30' : (desk.bias === 'BEARISH' ? 'bg-rose-500/15 text-rose-400 border-rose-500/30' : 'bg-amber-500/15 text-amber-400 border-amber-500/30')}">
                {desk.bias}
              </span>
            </div>
            <div class="text-[11px] text-purple-400 font-medium mb-3">{desk.title}</div>
            <p class="text-xs text-slate-300 leading-relaxed mb-4">{desk.thesis}</p>
          </div>

          <div class="pt-3 border-t border-slate-800/80 flex items-center justify-between text-[11px] font-mono text-slate-400">
            <span>{$t("macro.council.conviction")}: <strong class="text-white">{desk.conviction}%</strong></span>
            <span>{$t("macro.council.impactPips")}: <strong class="{desk.pips && desk.pips.startsWith('-') ? 'text-rose-400' : 'text-emerald-400'}">{desk.pips}</strong></span>
          </div>
        </div>
      {/each}
    </div>

    <!-- AI Expert Specialists Consensus & Synthesis Summary Card -->
    <div class="bg-gradient-to-br from-slate-900/95 via-[#0F172A] to-slate-900/90 border border-purple-500/30 rounded-2xl p-6 md:p-8 shadow-2xl space-y-6 mb-8">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-800">
        <div class="flex items-center gap-2.5">
          <Sparkle size={20} class="text-purple-400 animate-pulse" />
          <div>
            <h3 class="font-outfit font-bold text-base md:text-lg text-white">
              {$language === 'en' ? "AI Expert Consensus Synthesis & Summary" : "Ringkasan Sintesis Konsensus Pakar AI"}
            </h3>
            <p class="text-xs text-slate-400 mt-0.5">
              {$language === 'en' ? "Multi-desk institutional viewpoint distillation and news execution playbook" : "Distilasi pandangan institusional lintas meja analis dan panduan eksekusi berita"}
            </p>
          </div>
        </div>

        <div class="flex items-center gap-2">
          <span class="text-xs font-mono font-bold px-3 py-1 rounded-full border bg-emerald-500/15 text-emerald-300 border-emerald-500/30">
            {autoVerdict.bullishCount} Bullish vs {autoVerdict.bearishCount} Bearish vs {autoVerdict.neutralCount} Neutral
          </span>
        </div>
      </div>

      <!-- Lead Thesis Summary -->
      <div class="p-4 rounded-xl bg-slate-950/60 border border-slate-800/80">
        <div class="text-[11px] font-mono font-bold text-purple-400 uppercase tracking-wider mb-1.5">
          {$language === 'en' ? "Core Catalyst Thesis" : "Tesis Katalis Utama"}
        </div>
        <p class="text-xs md:text-sm text-slate-200 leading-relaxed font-medium">
          {expertSynthesisSummary?.[$language]?.lead_thesis || ($language === 'en'
            ? `Multi-desk analytical consensus anchors on ${autoVerdict.headline} with a decisive ${autoVerdict.bullishCount} Bullish vs ${autoVerdict.bearishCount} Bearish votes.`
            : `Konsensus multi-meja analis berlabuh pada katalis ${autoVerdict.headline} dengan dominasi ${autoVerdict.bullishCount} suara Bullish berbanding ${autoVerdict.bearishCount} Bearish.`)}
        </p>
      </div>

      <!-- 3 Key Analytical Pillars -->
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        {#each (expertSynthesisSummary?.[$language]?.core_pillars || ($language === 'en'
          ? [
              "Liquidity Cycle & Macro: Sovereign yield transmission and aggregate money supply velocity direct capital into tangible assets.",
              "Central Bank Reserves & Geopolitics: Unabated official gold purchases and supply fragmentation maintain a durable structural floor.",
              "Market Structure & Risk Management: Institutional order blocks confirmed valid with upside liquidity targets avoiding crowded retail traps."
            ]
          : [
              "Siklus Likuiditas & Makro: Transmisi imbal hasil obligasi dan pasokan uang global memandu aliran modal ke aset riil.",
              "Cadangan Bank Sentral & Geopolitik: Pembelian struktural emas batangan dan fragmentasi rantai pasok menjaga lantai harga kuat.",
              "Struktur Pasar & Manajemen Risiko: Blok order institusional terkonfirmasi valid dengan target likuiditas terarah tanpa risiko jebakan ritel."
            ])) as pillar, pIdx}
          <div class="p-4 rounded-xl bg-slate-900/60 border border-slate-800/70 space-y-2">
            <div class="flex items-center gap-2">
              <span class="flex items-center justify-center w-5 h-5 rounded-md bg-purple-500/20 text-purple-300 font-bold text-[10px]">
                {pIdx + 1}
              </span>
              <span class="text-xs font-bold text-slate-200">
                {pillar.split(":")[0]}
              </span>
            </div>
            <p class="text-[11px] text-slate-400 leading-relaxed">
              {pillar.split(":")[1] || pillar}
            </p>
          </div>
        {/each}
      </div>

      <!-- Actionable Trading News Action Banner -->
      <div class="p-5 rounded-2xl bg-gradient-to-r from-purple-950/30 via-slate-900 to-slate-900 border border-purple-500/40 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div class="space-y-1.5">
          <div class="flex items-center gap-2">
            <span class="text-amber-400 text-sm">⚡</span>
            <span class="text-xs font-bold font-mono text-purple-300 uppercase tracking-wider">
              {$language === 'en' ? "Trading News Action Playbook" : "Panduan Aksi Berita Trading"}
            </span>
            <span class="text-xs font-extrabold px-2.5 py-0.5 rounded-md bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 font-mono">
              {autoVerdict.tradingAction || "MOMENTUM BREAKOUT BUY"}
            </span>
          </div>
          <p class="text-xs text-slate-300 leading-relaxed max-w-2xl">
            {autoVerdict.tradingActionDesc || ($language === 'en'
              ? "Execute immediate breakout buy or scale in quickly as price retests key order block liquidity post news release."
              : "Eksekusi beli instan pada breakout level kunci atau akumulasi cepat saat harga menguji batas order block likuiditas pasca rilis berita.")}
          </p>
        </div>

        <div class="shrink-0 flex items-center gap-3">
          <div class="text-right font-mono text-[11px]">
            <div class="text-slate-500">{$t("macro.verdict.volatility")}</div>
            <div class="text-amber-400 font-bold">{autoVerdict.pipsEstimate}</div>
          </div>
        </div>
      </div>
    </div>
  {/if}
</div>

