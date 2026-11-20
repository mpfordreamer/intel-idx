<script lang="ts">
  import { onMount } from 'svelte';
  import { t, language } from '../../lib/i18n';
  import {
    Sparkle,
    Clock,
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
    MagnifyingGlass,
    PencilSimple,
    Check,
    ArrowCounterClockwise
  } from 'phosphor-svelte';
  import { clientCacheDB } from '../../models/clientCacheDB';
  import { resolveApiUrl } from '../../services/apiClient';
  import ExpertAgentSummary from './ExpertAgentSummary.svelte';

  function formatCleanSignal(sig: string | null | undefined): string {
    if (!sig) return "—";
    return String(sig).replace(/_/g, " ").trim();
  }

  let activeTab: 'arbitrage' | 'council' | 'calendar' = 'arbitrage';
  let isRefreshing = false;
  let lastSyncTime = new Date().toLocaleTimeString();

  // Arbitrase 4 News State (XAU/USD High-Impact Releases: PPI, CPI, NFP, FOMC)
  let arbitrageCatalysts: any[] = [];
  let selectedCatalystId: string = "PPI";
  let activeArbitrageTemplate: any = null;
  let editableMetrics: any[] = [];
  let originalScrapedMetrics: any[] = [];
  let editingIndices: Record<number, boolean> = {};
  let arbitrageResult: any = null;
  let isArbitrageLoading = false;
  let onlyHighImpactXau = false;
  let catalystNews: any[] = [];
  let isCatalystNewsLoading = false;
  let showAllCatalystNews = false;
  let isSyncingCalendar = false;

  function toggleEditMetric(idx: number) {
    editingIndices[idx] = !editingIndices[idx];
    editingIndices = { ...editingIndices };
    if (!editingIndices[idx]) {
      evaluateArbitrage();
    }
  }

  function resetMetricToScraped(idx: number) {
    if (originalScrapedMetrics[idx]) {
      editableMetrics[idx] = { ...originalScrapedMetrics[idx] };
      editableMetrics = [...editableMetrics];
      evaluateArbitrage();
    }
  }

  // Automated Scraped News and AI Decision State
  let autoVerdict = {
    headline: "Evaluasi Simultan Katalis Berdampak Tinggi Spot Gold",
    newsSource: "Kawat Berita Makro Resmi",
    scrapedAgo: "Real-Time Feed",
    bullishCount: 10,
    bearishCount: 2,
    neutralCount: 3,
    recommendation: "🎯 Rekomendasi : TRAP REVERSAL BUY",
    pipsEstimate: "Spike -70 Pips -> Reversal +220 Pips",
    tradingAction: "MOMENTUM REVERSAL BUY",
    tradingActionDesc: "Tunggu konfirmasi candle 15 menit pasca rilis berita. Hindari mengejar spike pembukaan di zona premium.",
    tacticalPlaybook: "Divergensi data menghasilkan sapuan likuiditas sell-side di discount FVG sebelum akumulasi institusional membalikkan tren ke atas.",
    latestNewsTitle: "Evaluasi Arbitrase Data Rilis Simultan Spot Gold"
  };

  let expertSynthesisSummary: { id: any; en: any } | null = null;

  // Economic Calendar Events (Instant Cache Hydration from SessionStorage)
  let calendarEvents: any[] = (() => {
    if (typeof window !== 'undefined') {
      try {
        const raw = sessionStorage.getItem("xau_calendar_events_v1");
        if (raw) {
          const parsed = JSON.parse(raw);
          if (Array.isArray(parsed) && parsed.length > 0) return parsed;
        }
      } catch (_) {}
    }
    return [];
  })();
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
    { id: 13, name: "Chief Investment Strategist", title: "Asset Allocation & Cross-Asset Rebalance", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 14, name: "Warren Buffett", title: "Value & Economic Moat Specialist", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" },
    { id: 15, name: "Jerome Powell", title: "Fed Interest Rate & Monetary Stance", bias: "PROCESSING", conviction: 0, pips: "—", thesis: "" }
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
      const res = await fetch(resolveApiUrl(`/api/v1/xau/arbitrage-data/news?catalyst_id=${catId}&limit=20`));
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
      const res = await fetch(resolveApiUrl(`/api/v1/xau/arbitrage-data/sync?catalyst_id=${selectedCatalystId}`));
      if (res.ok) {
        const syncedTemplate = await res.json();
        if (syncedTemplate && Array.isArray(syncedTemplate.metrics)) {
          editableMetrics = syncedTemplate.metrics.map((m: any) => ({ ...m }));
          originalScrapedMetrics = syncedTemplate.metrics.map((m: any) => ({ ...m }));
          editingIndices = {};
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
      const res = await fetch(resolveApiUrl("/api/v1/xau/arbitrage-data/catalysts?auto_sync=true"));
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
      originalScrapedMetrics = found.metrics.map((m: any) => ({ ...m }));
      editingIndices = {};
      evaluateArbitrage();
      loadCatalystNews(id);
    }
  }

  async function evaluateArbitrage() {
    if (!editableMetrics || editableMetrics.length !== 4) return;
    isArbitrageLoading = true;
    try {
      const res = await fetch(resolveApiUrl("/api/v1/xau/arbitrage-data/evaluate"), {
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

      // 1. Fetch Automated AI Decision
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
          if (dec.tactical_playbook) {
            autoVerdict.tacticalPlaybook = typeof dec.tactical_playbook === 'object'
              ? (dec.tactical_playbook[$language] || dec.tactical_playbook.id)
              : dec.tactical_playbook;
          }
          if (dec.bullish_votes) autoVerdict.bullishCount = dec.bullish_votes;
          if (dec.bearish_votes) autoVerdict.bearishCount = dec.bearish_votes;
          if (dec.neutral_votes) autoVerdict.neutralCount = dec.neutral_votes;
          if (dec.expert_synthesis || dec.expert_synthesis_summary) {
            expertSynthesisSummary = dec.expert_synthesis_summary || dec.expert_synthesis;
          }
          autoVerdict = { ...autoVerdict };
        }
      } catch {
        // ignore cache read error
      }

      // 2. Fetch Economic Calendar (Up to 300 events - Instant Cache First)
      if (calendarEvents.length === 0) {
        calendarLoading = true;
      }
      let res = await fetch(resolveApiUrl("/api/v1/xau/calendar?limit=300"));
      if (!res.ok) {
        res = await fetch(resolveApiUrl("/api/v1/news/calendar?limit=300"));
      }
      if (res.ok) {
        const json = await res.json();
        const evList = json.events || json || [];
        if (Array.isArray(evList) && evList.length > 0) {
          calendarEvents = evList;
          try {
            sessionStorage.setItem("xau_calendar_events_v1", JSON.stringify(evList));
          } catch (_) {}
          await clientCacheDB.saveNavbarCategoryCache("xau", "calendar_events", calendarEvents, 900000);
        } else if (calendarEvents.length === 0) {
          const cached = await clientCacheDB.getNavbarCategoryCache<any[]>("xau", "calendar_events");
          if (cached && cached.data && cached.data.length > 0) {
            calendarEvents = cached.data;
          }
        }
      } else if (calendarEvents.length === 0) {
        const cached = await clientCacheDB.getNavbarCategoryCache<any[]>("xau", "calendar_events");
        if (cached && cached.data && cached.data.length > 0) {
          calendarEvents = cached.data;
        }
      }
    } catch {
      if (calendarEvents.length === 0) {
        const cached = await clientCacheDB.getNavbarCategoryCache<any[]>("xau", "calendar_events");
        if (cached && cached.data && cached.data.length > 0) {
          calendarEvents = cached.data;
        }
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
      try {
        let syncRes = await fetch(resolveApiUrl("/api/v1/xau/calendar/sync"), { method: "POST" });
        if (!syncRes.ok) {
          await fetch(resolveApiUrl("/api/v1/news/calendar/sync?force_live=true"), { method: "POST" });
        }
      } catch (err) {
        console.warn("Live sync trigger skipped:", err);
      }

      let res = await fetch(resolveApiUrl("/api/v1/xau/calendar?limit=300&force_live=true"));
      if (!res.ok) {
        res = await fetch(resolveApiUrl("/api/v1/news/calendar?limit=300"));
      }
      if (res.ok) {
        const json = await res.json();
        const evList = json.events || json || [];
        if (Array.isArray(evList) && evList.length > 0) {
          calendarEvents = evList;
          try {
            sessionStorage.setItem("xau_calendar_events_v1", JSON.stringify(evList));
          } catch (_) {}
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

  onMount(async () => {
    if (calendarEvents.length === 0) {
      try {
        const cached = await clientCacheDB.getNavbarCategoryCache<any[]>("xau", "calendar_events");
        if (cached && cached.data && cached.data.length > 0) {
          calendarEvents = cached.data;
        }
      } catch (_) {}
    }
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

<div class="w-full text-white font-inter">
  <!-- Gold Analysis Header Title -->
  <div class="flex items-center justify-between mb-6">
    <div class="flex items-center gap-2.5">
      <div class="w-2.5 h-7 bg-gradient-to-b from-amber-400 to-amber-600 rounded-full shadow-[0_0_8px_rgba(251,191,36,0.4)]"></div>
      <div>
        <div class="flex items-center gap-2.5">
          <h2 class="text-xl md:text-2xl font-bold font-outfit text-white tracking-tight">
            {$t("macro.xau_analysis.title")}
          </h2>
          <span class="px-2.5 py-0.5 text-[10px] md:text-[11px] font-extrabold rounded-md bg-amber-500/15 text-amber-300 font-mono tracking-wider shadow-sm">
            MESIN ARBITRASE DATA
          </span>
        </div>
        <p class="text-xs text-slate-400 mt-1">
          {$language === 'en'
            ? 'Unified Spot Gold (XAU/USD) quantitative intelligence: data divergence evaluation, Expert AI Agent consensus, and official economic calendar.'
            : 'Pusat analisis terpadu Spot Gold (XAU/USD): evaluasi divergensi data rilis simultan, konsensus Expert AI Agent, dan kalender ekonomi resmi.'}
        </p>
      </div>
    </div>

    <div class="flex items-center gap-2.5 text-xs">
      <span class="text-slate-500 font-mono text-[11px] hidden sm:inline">Sync: {lastSyncTime}</span>
      <button
        type="button"
        on:click={loadData}
        disabled={isRefreshing}
        class="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-900/90 hover:bg-slate-800 text-slate-300 hover:text-white text-xs font-semibold border border-white/5 transition-all cursor-pointer shadow-sm disabled:opacity-50"
      >
        <ArrowsClockwise size={13} class={isRefreshing ? "animate-spin text-amber-400" : "text-slate-400"} />
        <span>{isRefreshing ? $t("macro.verdict.refreshing") : $t("macro.verdict.refreshBtn")}</span>
      </button>
    </div>
  </div>

  <!-- Suite Tab Navigation (Simple & Harmonious - Borderless) -->
  <div class="flex items-center gap-2 border-b border-white/5 mb-6 pb-2 text-xs font-semibold overflow-x-auto no-scrollbar">
    <button
      type="button"
      on:click={() => (activeTab = 'arbitrage')}
      class="px-4 py-2 rounded-xl transition-all cursor-pointer shrink-0 flex items-center gap-1.5 {activeTab === 'arbitrage' ? 'bg-amber-500 text-slate-950 shadow-lg shadow-amber-500/20 font-bold' : 'bg-slate-900/60 text-slate-300 hover:text-white hover:bg-slate-800'}"
    >
      <Scales size={15} />
      <span>{$language === 'en' ? 'Data Arbitrage' : 'Arbitrase Data'}</span>
      <span class="text-[9px] px-1.5 py-0.2 rounded-full font-bold {activeTab === 'arbitrage' ? 'bg-slate-950 text-amber-300' : 'bg-amber-500/20 text-amber-300'}">XAU</span>
    </button>

    <button
      type="button"
      on:click={() => (activeTab = 'council')}
      class="px-4 py-2 rounded-xl transition-all cursor-pointer shrink-0 flex items-center gap-1.5 {activeTab === 'council' ? 'bg-amber-500 text-slate-950 shadow-lg shadow-amber-500/20 font-bold' : 'bg-slate-900/60 text-slate-400 hover:text-white hover:bg-slate-800'}"
    >
      <Buildings size={15} />
      <span>{$t("macro.council.tab") || "Expert AI Agent"}</span>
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

  <!-- Tab 0: Mesin Arbitrase Data Rilis Simultan (High-Impact PPI, CPI, NFP, FOMC) -->
  {#if activeTab === 'arbitrage'}
    <div class="bg-gradient-to-br from-[#0B101B] via-[#0D1322] to-slate-950 rounded-3xl p-6 md:p-8 shadow-2xl relative overflow-hidden mb-8">
      <div class="absolute -top-24 -right-24 w-80 h-80 bg-amber-500/10 rounded-full blur-3xl pointer-events-none"></div>

      <!-- Header & Catalyst Selector -->
      <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-5 pb-6 border-b border-white/5">
        <div>
          <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-amber-500/10 text-amber-300 text-xs font-semibold tracking-wide uppercase mb-2">
            <Scales size={14} class="text-amber-400" />
            <span>{$language === 'en' ? 'Simultaneous Data Arbitrage Engine' : 'Mesin Arbitrase Data Rilis Simultan'}</span>
          </div>
          <h2 class="text-xl md:text-3xl font-extrabold font-outfit text-white tracking-tight">
            {activeArbitrageTemplate ? activeArbitrageTemplate.catalyst_name : ($language === 'en' ? "Simultaneous Release Arbitrage Evaluation" : "Evaluasi Arbitrase Data Rilis")}
          </h2>
          <p class="text-xs md:text-sm text-slate-400 mt-1 max-w-2xl leading-relaxed">
            {activeArbitrageTemplate ? activeArbitrageTemplate.dominant_rule : ($language === 'en' ? "Analyzing simultaneous sub-data prints (Actual vs Forecast vs Previous) to detect market divergence and headline trap risks." : "Menganalisis sub-data simultan (Actual vs Forecast vs Previous) untuk mendeteksi divergensi pasar dan jebakan headline.")}
          </p>
        </div>

        <!-- Catalyst Pills & Quick Sync Button -->
        <div class="flex items-center gap-2.5 flex-wrap">
          <div class="flex items-center gap-1.5 p-1 rounded-2xl bg-slate-950/80 border border-white/5">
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
            title={$language === 'en' ? "Fetch latest release values directly from Official TradingView Calendar" : "Tarik nilai rilis terkini langsung dari Kalender Resmi TradingView"}
            class="flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-amber-500/10 hover:bg-amber-500/20 text-amber-300 border border-amber-500/30 hover:border-amber-400/60 transition-all cursor-pointer shadow-sm disabled:opacity-50"
          >
            <ArrowsClockwise size={13} class={isSyncingCalendar ? "animate-spin text-amber-400" : ""} />
            <span>{isSyncingCalendar ? ($language === 'en' ? "Syncing..." : "Sinkronisasi...") : ($language === 'en' ? "Sync from TV Calendar" : "Sync dari Kalender TV")}</span>
          </button>
        </div>
      </div>

      <!-- Composite Metrics Grid (Scraped-First by Default, Pencil Logo for Manual Simulation) -->
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 py-6 border-b border-white/5">
        {#each editableMetrics as m, idx}
          {@const isEditingThis = !!editingIndices[idx]}
          {@const evalM = arbitrageResult && arbitrageResult.evaluated_metrics && arbitrageResult.evaluated_metrics[idx]}
          <div class="bg-slate-900/70 border {isEditingThis ? 'border-amber-500/70 shadow-lg shadow-amber-500/10' : 'border-transparent'} rounded-2xl p-4 flex flex-col justify-between hover:border-amber-500/40 transition-all relative group">
            <div>
              <div class="flex items-center justify-between gap-2 mb-2">
                <div class="flex items-center gap-1.5 flex-wrap">
                  <span class="text-[10px] font-mono px-2 py-0.5 rounded font-bold uppercase tracking-wider {m.category === 'core' ? 'bg-purple-500/15 text-purple-300 border border-purple-500/30' : 'bg-amber-500/15 text-amber-300 border border-amber-500/30'}">
                    {m.category || 'headline'}
                  </span>
                  {#if !isEditingThis}
                    <span class="text-[9px] font-mono px-1.5 py-0.2 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center gap-1">
                      <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
                      {$language === 'en' ? "Scraped Data" : "Data Scrap"}
                    </span>
                  {:else}
                    <span class="text-[9px] font-mono px-1.5 py-0.2 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30 font-bold">
                      {$language === 'en' ? "Simulation" : "Simulasi"}
                    </span>
                  {/if}
                </div>

                <!-- Pencil Logo Button at Top Corner -->
                <div class="flex items-center gap-1">
                  {#if isEditingThis}
                    <button
                      type="button"
                      on:click={() => resetMetricToScraped(idx)}
                      title={$language === 'en' ? "Reset to original scraper values" : "Reset ke nilai scraper asli"}
                      class="p-1 rounded-lg text-slate-400 hover:text-white bg-slate-800/80 hover:bg-slate-700 transition-all cursor-pointer"
                    >
                      <ArrowCounterClockwise size={12} />
                    </button>
                  {/if}
                  <button
                    type="button"
                    on:click={() => toggleEditMetric(idx)}
                    title={isEditingThis ? ($language === 'en' ? "Lock simulation values" : "Kunci nilai simulasi") : ($language === 'en' ? "Manual edit for what-if simulation" : "Edit manual untuk simulasi apa-jika")}
                    class="p-1.5 rounded-lg transition-all cursor-pointer flex items-center justify-center {isEditingThis ? 'bg-amber-500 text-slate-950 font-extrabold shadow-sm' : 'text-slate-400 hover:text-white bg-slate-800/60 hover:bg-slate-800 border border-slate-700/60'}"
                  >
                    {#if isEditingThis}
                      <Check size={13} weight="bold" />
                    {:else}
                      <PencilSimple size={13} weight="bold" />
                    {/if}
                  </button>
                </div>
              </div>

              <h4 class="text-xs font-bold text-white mb-3 line-clamp-1" title={m.name}>{m.name}</h4>

              <div class="space-y-2 text-xs font-mono">
                <!-- Previous -->
                <div class="flex items-center justify-between">
                  <span class="text-slate-400">{$language === 'en' ? "Previous:" : "Sebelumnya:"}</span>
                  <span class="text-slate-300 font-semibold">{m.previous || "—"}</span>
                </div>

                <!-- Forecast (AI Forecast / Proyeksi AI) -->
                <div class="flex items-center justify-between">
                  <div class="flex items-center gap-1">
                    <span class="text-slate-400">{$language === 'en' ? "Forecast:" : "Proyeksi:"}</span>
                    <span class="text-[9px] px-1 py-0.2 rounded bg-blue-500/15 text-blue-300 border border-blue-500/30 font-bold" title={$language === 'en' ? "AI Projection & Calendar Consensus" : "Proyeksi AI & Konsensus Kalender"}>AI</span>
                  </div>
                  {#if isEditingThis}
                    <input
                      type="text"
                      bind:value={m.forecast}
                      on:change={evaluateArbitrage}
                      class="w-20 text-right px-2 py-0.5 rounded bg-slate-950 border border-slate-700 text-amber-300 font-bold focus:border-amber-400 focus:outline-none"
                    />
                  {:else}
                    <span class="text-amber-300 font-bold">{m.forecast || "—"}</span>
                  {/if}
                </div>

                <!-- Actual -->
                <div class="flex items-center justify-between">
                  <span class="text-slate-400 font-bold">{$language === 'en' ? "Actual:" : "Aktual:"}</span>
                  {#if isEditingThis}
                    <input
                      type="text"
                      bind:value={m.actual}
                      on:change={evaluateArbitrage}
                      class="w-20 text-right px-2 py-0.5 rounded bg-slate-950 border border-amber-500/60 text-white font-extrabold focus:border-amber-400 focus:outline-none"
                    />
                  {:else}
                    <span class="text-white font-extrabold px-1.5 py-0.5 rounded bg-slate-950/80 border border-slate-800">{m.actual || "—"}</span>
                  {/if}
                </div>
              </div>
            </div>

            <div class="mt-3 pt-2.5 border-t border-slate-800/80 text-[10px]">
              {#if evalM}
                <div class="flex items-center justify-between font-mono">
                  <span class="text-slate-500">{$language === 'en' ? "Signal:" : "Sinyal:"}</span>
                  <span class="font-bold {evalM.individual_bias === 'HAWKISH_USD' ? 'text-rose-400' : (evalM.individual_bias === 'DOVISH_USD' ? 'text-emerald-400' : 'text-slate-400')}">
                    {formatCleanSignal(evalM.individual_bias)}
                  </span>
                </div>
              {:else}
                <span class="text-slate-500 font-mono text-[9px]">{$language === 'en' ? "Awaiting calculation..." : "Menunggu kalkulasi..."}</span>
              {/if}
            </div>
          </div>
        {/each}
      </div>

      <!-- Verdict Banner & Playbook -->
      {#if arbitrageResult}
        <div class="pt-6 space-y-5">
          <!-- Divergence Alert Callout -->
          {#if arbitrageResult.headline_trap_risk === 'HIGH'}
            <div class="p-4 rounded-2xl bg-gradient-to-r from-rose-950/40 via-slate-900 to-slate-900 border border-rose-500/50 flex items-start gap-3 shadow-lg">
              <WarningCircle size={22} class="text-rose-400 shrink-0 mt-0.5" />
              <div>
                <div class="text-xs font-mono font-bold text-rose-300 uppercase tracking-wider mb-1">
                  {$language === 'en' ? "HIGH LIQUIDITY TRAP ALERT (RELEASE DIVERGENCE)" : "PERINGATAN JEBAKAN LIKUIDITAS TINGGI (DIVERGENSI RILIS)"}
                </div>
                <p class="text-xs text-rose-100/90 leading-relaxed">
                  {arbitrageResult.trap_warning_detail || ($language === 'en' ? "Divergence detected between headline and core prints. Do not chase initial minute-0 spike!" : "Divergensi terdeteksi antara headline dan inflasi inti. Jangan mengejar spike awal menit ke-0!")}
                </p>
              </div>
            </div>
          {/if}

          <!-- Verdict Cards Grid - Stockbit Sharp Borderless Style -->
          <div class="grid grid-cols-1 lg:grid-cols-3 gap-5">
            <div class="bg-slate-900/80 rounded-2xl p-5 flex flex-col justify-between shadow-md">
              <div>
                <span class="text-[10px] font-mono text-slate-500 uppercase">{$language === 'en' ? "Composite Bias Ratio" : "Composite Bias Rasio"}</span>
                <div class="text-xl font-extrabold text-white font-outfit mt-1">
                  {arbitrageResult.composite_ratio}
                </div>
                <p class="text-xs text-slate-400 mt-2 leading-relaxed">
                  {arbitrageResult.institutional_summary}
                </p>
              </div>
              <div class="mt-4 pt-3 border-t border-white/5 text-[11px] font-mono text-slate-400 flex items-center justify-between">
                <span>{$language === 'en' ? "Alignment:" : "Penyelarasan:"}</span>
                <span class="font-bold text-amber-300">{formatCleanSignal(arbitrageResult.alignment_type)}</span>
              </div>
            </div>

            <div class="bg-slate-900/80 rounded-2xl p-5 flex flex-col justify-between shadow-md">
              <div>
                <span class="text-[10px] font-mono text-slate-500 uppercase">{$language === 'en' ? "XAU Recommendation Verdict" : "Vonis Rekomendasi XAU"}</span>
                <div class="text-xl font-extrabold font-outfit mt-1 {arbitrageResult.xau_verdict.includes('BUY') ? 'text-emerald-400' : (arbitrageResult.xau_verdict.includes('SELL') ? 'text-rose-400' : 'text-amber-400')}">
                  {formatCleanSignal(arbitrageResult.xau_verdict)}
                </div>
                <div class="mt-2.5 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs font-mono font-bold">
                  <span>⚡ Target: {arbitrageResult.expected_pips}</span>
                </div>
              </div>
              <div class="mt-4 pt-3 border-t border-white/5 text-[11px] font-mono text-slate-400 flex items-center justify-between">
                <span>{$language === 'en' ? "Trap Risk:" : "Risiko Jebakan:"}</span>
                <span class="font-bold {arbitrageResult.headline_trap_risk === 'HIGH' ? 'text-rose-400' : 'text-emerald-400'}">{formatCleanSignal(arbitrageResult.headline_trap_risk)}</span>
              </div>
            </div>

            <div class="bg-slate-900/80 rounded-2xl p-5 flex flex-col justify-between shadow-md">
              <div>
                <span class="text-[10px] font-mono text-slate-500 uppercase">{$language === 'en' ? "Tactical Execution Guidance" : "Panduan Taktis Eksekusi"}</span>
                <p class="text-xs text-slate-200 mt-1.5 leading-relaxed font-medium">
                  {arbitrageResult.tactical_action}
                </p>
              </div>
              <div class="mt-4 pt-3 border-t border-white/5 text-[11px] font-mono text-slate-500 flex items-center justify-between">
                <span>{$language === 'en' ? "Execution: Disciplined M15 FVG" : "Eksekusi: Disiplin M15 FVG"}</span>
                <span class="text-amber-400 font-bold">{$language === 'en' ? "100% Non-Synthetic" : "100% Non-Rekayasa"}</span>
              </div>
            </div>
          </div>

          <!-- Live Catalyst News Feed (1-Grid Bloomberg Wire Stack + Show More Max 20) -->
          {#if catalystNews && catalystNews.length > 0}
            <div class="mt-4 pt-4 border-t border-slate-800/80">
              <div class="flex items-center justify-between mb-3 flex-wrap gap-2">
                <span class="text-xs font-bold text-slate-300 font-mono uppercase tracking-wider flex items-center gap-1.5">
                  <Lightning size={14} class="text-amber-400" />
                  {$language === 'en' ? `Catalyst Wire News: ${selectedCatalystId}` : `Kawat Berita Terkait Katalis ${selectedCatalystId}`}
                </span>
                <span class="text-[10px] text-slate-500 font-mono">
                  {catalystNews.length} {$language === 'en' ? 'Verified News' : 'Berita Terverifikasi'}
                </span>
              </div>

              <!-- Single Grid (1 Column) Bloomberg Wire Stack -->
              <div class="grid grid-cols-1 gap-2">
                {#each catalystNews.slice(0, showAllCatalystNews ? 20 : 4) as cn}
                  <a
                    href={cn.url || cn.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    class="p-3 rounded-xl bg-slate-950/60 border border-white/5 hover:border-amber-500/30 text-xs text-slate-300 hover:text-white transition-all flex items-start justify-between gap-3 group"
                  >
                    <div class="flex items-start gap-2.5 min-w-0">
                      <span class="w-1.5 h-1.5 rounded-full bg-amber-400 shrink-0 mt-1.5"></span>
                      <div class="min-w-0">
                        <span class="line-clamp-2 leading-snug group-hover:text-amber-200 transition-colors font-medium">{cn.title}</span>
                        {#if cn.source || cn.source_name || cn.published_at || cn.time_ago || cn.time}
                          <div class="flex items-center gap-2 mt-1 text-[10px] font-mono text-slate-500">
                            {#if cn.source_name || cn.source}<span>{cn.source_name || cn.source}</span>{/if}
                            {#if (cn.source_name || cn.source) && (cn.published_at || cn.time_ago || cn.time)}<span>•</span>{/if}
                            {#if cn.published_at || cn.time_ago || cn.time}<span>{cn.time_ago || cn.published_at || cn.time}</span>{/if}
                          </div>
                        {/if}
                      </div>
                    </div>
                    <ArrowUpRight size={13} class="text-slate-500 group-hover:text-amber-400 shrink-0 mt-0.5 transition-colors" />
                  </a>
                {/each}
              </div>

              {#if catalystNews.length > 4}
                <div class="mt-3 flex justify-center">
                  <button
                    type="button"
                    on:click={() => (showAllCatalystNews = !showAllCatalystNews)}
                    class="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-xl text-xs font-semibold bg-slate-900/80 hover:bg-slate-800 text-amber-300 hover:text-amber-200 border border-white/5 transition-all cursor-pointer shadow-sm"
                  >
                    <span>
                      {#if showAllCatalystNews}
                        {$language === 'en' ? 'Show Less' : 'Tampilkan Lebih Sedikit'}
                      {:else}
                        {$language === 'en' ? `Show More (${Math.min(catalystNews.length, 20)} News)` : `Lihat Selengkapnya (${Math.min(catalystNews.length, 20)} Berita)`}
                      {/if}
                    </span>
                    <CaretDown size={12} class="transition-transform duration-200 {showAllCatalystNews ? 'rotate-180' : ''}" />
                  </button>
                </div>
              {/if}
            </div>
          {/if}
        </div>
      {/if}
    </div>
  {/if}

  <!-- Tab 2: Kalender Ekonomi 2+ Tahun (Antislop Financial Wire Design - Borderless) -->
  {#if activeTab === 'calendar'}
    <div class="bg-gradient-to-b from-[#0B101B] via-[#0D1322] to-slate-950 rounded-2xl p-5 md:p-6 mb-8 shadow-xl relative overflow-hidden">
      <!-- Header & Toolbar -->
      <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-5 border-b border-white/5 mb-5">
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

        <div class="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            on:click={() => (onlyHighImpactXau = !onlyHighImpactXau)}
            class="px-3 py-1.5 rounded-xl text-xs font-semibold transition-all border flex items-center gap-1.5 cursor-pointer {onlyHighImpactXau ? 'bg-amber-500 text-slate-950 border-amber-400 font-bold shadow-md shadow-amber-500/20' : 'bg-slate-900/80 border-white/5 text-slate-300 hover:text-white'}"
          >
            <span>⭐ {$language === 'en' ? "High-Impact & Arbitrage Data" : "Dampak Tinggi & Arbitrase Data"}</span>
          </button>

          <button
            type="button"
            on:click={refreshCalendarOnly}
            disabled={calendarLoading}
            class="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-900/80 hover:bg-slate-800 text-slate-300 hover:text-white text-xs font-semibold border border-white/5 transition-all cursor-pointer shadow-sm disabled:opacity-50"
          >
            <ArrowsClockwise size={13} class={calendarLoading ? 'animate-spin text-amber-400' : 'text-slate-400'} />
            <span>{calendarLoading ? "Menyinkronkan..." : "Sinkronkan Kalender TV"}</span>
          </button>
        </div>
      </div>

      <!-- Segmented Controls / Filters -->
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
        <div class="flex items-center gap-1 p-1 bg-slate-950/80 border border-slate-800 rounded-xl text-xs">
          <button
            type="button"
            on:click={() => (calendarTimeRange = 'all')}
            class="px-3 py-1 rounded-lg text-xs font-medium transition-all {calendarTimeRange === 'all' ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30' : 'text-slate-400 hover:text-white'}"
          >
            {$t("macro.calendar.allReleases")}
          </button>
          <button
            type="button"
            on:click={() => (calendarTimeRange = 'upcoming')}
            class="px-3 py-1 rounded-lg text-xs font-medium transition-all {calendarTimeRange === 'upcoming' ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30' : 'text-slate-400 hover:text-white'}"
          >
            {$t("macro.calendar.upcoming")}
          </button>
          <button
            type="button"
            on:click={() => (calendarTimeRange = 'today')}
            class="px-3 py-1 rounded-lg text-xs font-medium transition-all {calendarTimeRange === 'today' ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30' : 'text-slate-400 hover:text-white'}"
          >
            {$t("macro.calendar.today")}
          </button>
          <button
            type="button"
            on:click={() => (calendarTimeRange = 'week')}
            class="px-3 py-1 rounded-lg text-xs font-medium transition-all {calendarTimeRange === 'week' ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30' : 'text-slate-400 hover:text-white'}"
          >
            {$t("macro.calendar.thisWeek")}
          </button>
        </div>

        <!-- Impact & Search Filters -->
        <div class="flex items-center gap-2 flex-wrap text-xs">
          <div class="flex items-center gap-1 p-1 bg-slate-950/80 border border-slate-800 rounded-xl">
            <button
              type="button"
              on:click={() => (selectedImpactFilter = null)}
              class="px-2.5 py-1 rounded-lg text-xs font-medium transition-all {selectedImpactFilter === null ? 'bg-slate-800 text-white font-bold' : 'text-slate-400 hover:text-white'}"
            >
              Semua Dampak
            </button>
            <button
              type="button"
              on:click={() => (selectedImpactFilter = 3)}
              class="px-2.5 py-1 rounded-lg text-xs font-medium transition-all {selectedImpactFilter === 3 ? 'bg-rose-500/20 text-rose-300 font-bold border border-rose-500/40' : 'text-slate-400 hover:text-white'}"
            >
              ⭐ Tinggi
            </button>
            <button
              type="button"
              on:click={() => (selectedImpactFilter = 2)}
              class="px-2.5 py-1 rounded-lg text-xs font-medium transition-all {selectedImpactFilter === 2 ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/40' : 'text-slate-400 hover:text-white'}"
            >
              Sedang
            </button>
          </div>

          <!-- Currency Selector -->
          <div class="flex items-center gap-1 p-1 bg-slate-950/80 border border-slate-800 rounded-xl font-mono text-xs">
            {#each ["ALL", "USD", "EUR", "GBP"] as cCode}
              <button
                type="button"
                on:click={() => (selectedCurrencyFilter = cCode)}
                class="px-2 py-0.5 rounded-lg text-[11px] font-bold transition-all {selectedCurrencyFilter === cCode ? 'bg-amber-500/20 text-amber-300 border border-amber-500/30' : 'text-slate-400 hover:text-white'}"
              >
                {cCode}
              </button>
            {/each}
          </div>

          <!-- Quick Search -->
          <div class="relative">
            <input
              type="text"
              bind:value={calendarSearchQuery}
              placeholder="Cari rilis..."
              class="w-32 sm:w-40 px-2.5 py-1.5 pl-7 rounded-xl bg-slate-950 border border-slate-800 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-amber-400 font-inter"
            />
            <MagnifyingGlass size={13} class="absolute left-2.5 top-2.5 text-slate-500" />
          </div>
        </div>
      </div>

      <!-- Calendar Events Groups -->
      {#if calendarLoading}
        <div class="py-16 text-center text-xs flex flex-col items-center justify-center space-y-2">
          <ArrowsClockwise size={20} class="animate-spin text-amber-400" />
          <span class="font-medium text-slate-400">{$language === 'en' ? "Loading economic calendar from TradingView..." : "Memuat data kalender ekonomi dari TradingView..."}</span>
        </div>
      {:else if groupedCalendarEvents.length === 0}
        <div class="py-16 text-center text-xs flex flex-col items-center justify-center space-y-3">
          <div class="w-12 h-12 rounded-2xl bg-slate-900 border border-slate-800 flex items-center justify-center text-slate-500">
            <CalendarBlank size={24} />
          </div>
          <div>
            <div class="font-bold text-white mb-1">
              {$language === 'en' ? "No Release Events Match the Filters" : "Tidak Ada Data Rilis yang Cocok dengan Filter"}
            </div>
            <p class="text-slate-500 max-w-sm text-[11px] leading-relaxed">
              {$language === 'en'
                ? "No scheduled events for the selected period or search query. Try selecting All Releases or reset the filter."
                : "Tidak terdapat agenda rilis untuk periode waktu atau kata kunci yang dipilih. Silakan pilih Semua Rilis atau reset filter."}
            </p>
          </div>
          <button
            type="button"
            on:click={() => { calendarTimeRange = 'all'; onlyHighImpactXau = false; selectedImpactFilter = null; selectedCurrencyFilter = 'ALL'; calendarSearchQuery = ''; }}
            class="px-3.5 py-1.5 rounded-xl bg-slate-900 border border-slate-700 text-amber-300 hover:text-white text-xs font-semibold cursor-pointer"
          >
            Reset Filter
          </button>
        </div>
      {:else}
        <div class="space-y-6">
          {#each groupedCalendarEvents as group}
            <div class="border border-slate-800/80 rounded-2xl overflow-hidden bg-slate-950/40">
              <div class="px-4 py-2.5 bg-slate-900/80 border-b border-slate-800/80 flex items-center justify-between">
                <div class="flex items-center gap-2">
                  <CalendarBlank size={14} class="text-amber-400" />
                  <span class="font-outfit font-bold text-xs md:text-sm text-white">{group.displayDate}</span>
                  {#if group.isToday}
                    <span class="text-[9px] font-mono font-extrabold px-2 py-0.2 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 uppercase">
                      Hari Ini
                    </span>
                  {:else if group.isTomorrow}
                    <span class="text-[9px] font-mono font-extrabold px-2 py-0.2 rounded-full bg-blue-500/20 text-blue-300 border border-blue-500/30 uppercase">
                      Besok
                    </span>
                  {/if}
                </div>
                <span class="text-[10px] text-slate-500 font-mono">{group.events.length} Peristiwa</span>
              </div>

              <div class="overflow-x-auto no-scrollbar">
                <table class="w-full text-left text-xs font-inter border-collapse">
                  <thead>
                    <tr class="text-[10px] font-mono text-slate-500 border-b border-slate-800/60 uppercase">
                      <th class="py-2 px-4 w-20">Waktu</th>
                      <th class="py-2 px-3 w-16">Negara</th>
                      <th class="py-2 px-3 w-16">Dampak</th>
                      <th class="py-2 px-4">Nama Peristiwa Rilis</th>
                      <th class="py-2 px-3 text-right w-24">{$t("macro.calendar.prev")}</th>
                      <th class="py-2 px-3 text-right w-24">{$t("macro.calendar.forecast")}</th>
                      <th class="py-2 px-4 text-right w-28">{$t("macro.calendar.actual")}</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-slate-800/40 font-mono text-xs">
                    {#each group.events as ev}
                      {@const isTier1 = isTier1ArbitrageEvent(ev.title)}
                      <tr class="hover:bg-slate-900/60 transition-colors {isTier1 ? 'bg-amber-500/[0.03]' : ''}">
                        <td class="py-3 px-4 text-slate-400 text-[11px] whitespace-nowrap">
                          {ev.time || "Sepanjang Hari"}
                        </td>
                        <td class="py-3 px-3 whitespace-nowrap">
                          <span class="px-2 py-0.5 rounded bg-slate-900 border border-slate-800 font-bold text-slate-300 text-[10px]">
                            {ev.country || "US"}
                          </span>
                        </td>
                        <td class="py-3 px-3 whitespace-nowrap">
                          {#if ev.impact === 3}
                            <span class="px-2 py-0.5 rounded bg-rose-500/15 text-rose-300 border border-rose-500/30 text-[9px] font-bold">
                              {$language === 'en' ? 'HIGH' : 'TINGGI'}
                            </span>
                          {:else if ev.impact === 2}
                            <span class="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30 text-[9px] font-bold">
                              {$language === 'en' ? 'MED' : 'SEDANG'}
                            </span>
                          {:else}
                            <span class="px-2 py-0.5 rounded bg-slate-800 text-slate-400 text-[9px] font-bold">
                              {$language === 'en' ? 'LOW' : 'RENDAH'}
                            </span>
                          {/if}
                        </td>
                        <td class="py-3 px-4 font-inter text-slate-200">
                          <div class="flex items-center gap-2">
                            <span class="font-medium {isTier1 ? 'text-amber-200 font-semibold' : ''}">{ev.title || ev.event}</span>
                            {#if isTier1}
                              <span class="text-[9px] font-mono px-1.5 py-0.2 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30 font-bold shrink-0">
                                {$language === 'en' ? 'DATA ARBITRAGE' : 'ARBITRASE DATA'}
                              </span>
                            {/if}
                          </div>
                        </td>
                        <td class="py-3 px-3 text-right text-slate-400 text-[11px] whitespace-nowrap">
                          {ev.previous || "—"}
                        </td>
                        <td class="py-3 px-3 text-right text-slate-300 font-semibold text-[11px] whitespace-nowrap">
                          {ev.forecast || "—"}
                        </td>
                        <td class="py-3 px-4 text-right font-bold text-[11px] whitespace-nowrap">
                          {#if !ev.actual || ev.actual === '—' || ev.actual === '-' || ev.actual === ''}
                            <span class="text-slate-600 font-mono">—</span>
                          {:else}
                            <span class="{ev.impact === 3 ? 'text-amber-300' : 'text-emerald-400'}">{ev.actual}</span>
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

  <!-- Tab 3: Expert AI Agent Council Desks (Stockbit Sharp Borderless) -->
  {#if activeTab === 'council'}
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mb-8">
      {#each specialistDesks as desk}
        <div class="bg-slate-900/60 rounded-2xl p-5 flex flex-col justify-between transition-all shadow-md">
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
                  {formatCleanSignal(desk.bias)}
                </span>
              {/if}
            </div>
            <div class="text-[11px] text-purple-400 font-medium mb-3">{desk.title}</div>
            {#if !desk.thesis || desk.bias === 'PROCESSING'}
              <div class="py-5 px-3 flex flex-col items-center justify-center text-center space-y-1.5 rounded-xl bg-slate-950/40 border border-white/5 my-2">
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
            <div class="pt-3 border-t border-white/5 flex items-center justify-between text-[11px] font-mono text-slate-500">
              <span>{$t("macro.council.conviction")}: <span class="text-slate-400">—</span></span>
              <span>{$t("macro.council.impactPips")}: <span class="text-slate-400">—</span></span>
            </div>
          {:else}
            <div class="pt-3 border-t border-white/5 flex items-center justify-between text-[11px] font-mono text-slate-400">
              <span>{$t("macro.council.conviction")}: <strong class="text-white">{desk.conviction}%</strong></span>
              <span>{$t("macro.council.impactPips")}: <strong class="{desk.pips && desk.pips.startsWith('-') ? 'text-rose-400' : 'text-emerald-400'}">{desk.pips}</strong></span>
            </div>
          {/if}
        </div>
      {/each}
    </div>

    <!-- AI Expert Specialists Consensus & Synthesis Summary Component -->
    <ExpertAgentSummary
      {specialistDesks}
      {expertSynthesisSummary}
      {autoVerdict}
      {selectedCatalystId}
      {arbitrageResult}
    />
  {/if}
</div>
