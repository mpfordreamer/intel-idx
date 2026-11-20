<script lang="ts">
  import { onMount } from 'svelte';
  import { t, language } from '../../lib/i18n';
  import {
    Sparkle,
    Clock,
    Tag,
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
    CalendarBlank,
    Scales,
    WarningCircle,
    Lightning,
    CheckCircle,
    MagnifyingGlass
  } from 'phosphor-svelte';
  import { clientCacheDB } from '../../models/clientCacheDB';
  import { resolveApiUrl } from '../../services/apiClient';

  let activeTab: 'arbitrage' | 'council' | 'calendar' = 'arbitrage';
  let isGoldSuiteOpen = false;
  let isRefreshing = false;
  let lastSyncTime = new Date().toLocaleTimeString();

  // Arbitrase 4 News State (XAU/USD High-Impact Releases: PPI, CPI, NFP, FOMC)
  let arbitrageCatalysts: any[] = [];
  let selectedCatalystId: string = "PPI";
  let activeArbitrageTemplate: any = null;
  let editableMetrics: any[] = [];
  let arbitrageResult: any = null;
  let isArbitrageLoading = false;
  let onlyHighImpactXau = false;
  let catalystNews: any[] = [];
  let isCatalystNewsLoading = false;
  let isSyncingCalendar = false;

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
  let calendarSearchQuery: string = "";

  const todayIsoDate = new Intl.DateTimeFormat('en-CA', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit'
  }).format(new Date());

  const tomorrowIsoDate = (() => {
    const d = new Date();
    d.setDate(d.getDate() + 1);
    return new Intl.DateTimeFormat('en-CA', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit'
    }).format(d);
  })();

  function isTier1ArbitrageEvent(title: string): boolean {
    if (!title) return false;
    const t = title.toUpperCase();
    return t.includes("CPI") || t.includes("PPI") || t.includes("NFP") || t.includes("NON-FARM") || t.includes("PAYROLL") || t.includes("FOMC") || t.includes("FED RATE") || t.includes("FEDERAL RESERVE");
  }

  $: macroNewsList = allMacroNews.length > 0 ? allMacroNews : defaultTop3;
  $: hotNews = macroNewsList[0];
  $: displayNews = macroNewsList.slice(1, 4);
  $: expandedNews = macroNewsList.slice(4, 21);

  // Dynamic AI Specialist Desks from Scraped News Analysis
  let dynamicDesksFromAI: any[] = [];

  const defaultEnDesks = [
    { id: 1, name: "Dean Vance", title: "50-Yr Macro Dean", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 2, name: "Macro Interest Rates Analyst", title: "US Yields & Dollar Specialist", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 3, name: "Global Geopolitics Analyst", title: "Regional Risk & Conflict Specialist", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 4, name: "Risk Management Analyst", title: "Market Traps & Liquidity Manager", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 5, name: "Central Bank Reserves Analyst", title: "Official Sector Gold De-dollarization", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 6, name: "SMC & Order Flow Analyst", title: "Institutional Order Blocks & Imbalances", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 7, name: "Market Volatility Analyst", title: "Options Surface & Standard Deviation", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 8, name: "Commodity & Inflation Analyst", title: "Physical Energy & Real Inflation", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 9, name: "Institutional Flows Analyst", title: "CFTC Commitments of Traders Specialist", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 10, name: "Global Liquidity Analyst", title: "Central Bank Balance Sheets & M2", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 11, name: "Retail Sentiment Analyst", title: "Crowd Psychology & Contrarian Fade", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 12, name: "News Catalyst Analyst", title: "Cross-News Sequence & Lag Specialist", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 13, name: "Chief Investment Strategist", title: "Multi-Asset Strategic Allocation", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 14, name: "Warren Buffett", title: "Intrinsic Value & Moat Strategy", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 15, name: "Jerome Powell", title: "Fed Monetary Policy Official", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" }
  ];

  const defaultIdDesks = [
    { id: 1, name: "Dean Vance", title: "Kepala Analis Makro 50 Tahun", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 2, name: "Analis Suku Bunga Makro", title: "Spesialis Imbal Hasil & Dolar AS", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 3, name: "Analis Geopolitik Global", title: "Analis Risiko Kawasan & Perang", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 4, name: "Analis Manajemen Risiko", title: "Analis Jebakan Pasar & Likuiditas", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 5, name: "Analis Cadangan Bank Sentral", title: "Analis Devisa Emas Bank Sentral", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 6, name: "Analis Teknis & Smart Money", title: "Analis Order Block & FVG", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 7, name: "Analis Volatilitas Pasar", title: "Analis Opsi & Deviasi Standar", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 8, name: "Analis Komoditas & Inflasi", title: "Analis Pasokan Energi & Minyak", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 9, name: "Analis Arus Dana Institusi", title: "Analis Komitmen Pedagang COT", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 10, name: "Analis Likuiditas Global", title: "Analis Pasokan Uang M2 Dunia", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 11, name: "Analis Sentimen Pasar Ritel", title: "Analis Kontrarian Posisi Ritel", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 12, name: "Analis Rantai Katalis Berita", title: "Pelacak Dampak Berita Berantai", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 13, name: "Kepala Strategi Investasi", title: "Pengarah Alokasi Portofolio", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 14, name: "Warren Buffett", title: "Tokoh Investasi Nilai Intrinsik", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 15, name: "Jerome Powell", title: "Pejabat Reaksi Kebijakan The Fed", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" }
  ];

  $: specialistDesks = (() => {
    const baseList = $language === 'en' ? defaultEnDesks : defaultIdDesks;
    if (dynamicDesksFromAI && dynamicDesksFromAI.length > 0) {
      const aiMap = new Map(dynamicDesksFromAI.map((d: any) => [d.id ?? d.agent_id, d]));
      return baseList.map((base) => {
        const aiItem: any = aiMap.get(base.id);
        if (aiItem) {
          return {
            ...base,
            bias: aiItem.bias || base.bias,
            conviction: aiItem.conviction ?? aiItem.conviction_pct ?? base.conviction,
            pips: aiItem.pips ?? aiItem.pips_impact_estimate ?? base.pips,
            thesis: aiItem.thesis ?? aiItem.argument_text ?? base.thesis
          };
        }
        return base;
      });
    }
    return baseList;
  })();

  async function loadCatalystNews(catId: string) {
    isCatalystNewsLoading = true;
    try {
      const res = await fetch(resolveApiUrl(`/api/v1/xau/arbitrage-4-news/news?catalyst_id=${catId}&limit=10`));
      if (res.ok) {
        catalystNews = await res.json();
      } else {
        catalystNews = [];
      }
    } catch (e) {
      console.warn("Could not load catalyst news:", e);
      catalystNews = [];
    } finally {
      isCatalystNewsLoading = false;
    }
  }

  async function syncFromCalendar() {
    isSyncingCalendar = true;
    try {
      const res = await fetch(resolveApiUrl(`/api/v1/xau/arbitrage-4-news/sync?catalyst_id=${selectedCatalystId}`));
      if (res.ok) {
        const syncedTemplate = await res.json();
        if (syncedTemplate && Array.isArray(syncedTemplate.metrics)) {
          editableMetrics = syncedTemplate.metrics.map((m: any) => ({ ...m }));
          await evaluateArbitrage();
        }
      }
    } catch (e) {
      console.warn("Auto-sync error from calendar:", e);
    } finally {
      isSyncingCalendar = false;
    }
  }

  async function loadArbitrageTemplates() {
    try {
      const res = await fetch(resolveApiUrl("/api/v1/xau/arbitrage-4-news/catalysts"));
      if (res.ok) {
        arbitrageCatalysts = await res.json();
        if (arbitrageCatalysts.length > 0) {
          selectCatalyst(selectedCatalystId);
        }
      }
    } catch (e) {
      console.warn("Could not load arbitrage catalysts:", e);
    }
  }

  function selectCatalyst(id: string) {
    selectedCatalystId = id;
    const found = arbitrageCatalysts.find((c) => c.catalyst_id === id) || arbitrageCatalysts[0];
    if (found) {
      activeArbitrageTemplate = found;
      editableMetrics = found.metrics.map((m: any) => ({ ...m }));
      evaluateArbitrage();
      loadCatalystNews(id);
    }
  }

  async function evaluateArbitrage() {
    if (!editableMetrics || editableMetrics.length !== 4) return;
    isArbitrageLoading = true;
    try {
      const res = await fetch(resolveApiUrl("/api/v1/xau/arbitrage-4-news/evaluate"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          catalyst_id: selectedCatalystId,
          metrics: editableMetrics,
        }),
      });
      if (res.ok) {
        arbitrageResult = await res.json();
        if (arbitrageResult && Array.isArray(arbitrageResult.council_specialists) && arbitrageResult.council_specialists.length > 0) {
          dynamicDesksFromAI = arbitrageResult.council_specialists;
        }
      }
    } catch (e) {
      console.warn("Arbitrage evaluation error:", e);
    } finally {
      isArbitrageLoading = false;
    }
  }

  async function loadData() {
    isRefreshing = true;
    try {
      // 0. Fetch Arbitrage 4 News Templates & Live Catalyst News
      await loadArbitrageTemplates();
      await loadCatalystNews(selectedCatalystId);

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

      // 2. Fetch Automated AI Decision
      try {
        const decRes = await fetch(resolveApiUrl("/api/v1/news/ai-decision"));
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

      // 3. Fetch Economic Calendar (Up to 300 events covering past 2 days and upcoming month)
      calendarLoading = true;
      let res = await fetch(resolveApiUrl("/api/v1/xau/calendar?limit=300"));
      if (!res.ok) {
        res = await fetch(resolveApiUrl("/api/v1/news/calendar?limit=300"));
      }
      if (res.ok) {
        const json = await res.json();
        const evList = json.events || json || [];
        if (Array.isArray(evList) && evList.length > 0) {
          calendarEvents = evList;
          await clientCacheDB.saveNavbarCategoryCache("xau", "calendar_events", calendarEvents, 900000);
        } else {
          const cached = await clientCacheDB.getNavbarCategoryCache<any[]>("xau", "calendar_events");
          if (cached && cached.data && cached.data.length > 0) {
            calendarEvents = cached.data;
          }
        }
      } else {
        const cached = await clientCacheDB.getNavbarCategoryCache<any[]>("xau", "calendar_events");
        if (cached && cached.data && cached.data.length > 0) {
          calendarEvents = cached.data;
        }
      }
    } catch {
      const cached = await clientCacheDB.getNavbarCategoryCache<any[]>("xau", "calendar_events");
      if (cached && cached.data && cached.data.length > 0) {
        calendarEvents = cached.data;
      }
    } finally {
      calendarLoading = false;
      isRefreshing = false;
      lastSyncTime = new Date().toLocaleTimeString();
    }
  }

  async function refreshCalendarOnly() {
    if (calendarLoading) return;
    calendarLoading = true;
    try {
      // Trigger live sync to TradingView endpoint
      try {
        let syncRes = await fetch(resolveApiUrl("/api/v1/xau/calendar/sync"), { method: "POST" });
        if (!syncRes.ok) {
          await fetch(resolveApiUrl("/api/v1/news/calendar/sync?force_live=true"), { method: "POST" });
        }
      } catch (err) {
        console.warn("Live sync trigger skipped:", err);
      }

      // Fetch refreshed 300 events
      let res = await fetch(resolveApiUrl("/api/v1/xau/calendar?limit=300&force_live=true"));
      if (!res.ok) {
        res = await fetch(resolveApiUrl("/api/v1/news/calendar?limit=300"));
      }
      if (res.ok) {
        const json = await res.json();
        const evList = json.events || json || [];
        if (Array.isArray(evList) && evList.length > 0) {
          calendarEvents = evList;
          await clientCacheDB.saveNavbarCategoryCache("xau", "calendar_events", calendarEvents, 900000);
        }
      }
    } catch (e) {
      console.warn("Calendar refresh error:", e);
    } finally {
      calendarLoading = false;
      lastSyncTime = new Date().toLocaleTimeString();
    }
  }

  onMount(() => {
    loadData();
  });

  $: filteredCalendarEvents = calendarEvents
    .filter((ev) => {
      if (calendarSearchQuery.trim()) {
        const q = calendarSearchQuery.toLowerCase().trim();
        const titleMatch = (ev.title || ev.event || '').toLowerCase().includes(q);
        const countryMatch = (ev.country || '').toLowerCase().includes(q);
        if (!titleMatch && !countryMatch) return false;
      }
      if (onlyHighImpactXau) {
        const isTier1 = isTier1ArbitrageEvent(ev.title || ev.event || '');
        if (!isTier1 && ev.impact !== 3) return false;
      }
      if (selectedImpactFilter && ev.impact !== selectedImpactFilter) return false;
      if (selectedCurrencyFilter !== "ALL") {
        const target = selectedCurrencyFilter.toUpperCase();
        const evCountry = (ev.country || '').toUpperCase();
        const isMatch = evCountry === target || (target === 'USD' && evCountry === 'US') || (target === 'EUR' && evCountry === 'EU') || (target === 'GBP' && evCountry === 'GB');
        if (!isMatch) return false;
      }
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

  // Group events by date for elegant Date Header Ribbons (Antislop Design)
  $: groupedCalendarEvents = (() => {
    const groups: { date: string; displayDate: string; isToday: boolean; isTomorrow: boolean; events: any[] }[] = [];
    const map = new Map<string, any[]>();
    for (const ev of filteredCalendarEvents) {
      const d = ev.date || todayIsoDate;
      if (!map.has(d)) map.set(d, []);
      map.get(d)!.push(ev);
    }
    for (const [dateStr, evs] of map.entries()) {
      let displayDate = dateStr;
      try {
        const dObj = new Date(dateStr + "T00:00:00");
        displayDate = dObj.toLocaleDateString($language === 'en' ? 'en-US' : 'id-ID', {
          weekday: 'long',
          year: 'numeric',
          month: 'short',
          day: 'numeric'
        });
      } catch {}
      groups.push({
        date: dateStr,
        displayDate,
        isToday: dateStr === todayIsoDate,
        isTomorrow: dateStr === tomorrowIsoDate,
        events: evs
      });
    }
    return groups;
  })();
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
            ? 'Unified Spot Gold (XAU/USD) intelligence suite: 4-data divergence evaluation, 15 specialist desks consensus, and official economic calendar.'
            : 'Pusat analisis terpadu Spot Gold (XAU/USD): evaluasi divergensi 4 rilis data simultan, konsensus 15 meja dewan spesialis AI, dan sinkronisasi kalender ekonomi resmi.'}
        </p>

        <!-- 3 Feature Highlights as Interactive Sub-Pills -->
        <div class="flex items-center gap-2 mt-3.5 flex-wrap text-xs">
          <button
            type="button"
            on:click={() => { isGoldSuiteOpen = true; activeTab = 'arbitrage'; }}
            class="px-3 py-1.5 rounded-xl bg-slate-900/80 hover:bg-slate-800 border {activeTab === 'arbitrage' && isGoldSuiteOpen ? 'border-amber-500 text-amber-300 bg-amber-500/10' : 'border-slate-800 text-slate-300'} font-medium transition-all flex items-center gap-1.5 cursor-pointer text-xs"
          >
            <Scales size={14} class="text-amber-400" />
            <span>Arbitrase 4 Data</span>
            <span class="text-[9px] px-1.5 py-0.2 rounded font-bold bg-amber-500/20 text-amber-300">XAU</span>
          </button>

          <button
            type="button"
            on:click={() => { isGoldSuiteOpen = true; activeTab = 'council'; }}
            class="px-3 py-1.5 rounded-xl bg-slate-900/80 hover:bg-slate-800 border {activeTab === 'council' && isGoldSuiteOpen ? 'border-amber-500 text-amber-300 bg-amber-500/10' : 'border-slate-800 text-slate-300'} font-medium transition-all flex items-center gap-1.5 cursor-pointer text-xs"
          >
            <Buildings size={14} class="text-amber-400" />
            <span>15 Meja Dewan Spesialis AI</span>
            <span class="text-[9px] px-1.5 py-0.2 rounded font-bold bg-amber-500/20 text-amber-300">{selectedCatalystId}</span>
          </button>

          <button
            type="button"
            on:click={() => { isGoldSuiteOpen = true; activeTab = 'calendar'; }}
            class="px-3 py-1.5 rounded-xl bg-slate-900/80 hover:bg-slate-800 border {activeTab === 'calendar' && isGoldSuiteOpen ? 'border-amber-500 text-amber-300 bg-amber-500/10' : 'border-slate-800 text-slate-300'} font-medium transition-all flex items-center gap-1.5 cursor-pointer text-xs"
          >
            <CalendarBlank size={14} class="text-amber-400" />
            <span>{$t("macro.calendar.tab")}</span>
          </button>
        </div>
      </div>

      <!-- Right: Single CTA Button -->
      <div class="shrink-0 flex items-center">
        <button
          type="button"
          on:click={() => (isGoldSuiteOpen = !isGoldSuiteOpen)}
          class="flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-bold transition-all cursor-pointer shadow-lg {isGoldSuiteOpen ? 'bg-slate-800 text-slate-300 hover:text-white border border-slate-700' : 'bg-amber-500 hover:bg-amber-400 text-slate-950 font-extrabold shadow-amber-500/20'}"
        >
          <span>{isGoldSuiteOpen ? ($language === 'en' ? 'Tutup Suite' : 'Tutup Analisis') : ($language === 'en' ? 'Buka Gold Analysis Suite' : 'Buka Gold Analysis Suite')}</span>
          {#if isGoldSuiteOpen}
            <CaretUp size={14} />
          {:else}
            <CaretDown size={14} />
          {/if}
        </button>
      </div>
    </div>
  </div>

  {#if isGoldSuiteOpen}
    <div class="pt-2">
      <!-- Suite Tab Navigation -->
      <div class="flex items-center gap-2 border-b border-slate-800 mb-6 pb-2 text-xs font-semibold overflow-x-auto no-scrollbar">
        <button
          type="button"
          on:click={() => (activeTab = 'arbitrage')}
          class="px-4 py-2 rounded-xl transition-all cursor-pointer shrink-0 flex items-center gap-1.5 {activeTab === 'arbitrage' ? 'bg-amber-500 text-slate-950 shadow-lg shadow-amber-500/20 font-bold' : 'bg-slate-900/60 text-slate-300 hover:text-white hover:bg-slate-800 border border-slate-800'}"
        >
          <Scales size={15} />
          <span>Arbitrase 4 Data</span>
          <span class="text-[9px] px-1.5 py-0.2 rounded-full font-bold {activeTab === 'arbitrage' ? 'bg-slate-950 text-amber-300' : 'bg-amber-500/20 text-amber-300'}">XAU</span>
        </button>

        <button
          type="button"
          on:click={() => (activeTab = 'council')}
          class="px-4 py-2 rounded-xl transition-all cursor-pointer shrink-0 flex items-center gap-1.5 {activeTab === 'council' ? 'bg-amber-500 text-slate-950 shadow-lg shadow-amber-500/20 font-bold' : 'bg-slate-900/60 text-slate-400 hover:text-white hover:bg-slate-800'}"
        >
          <Buildings size={15} />
          <span>15 Meja Dewan Spesialis AI</span>
          <span class="text-[9px] px-1.5 py-0.2 rounded-full font-bold {activeTab === 'council' ? 'bg-slate-950 text-amber-300' : 'bg-amber-500/20 text-amber-300'}">{selectedCatalystId}</span>
        </button>

        <button
          type="button"
          on:click={() => (activeTab = 'calendar')}
          class="px-4 py-2 rounded-xl transition-all cursor-pointer shrink-0 flex items-center gap-1.5 {activeTab === 'calendar' ? 'bg-[#E1242E] text-white shadow-lg shadow-[#E1242E]/20' : 'bg-slate-900/60 text-slate-400 hover:text-white hover:bg-slate-800'}"
        >
          <CalendarBlank size={15} />
          <span>{$t("macro.calendar.tab")}</span>
        </button>
      </div>

  <!-- Tab 0: Mesin Arbitrase 4 Data Rilis Simultan (High-Impact PPI, CPI, NFP, FOMC) -->
  {#if activeTab === 'arbitrage'}
    <div class="bg-gradient-to-br from-[#0B101B] via-[#0D1322] to-slate-950 border border-amber-500/30 rounded-3xl p-6 md:p-8 shadow-2xl relative overflow-hidden mb-8">
      <div class="absolute -top-24 -right-24 w-80 h-80 bg-amber-500/10 rounded-full blur-3xl pointer-events-none"></div>

      <!-- Header & Catalyst Selector -->
      <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-5 pb-6 border-b border-slate-800">
        <div>
          <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-amber-500/30 bg-amber-500/10 text-amber-300 text-xs font-semibold tracking-wide uppercase mb-2">
            <Scales size={14} class="text-amber-400" />
            <span>Mesin Arbitrase 4 Data Rilis Simultan</span>
          </div>
          <h2 class="text-xl md:text-3xl font-extrabold font-outfit text-white tracking-tight">
            {activeArbitrageTemplate ? activeArbitrageTemplate.catalyst_name : "Evaluasi Arbitrase 4 Data Rilis"}
          </h2>
          <p class="text-xs md:text-sm text-slate-400 mt-1 max-w-2xl leading-relaxed">
            {activeArbitrageTemplate ? activeArbitrageTemplate.dominant_rule : "Menganalisis 4 sub-data simultan (Actual vs Forecast vs Previous) untuk mendeteksi divergensi pasar dan jebakan headline."}
          </p>
        </div>

        <!-- Catalyst Pills & Quick Sync Button -->
        <div class="flex items-center gap-2.5 flex-wrap">
          <div class="flex items-center gap-1.5 p-1 rounded-2xl bg-slate-950/80 border border-slate-800">
            {#each (arbitrageCatalysts.length > 0 ? arbitrageCatalysts : [{ catalyst_id: "PPI" }, { catalyst_id: "CPI" }, { catalyst_id: "NFP" }, { catalyst_id: "FOMC" }]) as cat}
              <button
                type="button"
                on:click={() => selectCatalyst(cat.catalyst_id)}
                class="px-3.5 py-1.5 rounded-xl text-xs font-bold transition-all cursor-pointer flex items-center gap-1.5 {selectedCatalystId === cat.catalyst_id ? 'bg-amber-500 text-slate-950 shadow-md shadow-amber-500/30 font-extrabold' : 'text-slate-400 hover:text-white hover:bg-slate-900'}"
              >
                <span>{cat.catalyst_id}</span>
              </button>
            {/each}
          </div>

          <button
            type="button"
            on:click={syncFromCalendar}
            disabled={isSyncingCalendar}
            title="Tarik nilai rilis terkini langsung dari Kalender Resmi TradingView"
            class="flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-amber-500/10 hover:bg-amber-500/20 text-amber-300 border border-amber-500/30 hover:border-amber-400/60 transition-all cursor-pointer shadow-sm disabled:opacity-50"
          >
            <Lightning size={14} class={isSyncingCalendar ? "animate-spin text-amber-400" : "text-amber-400"} />
            <span>{isSyncingCalendar ? "Sinkronisasi..." : "⚡ Tarik Data Rilis Terkini"}</span>
          </button>
        </div>
      </div>

      <!-- Schedule Context Subheader -->
      {#if activeArbitrageTemplate}
        <div class="flex items-center gap-2 text-xs text-slate-400 py-3 font-mono">
          <Clock size={13} class="text-amber-400" />
          <span>Jadwal Rilis: {activeArbitrageTemplate.schedule_context}</span>
        </div>
      {/if}

      <!-- Grid 4 Kartu Metrik -->
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4 my-6">
        {#each editableMetrics as metric, idx}
          {@const evalItem = arbitrageResult?.evaluated_metrics?.[idx]}
          {@const bias = evalItem?.individual_bias || metric.individual_bias}
          <div class="bg-[#0A0A0A] border border-white/10 hover:border-amber-500/40 rounded-2xl p-4 transition-all flex flex-col justify-between">
            <div class="flex items-start justify-between gap-2 mb-3">
              <div>
                <span class="text-[10px] font-bold px-2 py-0.5 rounded-full uppercase tracking-wider {metric.category === 'core' ? 'bg-purple-500/20 text-purple-300 border border-purple-500/30' : 'bg-blue-500/20 text-blue-300 border border-blue-500/30'}">
                  {metric.category === 'core' ? 'Core Inti' : (metric.category === 'headline' ? 'Headline' : metric.category)}
                </span>
                <h4 class="font-outfit font-bold text-sm text-white mt-1.5">{metric.name}</h4>
              </div>
              <!-- Bias Badge -->
              {#if bias === 'HAWKISH_USD'}
                <span class="inline-flex items-center gap-1 text-[10px] font-bold px-2.5 py-1 rounded-lg bg-rose-500/15 text-rose-300 border border-rose-500/30 whitespace-nowrap">
                  <TrendDown size={12} />
                  <span>Hawkish USD</span>
                </span>
              {:else if bias === 'DOVISH_USD'}
                <span class="inline-flex items-center gap-1 text-[10px] font-bold px-2.5 py-1 rounded-lg bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 whitespace-nowrap">
                  <TrendUp size={12} />
                  <span>Dovish USD</span>
                </span>
              {:else}
                <span class="inline-flex items-center gap-1 text-[10px] font-bold px-2.5 py-1 rounded-lg bg-slate-800 text-slate-300 border border-slate-700 whitespace-nowrap">
                  <Minus size={12} />
                  <span>Netral</span>
                </span>
              {/if}
            </div>

            <!-- Value Row -->
            <div class="grid grid-cols-3 gap-2 py-2 px-3 rounded-xl bg-slate-900/60 border border-slate-800/80 text-xs mb-3">
              <div>
                <span class="text-[10px] text-slate-400 block">Sebelumnya</span>
                <span class="font-mono font-bold text-slate-300">{metric.previous}</span>
              </div>
              <div>
                <span class="text-[10px] text-slate-400 block">Konsensus</span>
                <span class="font-mono font-bold text-slate-300">{metric.forecast}</span>
              </div>
              <div>
                <span class="text-[10px] text-amber-400 block">Aktual Rilis</span>
                <input
                  type="text"
                  bind:value={metric.actual}
                  on:change={evaluateArbitrage}
                  class="font-mono font-bold text-amber-300 bg-slate-950/80 border border-slate-700 rounded px-1.5 py-0.5 text-xs w-full focus:outline-none focus:border-amber-400 transition-colors"
                  placeholder="Aktual"
                />
              </div>
            </div>

            {#if evalItem?.bias_explanation}
              <p class="text-[11px] text-slate-400 leading-relaxed italic border-t border-white/5 pt-2">
                {evalItem.bias_explanation}
              </p>
            {/if}
          </div>
        {/each}
      </div>

      <!-- Arbitrage Verdict Banner -->
      {#if arbitrageResult}
        <div class="mt-6 p-6 rounded-2xl border transition-all {arbitrageResult.headline_trap_risk === 'HIGH' ? 'bg-amber-950/20 border-amber-500/50' : (arbitrageResult.alignment_type === 'HARMONIC_ALIGNED' ? 'bg-slate-950 border-emerald-500/40' : 'bg-slate-950 border-slate-800')}">
          <!-- Ratio & Alignment State -->
          <div class="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-white/10">
            <div class="flex items-center gap-2">
              <span class="text-xs font-semibold text-slate-400">Rasio Konsensus 4 Sub-Data:</span>
              <span class="text-xs font-mono font-extrabold px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-700 text-white">
                {arbitrageResult.composite_ratio}
              </span>
            </div>
            <div>
              {#if arbitrageResult.alignment_type === 'HARMONIC_ALIGNED'}
                <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
                  <CheckCircle size={14} />
                  <span>Keselarasan Harmonis (4/4 Searah)</span>
                </span>
              {:else if arbitrageResult.alignment_type === 'DIVERGENCE_SPLIT'}
                <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-amber-500/20 text-amber-300 border border-amber-500/40">
                  <WarningCircle size={14} />
                  <span>Divergensi Terbelah (Split Data Arbitrase)</span>
                </span>
              {:else}
                <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-slate-800 text-slate-300 border border-slate-700">
                  <Minus size={14} />
                  <span>Data Berimbang (Konflik Range)</span>
                </span>
              {/if}
            </div>
          </div>

          <!-- Trap Warning Alert -->
          {#if arbitrageResult.trap_warning_detail}
            <div class="my-4 p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-start gap-3">
              <WarningCircle size={20} class="text-amber-400 shrink-0 mt-0.5" />
              <div class="text-xs text-amber-200 leading-relaxed font-medium">
                {arbitrageResult.trap_warning_detail}
              </div>
            </div>
          {/if}

          <!-- Recommendation Headline & Expected Pips -->
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4 my-4">
            <div class="bg-slate-900/60 p-4 rounded-xl border border-white/5">
              <span class="text-[10px] uppercase font-bold text-slate-400 tracking-wider">Arah Vonis Spot Emas</span>
              <div class="text-lg md:text-xl font-extrabold text-white font-outfit mt-1">
                {arbitrageResult.xau_verdict}
              </div>
            </div>
            <div class="bg-slate-900/60 p-4 rounded-xl border border-white/5">
              <span class="text-[10px] uppercase font-bold text-slate-400 tracking-wider">Proyeksi Amplitudo Volatilitas</span>
              <div class="text-lg md:text-xl font-extrabold text-amber-300 font-mono mt-1">
                {arbitrageResult.expected_pips}
              </div>
            </div>
          </div>

          <!-- Tactical Action -->
          <div class="mt-4 pt-3 border-t border-white/10">
            <span class="text-xs font-bold uppercase text-slate-400 tracking-wider flex items-center gap-1.5 mb-1.5">
              <Lightning size={14} class="text-amber-400" />
              <span>Instruksi Eksekusi Taktikal Institusional:</span>
            </span>
            <p class="text-xs md:text-sm text-slate-200 leading-relaxed">
              {arbitrageResult.tactical_action}
            </p>
          </div>

          <div class="flex items-center justify-between gap-3 mt-5 pt-3 border-t border-white/5 flex-wrap">
            <span class="text-[11px] text-slate-500">
              *Evaluasi real-time berbasis divergensi data BLS / Federal Reserve & likuiditas bursa COMEX.
            </span>
            <button
              type="button"
              on:click={evaluateArbitrage}
              disabled={isArbitrageLoading}
              class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-700 hover:border-amber-400/50 text-xs font-semibold text-white transition-all cursor-pointer shadow-sm disabled:opacity-50"
            >
              <ArrowsClockwise size={13} class={isArbitrageLoading ? 'animate-spin text-amber-400' : 'text-slate-400'} />
              <span>{isArbitrageLoading ? 'Mengevaluasi...' : 'Hitung Ulang Arbitrase'}</span>
            </button>
          </div>
        </div>
      {/if}

      <!-- Live Feed Berita Khusus Katalis Terpilih (TradingView & Official Wire) -->
      <div class="mt-8 pt-6 border-t border-slate-800/80">
        <div class="flex items-center justify-between mb-4 flex-wrap gap-2">
          <div class="flex items-center gap-2">
            <Newspaper size={17} class="text-amber-400" />
            <h3 class="font-outfit font-bold text-sm md:text-base text-white">
              Berita Terkini & Analisis Rilis: <span class="text-amber-400 font-mono">{selectedCatalystId}</span>
            </h3>
            <span class="text-[10px] font-bold px-2 py-0.5 rounded-md bg-amber-500/15 text-amber-300 border border-amber-500/30">
              Live Verified Feed
            </span>
          </div>
          <span class="text-[11px] text-slate-500 font-mono">
            TradingView News, Fed Wire & Reuters
          </span>
        </div>

        {#if isCatalystNewsLoading}
          <div class="p-8 text-center text-xs text-slate-400 flex items-center justify-center gap-2">
            <ArrowsClockwise size={16} class="animate-spin text-amber-400" />
            <span>Memuat berita resmi {selectedCatalystId}...</span>
          </div>
        {:else if catalystNews.length === 0}
          <div class="p-6 rounded-xl bg-slate-900/40 border border-slate-800/60 text-center text-xs text-slate-400">
            Belum ada rilis berita mendadak untuk katalis {selectedCatalystId} dalam 24 jam terakhir. Gunakan tombol kalkulator di atas untuk memproyeksikan skenario rilis.
          </div>
        {:else}
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
            {#each catalystNews as news}
              <div class="p-3.5 rounded-xl bg-[#0A0E17] hover:bg-[#0E1422] border border-white/10 hover:border-amber-500/40 transition-all flex flex-col justify-between group shadow-sm">
                <div>
                  <div class="flex items-center justify-between text-[10px] font-mono text-slate-400 mb-2 gap-2 flex-wrap">
                    <span class="px-2 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/25 font-bold uppercase tracking-wider">
                      {news.source || "TradingView"}
                    </span>
                    <span class="flex items-center gap-1 text-slate-400">
                      <Clock size={11} />
                      <span>{news.time || news.date || "Baru saja"}</span>
                    </span>
                  </div>
                  {#if news.url || news.source_url}
                    <a
                      href={news.url || news.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      class="inline-flex items-start gap-1 text-xs md:text-sm font-semibold text-slate-200 group-hover:text-amber-300 leading-snug transition-colors"
                    >
                      <span>{news.title}</span>
                      <ArrowUpRight size={13} class="shrink-0 text-slate-500 group-hover:text-amber-400 transition-colors mt-0.5" />
                    </a>
                  {:else}
                    <h4 class="text-xs md:text-sm font-semibold text-slate-200 group-hover:text-white leading-snug">
                      {news.title}
                    </h4>
                  {/if}
                </div>
                <div class="mt-3 pt-2 border-t border-white/5 flex items-center justify-between text-[10px] text-slate-500">
                  <span class="text-slate-400">{news.category || "US Economic Indicator"}</span>
                  <span class="px-1.5 py-0.2 rounded font-bold bg-rose-500/15 text-rose-300 border border-rose-500/30">
                    High Impact
                  </span>
                </div>
              </div>
            {/each}
          </div>
        {/if}
      </div>
    </div>
  {/if}



  <!-- Tab 2: Kalender Ekonomi 2+ Tahun (Antislop Financial Wire Design) -->
  {#if activeTab === 'calendar'}
    <div class="bg-gradient-to-b from-[#0B101B] via-[#0D1322] to-slate-950 border border-slate-800/90 rounded-2xl p-5 md:p-6 mb-8 shadow-xl relative overflow-hidden">
      <!-- Header & Toolbar -->
      <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-5 border-b border-slate-800/80 mb-5">
        <div>
          <div class="flex items-center gap-2 mb-1">
            <CalendarBlank size={18} class="text-amber-400" />
            <h3 class="font-outfit font-bold text-base md:text-lg text-white tracking-tight">
              {$language === 'en' ? "Global Economic Releases Calendar" : "Kalender Rilis Peristiwa Ekonomi Global"}
            </h3>
            <span class="text-[10px] font-mono font-bold px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              LIVE TV SYNC
            </span>
          </div>
          <p class="text-xs text-slate-400">
            {$language === 'en'
              ? "Schedule of institutional macroeconomic releases, inflation prints, and central bank catalysts."
              : "Jadwal rilis resmi indikator makroekonomi, inflasi, tenaga kerja, dan suku bunga acuan bank sentral."}
          </p>
        </div>

        <!-- Quick Search & Refresh Action -->
        <div class="flex items-center gap-2.5 shrink-0 flex-wrap sm:flex-nowrap">
          <div class="relative flex items-center">
            <MagnifyingGlass size={13} class="absolute left-3 text-slate-400 pointer-events-none" />
            <input
              type="text"
              bind:value={calendarSearchQuery}
              placeholder={$language === 'en' ? "Search release / country..." : "Cari nama rilis / negara..."}
              class="pl-8 pr-3 py-1.5 rounded-xl bg-slate-950/70 border border-slate-800 focus:border-amber-500/50 focus:outline-none text-xs text-slate-200 placeholder:text-slate-500 transition-all w-48 sm:w-56"
            />
            {#if calendarSearchQuery}
              <button
                type="button"
                on:click={() => (calendarSearchQuery = '')}
                class="absolute right-2.5 text-xs text-slate-400 hover:text-white"
              >
                ✕
              </button>
            {/if}
          </div>

          <button
            type="button"
            on:click={refreshCalendarOnly}
            disabled={calendarLoading}
            class="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-semibold bg-slate-800/90 hover:bg-slate-700/90 text-slate-200 border border-slate-700/80 transition-all cursor-pointer shadow-sm active:scale-95 disabled:opacity-50 shrink-0"
            title="Sinkronisasi Data Terkini dari Kalender TradingView"
          >
            <ArrowsClockwise size={13} class={calendarLoading ? 'animate-spin text-amber-400' : 'text-slate-400'} />
            <span>{$language === 'en' ? "Live Sync" : "Segarkan Kalender"}</span>
          </button>
        </div>
      </div>

      <!-- Segmented Controls Filter Bar -->
      <div class="flex flex-col md:flex-row md:items-center justify-between gap-3 pb-4 mb-4 text-xs border-b border-slate-800/60">
        <div class="flex flex-wrap items-center gap-3">
          <!-- Time Range Segmented Controller -->
          <div class="inline-flex items-center p-1 rounded-xl bg-slate-950/80 border border-slate-800/80 text-xs">
            <button
              type="button"
              on:click={() => (calendarTimeRange = 'all')}
              class="px-3 py-1 rounded-lg text-xs font-medium transition-all {calendarTimeRange === 'all' ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30' : 'text-slate-400 hover:text-white'}"
            >
              {$language === 'en' ? "All Releases" : "Semua"}
            </button>
            <button
              type="button"
              on:click={() => (calendarTimeRange = 'upcoming')}
              class="px-3 py-1 rounded-lg text-xs font-medium transition-all {calendarTimeRange === 'upcoming' ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30' : 'text-slate-400 hover:text-white'}"
            >
              {$language === 'en' ? "Upcoming" : "Mendatang"}
            </button>
            <button
              type="button"
              on:click={() => (calendarTimeRange = 'today')}
              class="px-3 py-1 rounded-lg text-xs font-medium transition-all {calendarTimeRange === 'today' ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30' : 'text-slate-400 hover:text-white'}"
            >
              {$language === 'en' ? "Today" : "Hari Ini"}
            </button>
            <button
              type="button"
              on:click={() => (calendarTimeRange = 'week')}
              class="px-3 py-1 rounded-lg text-xs font-medium transition-all {calendarTimeRange === 'week' ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30' : 'text-slate-400 hover:text-white'}"
            >
              {$language === 'en' ? "This Week" : "Pekan Ini"}
            </button>
          </div>

          <!-- Impact Filter -->
          <div class="inline-flex items-center p-1 rounded-xl bg-slate-950/80 border border-slate-800/80 text-xs">
            <button
              type="button"
              on:click={() => (selectedImpactFilter = null)}
              class="px-2.5 py-1 rounded-lg text-xs transition-all {selectedImpactFilter === null ? 'bg-slate-800 text-white font-bold' : 'text-slate-400 hover:text-white'}"
            >
              {$t("macro.calendar.all")}
            </button>
            <button
              type="button"
              on:click={() => (selectedImpactFilter = 3)}
              class="px-2.5 py-1 rounded-lg text-xs transition-all {selectedImpactFilter === 3 ? 'bg-rose-500/20 text-rose-300 font-bold border border-rose-500/30' : 'text-slate-400 hover:text-rose-300'}"
            >
              {$t("macro.calendar.high")}
            </button>
            <button
              type="button"
              on:click={() => (selectedImpactFilter = 2)}
              class="px-2.5 py-1 rounded-lg text-xs transition-all {selectedImpactFilter === 2 ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30' : 'text-slate-400 hover:text-amber-300'}"
            >
              {$t("macro.calendar.medium")}
            </button>
          </div>

          <!-- Currency Filter -->
          <div class="inline-flex items-center p-1 rounded-xl bg-slate-950/80 border border-slate-800/80 text-xs">
            <button
              type="button"
              on:click={() => (selectedCurrencyFilter = 'ALL')}
              class="px-2.5 py-1 rounded-lg text-xs transition-all {selectedCurrencyFilter === 'ALL' ? 'bg-slate-800 text-white font-bold' : 'text-slate-400 hover:text-white'}"
            >
              ALL
            </button>
            <button
              type="button"
              on:click={() => (selectedCurrencyFilter = 'USD')}
              class="px-2.5 py-1 rounded-lg text-xs transition-all {selectedCurrencyFilter === 'USD' ? 'bg-emerald-500/20 text-emerald-300 font-bold border border-emerald-500/30' : 'text-slate-400 hover:text-emerald-300'}"
            >
              🇺🇸 USD
            </button>
            <button
              type="button"
              on:click={() => (selectedCurrencyFilter = 'EUR')}
              class="px-2.5 py-1 rounded-lg text-xs transition-all {selectedCurrencyFilter === 'EUR' ? 'bg-blue-500/20 text-blue-300 font-bold border border-blue-500/30' : 'text-slate-400 hover:text-blue-300'}"
            >
              🇪🇺 EUR
            </button>
            <button
              type="button"
              on:click={() => (selectedCurrencyFilter = 'GBP')}
              class="px-2.5 py-1 rounded-lg text-xs transition-all {selectedCurrencyFilter === 'GBP' ? 'bg-indigo-500/20 text-indigo-300 font-bold border border-indigo-500/30' : 'text-slate-400 hover:text-indigo-300'}"
            >
              🇬🇧 GBP
            </button>
          </div>
        </div>

        <!-- Tier-1 Arbitrase Focus Toggle Pill -->
        <button
          type="button"
          on:click={() => (onlyHighImpactXau = !onlyHighImpactXau)}
          class="px-3 py-1.5 rounded-xl text-xs font-bold transition-all flex items-center gap-1.5 shrink-0 self-start md:self-auto {onlyHighImpactXau ? 'bg-amber-500/25 text-amber-300 border border-amber-500/50 shadow-md shadow-amber-500/10' : 'bg-slate-950/60 text-slate-400 border border-slate-800 hover:border-slate-700 hover:text-slate-200'}"
          title="Saring khusus 4 Data Arbitrase Penggerak Utama XAU: PPI, CPI, NFP, FOMC"
        >
          <span>⭐</span>
          <span>{$language === 'en' ? "Tier-1 Focus (PPI, CPI, NFP, FOMC)" : "Fokus 4 Data (PPI, CPI, NFP, FOMC)"}</span>
        </button>
      </div>

      <!-- Calendar Content / Groups or Empty State -->
      {#if calendarLoading}
        <div class="py-16 text-center text-xs text-slate-500 flex flex-col items-center justify-center space-y-2">
          <ArrowsClockwise size={26} class="animate-spin text-amber-400 mx-auto" />
          <span class="font-medium text-slate-400">{$language === 'en' ? "Loading economic calendar from TradingView..." : "Memuat data kalender ekonomi dari TradingView..."}</span>
        </div>
      {:else if groupedCalendarEvents.length === 0}
        <div class="py-12 px-6 text-center bg-slate-950/40 rounded-2xl border border-slate-800/80 my-4">
          <div class="w-12 h-12 rounded-2xl bg-slate-800/80 border border-slate-700 flex items-center justify-center mx-auto mb-3 text-slate-400">
            <CalendarBlank size={24} />
          </div>
          <h4 class="text-sm font-semibold text-white mb-1">
            {$language === 'en' ? "No Economic Releases Matching Active Filters" : "Tidak Ada Data Rilis yang Cocok dengan Filter"}
          </h4>
          <p class="text-xs text-slate-400 max-w-md mx-auto mb-4 leading-relaxed">
            {$language === 'en'
              ? "There are currently no scheduled releases for the chosen time range or search term. Try selecting All Releases or reset active filters."
              : "Tidak terdapat agenda rilis untuk periode waktu atau kata kunci yang dipilih. Silakan pilih Semua Rilis atau reset filter."}
          </p>
          <button
            type="button"
            on:click={() => { calendarTimeRange = 'all'; onlyHighImpactXau = false; selectedImpactFilter = null; selectedCurrencyFilter = 'ALL'; calendarSearchQuery = ''; }}
            class="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/30 text-amber-300 text-xs font-semibold transition-all cursor-pointer"
          >
            <ArrowsClockwise size={13} />
            <span>{$language === 'en' ? "Reset All Filters" : "Reset Semua Filter"}</span>
          </button>
        </div>
      {:else}
        <div class="space-y-6">
          {#each groupedCalendarEvents as group}
            <div class="rounded-2xl border border-slate-800/80 bg-slate-950/30 overflow-hidden">
              <!-- Date Ribbon Header -->
              <div class="px-4 py-2.5 bg-slate-900/80 border-b border-slate-800/80 flex items-center justify-between gap-3">
                <div class="flex items-center gap-2">
                  <CalendarBlank size={14} class="text-amber-400" />
                  <span class="font-outfit font-bold text-xs md:text-sm text-white capitalize">
                    {group.displayDate}
                  </span>
                  {#if group.isToday}
                    <span class="px-2 py-0.2 rounded-full text-[9px] font-mono font-bold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                      {$language === 'en' ? 'TODAY' : 'HARI INI'}
                    </span>
                  {:else if group.isTomorrow}
                    <span class="px-2 py-0.2 rounded-full text-[9px] font-mono font-bold bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                      {$language === 'en' ? 'TOMORROW' : 'BESOK'}
                    </span>
                  {/if}
                </div>
                <span class="text-[11px] font-mono text-slate-500">
                  {group.events.length} {$language === 'en' ? 'events' : 'peristiwa'}
                </span>
              </div>

              <!-- Table under Date Ribbon -->
              <div class="overflow-x-auto">
                <table class="w-full text-left text-xs border-collapse">
                   <thead>
                     <tr class="text-[10px] text-slate-500 border-b border-slate-800/70 font-mono uppercase bg-slate-950/40">
                       <th class="py-2 px-4 w-20">{$language === 'en' ? "Time" : "Waktu"}</th>
                       <th class="py-2 px-3 w-20">{$language === 'en' ? "Country" : "Negara"}</th>
                       <th class="py-2 px-3 w-20">{$language === 'en' ? "Impact" : "Dampak"}</th>
                       <th class="py-2 px-4">{$language === 'en' ? "Event Headline" : "Nama Peristiwa"}</th>
                       <th class="py-2 px-3 text-right w-24">{$t("macro.calendar.prev")}</th>
                       <th class="py-2 px-3 text-right w-24">{$t("macro.calendar.forecast")}</th>
                       <th class="py-2 px-4 text-right w-28">{$t("macro.calendar.actual")}</th>
                     </tr>
                   </thead>
                   <tbody class="divide-y divide-slate-800/40 font-inter">
                     {#each group.events as ev}
                       {@const isTier1 = isTier1ArbitrageEvent(ev.title)}
                       <tr class="hover:bg-slate-800/30 transition-colors {isTier1 ? 'bg-amber-500/[0.02]' : ''}">
                         <td class="py-2.5 px-4 font-mono text-xs text-slate-400 whitespace-nowrap">
                           {ev.time || "—"}
                         </td>
                         <td class="py-2.5 px-3 whitespace-nowrap">
                           <span class="inline-flex items-center gap-1 font-semibold text-xs text-white">
                             <span>{ev.flag || (ev.country === 'US' ? '🇺🇸' : (ev.country === 'EU' ? '🇪🇺' : (ev.country === 'GB' ? '🇬🇧' : '🌐')))}</span>
                             <span>{ev.country || "US"}</span>
                           </span>
                         </td>
                         <td class="py-2.5 px-3 whitespace-nowrap">
                           <span class="text-[9px] font-bold px-1.5 py-0.5 rounded border {ev.impact === 3 ? 'bg-rose-500/10 text-rose-300 border-rose-500/25' : (ev.impact === 2 ? 'bg-amber-500/10 text-amber-300 border-amber-500/25' : 'bg-slate-800/60 text-slate-400 border-slate-700/50')}">
                             {ev.impact === 3 ? ($language === 'en' ? 'High' : 'Tinggi') : (ev.impact === 2 ? ($language === 'en' ? 'Medium' : 'Sedang') : ($language === 'en' ? 'Low' : 'Rendah'))}
                           </span>
                         </td>
                         <td class="py-2.5 px-4 font-medium text-slate-200">
                           <div class="flex items-center gap-1.5 flex-wrap">
                             <span>{ev.title}</span>
                             {#if isTier1}
                               <span class="px-1.5 py-0.2 rounded text-[9px] font-mono font-bold bg-amber-500/15 text-amber-300 border border-amber-500/30">
                                 Tier-1
                               </span>
                             {/if}
                           </div>
                         </td>
                         <td class="py-2.5 px-3 text-right font-mono text-xs text-slate-400 whitespace-nowrap">
                           {ev.previous || "—"}
                         </td>
                         <td class="py-2.5 px-3 text-right font-mono text-xs text-slate-300 whitespace-nowrap">
                           {ev.forecast || "—"}
                         </td>
                         <td class="py-2.5 px-4 text-right font-mono text-xs whitespace-nowrap">
                           {#if ev.actual && ev.actual !== '—' && ev.actual !== '-'}
                             <span class="font-bold text-emerald-400">{ev.actual}</span>
                           {:else if ev.status_label === 'UPCOMING' || ev.date >= todayIsoDate}
                             <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/20 text-[10px] font-semibold">
                               <span class="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse"></span>
                               {$language === 'en' ? 'Upcoming' : 'Mendatang'}
                             </span>
                           {:else}
                             <span class="text-slate-500 font-mono">—</span>
                           {/if}
                         </td>
                       </tr>
                     {/each}
                   </tbody>
                 </table>
               </div>
             </div>
           {/each}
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
              {#if !desk.thesis || desk.bias === 'PROCESSING'}
                <span class="text-[10px] font-bold px-2 py-0.5 rounded border bg-amber-500/10 text-amber-300 border-amber-500/30 flex items-center gap-1">
                  <span class="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse"></span>
                  PROCESSING
                </span>
              {:else}
                <span class="text-[10px] font-bold px-2 py-0.5 rounded border {desk.bias === 'BULLISH' ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30' : (desk.bias === 'BEARISH' ? 'bg-rose-500/15 text-rose-400 border-rose-500/30' : 'bg-amber-500/15 text-amber-400 border-amber-500/30')}">
                  {desk.bias}
                </span>
              {/if}
            </div>
            <div class="text-[11px] text-purple-400 font-medium mb-3">{desk.title}</div>
            {#if !desk.thesis || desk.bias === 'PROCESSING'}
              <div class="py-5 px-3 flex flex-col items-center justify-center text-center space-y-1.5 rounded-xl bg-slate-950/40 border border-slate-800/40 my-2">
                <div class="flex items-center gap-1.5 text-amber-400 text-xs font-mono font-medium">
                  <span class="w-2 h-2 rounded-full bg-amber-400 animate-pulse"></span>
                  <span>{$language === 'en' ? 'Evaluating Catalyst Data...' : 'Sedang Memproses Analisis...'}</span>
                </div>
                <p class="text-[11px] text-slate-500 max-w-xs leading-relaxed">
                  {$language === 'en' ? `Specialist desk evaluating simultaneous release of ${selectedCatalystId}.` : `Meja spesialis sedang mengevaluasi rilis data simultan ${selectedCatalystId}.`}
                </p>
              </div>
            {:else}
              <p class="text-xs text-slate-300 leading-relaxed mb-4">{desk.thesis}</p>
            {/if}
          </div>

          {#if !desk.thesis || desk.bias === 'PROCESSING'}
            <div class="pt-3 border-t border-slate-800/80 flex items-center justify-between text-[11px] font-mono text-slate-500">
              <span>{$t("macro.council.conviction")}: <span class="text-slate-400">—</span></span>
              <span>{$t("macro.council.impactPips")}: <span class="text-slate-400">—</span></span>
            </div>
          {:else}
            <div class="pt-3 border-t border-slate-800/80 flex items-center justify-between text-[11px] font-mono text-slate-400">
              <span>{$t("macro.council.conviction")}: <strong class="text-white">{desk.conviction}%</strong></span>
              <span>{$t("macro.council.impactPips")}: <strong class="{desk.pips && desk.pips.startsWith('-') ? 'text-rose-400' : 'text-emerald-400'}">{desk.pips}</strong></span>
            </div>
          {/if}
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
              {$language === 'en' ? "Multi-Asset Market Synthesis" : "Ringkasan Sintesis Multi-Aset"}
            </h3>
            <p class="text-xs text-slate-400 mt-0.5">
              {$language === 'en' ? "Institutional desk analysis across global commodities and currency benchmarks" : "Analisis meja institusional pada komoditas acuan dan pasar valuta global"}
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
  {/if}
</div>

