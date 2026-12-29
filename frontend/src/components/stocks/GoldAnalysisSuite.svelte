<script lang="ts">
  import { onMount } from 'svelte';
  import { t, language } from '../../lib/i18n';
  import GlobalLayoutDrawer from '../layout/GlobalLayoutDrawer.svelte';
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
  import { formatCleanLabel } from '../../lib/utils/format';
  import { resolveApiUrl } from '../../services/apiClient';
  import ExpertAgentSummary from './ExpertAgentSummary.svelte';
  import CyberneticConvictionGauge from '../common/CyberneticConvictionGauge.svelte';
  import CrossAssetImpactMatrix from './CrossAssetImpactMatrix.svelte';

  function formatCleanSignal(sig: string | null | undefined): string {
    return formatCleanLabel(sig);
  }

  let activeTab: 'arbitrage' | 'council' | 'calendar' = 'arbitrage';
  let isRefreshing = false;
  let goldIntel: any = null;

  // Arbitrase 4 News State (XAU/USD High-Impact Releases: PPI, CPI, NFP, FOMC)
  let arbitrageCatalysts: any[] = [];
  let selectedCatalystId: string = "PPI";
  let activeArbitrageTemplate: any = null;
  let editableMetrics: any[] = [];
  let originalScrapedMetrics: any[] = [];
  let isEditingSimulation = false;
  let arbitrageResult: any = null;
  let isArbitrageLoading = false;
  let arbitrageError: string | null = null;
  let lastEvaluatedLang = $language;
  let catalystNews: any[] = [];
  let isCatalystNewsLoading = false;
  let showAllCatalystNews = false;

  function startSimulationEdit() {
    isEditingSimulation = true;
  }

  async function saveSimulationEdit() {
    isEditingSimulation = false;
    editableMetrics = editableMetrics.map((m: any) => ({ ...m }));
    await evaluateArbitrage(true);
  }

  async function resetSimulationToScraped() {
    if (originalScrapedMetrics.length > 0) {
      editableMetrics = originalScrapedMetrics.map((m: any) => ({ ...m }));
      isEditingSimulation = false;
      await evaluateArbitrage(false);
    }
  }

  // Automated AI Decision State (honest pre-fetch defaults until API responds)
  let autoVerdict = {
    headline: "",
    newsSource: "",
    scrapedAgo: "",
    bullishCount: 0,
    bearishCount: 0,
    neutralCount: 0,
    recommendation: "",
    pipsEstimate: "",
    tradingAction: "",
    tradingActionDesc: "",
    tacticalPlaybook: "",
    latestNewsTitle: ""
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
    { id: 1, name: "Dean Vance", title: "50-Yr Macro Dean", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 2, name: "Macro Interest Rates Analyst", title: "US Yields & Dollar Specialist", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 3, name: "Global Geopolitics Analyst", title: "Regional Risk & Conflict Specialist", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 4, name: "Risk Management Analyst", title: "Market Traps & Liquidity Manager", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 5, name: "Central Bank Reserves Analyst", title: "Official Sector Gold De-dollarization", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 6, name: "SMC & Order Flow Analyst", title: "Institutional Order Blocks & Imbalances", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 7, name: "Market Volatility Analyst", title: "Options Surface & Standard Deviation", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 8, name: "Commodity & Inflation Analyst", title: "Physical Energy & Real Inflation", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 9, name: "Institutional Flows Analyst", title: "CFTC Commitments of Traders Specialist", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 10, name: "Global Liquidity Analyst", title: "Central Bank Balance Sheets & M2", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 11, name: "Retail Sentiment Analyst", title: "Crowd Psychology & Contrarian Fade", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 12, name: "News Catalyst Analyst", title: "Cross-News Sequence & Lag Specialist", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 13, name: "Chief Investment Strategist", title: "Asset Allocation & Cross-Asset Rebalance", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 14, name: "Warren Buffett", title: "Value & Economic Moat Specialist", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 15, name: "Jerome Powell", title: "Fed Interest Rate & Monetary Stance", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" }
  ];

  const defaultIdDesks = [
    { id: 1, name: "Dean Vance", title: "Kepala Analis Makro 50 Tahun", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 2, name: "Analis Suku Bunga Makro", title: "Spesialis Imbal Hasil & Dolar AS", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 3, name: "Analis Geopolitik Global", title: "Analis Risiko Kawasan & Perang", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 4, name: "Analis Manajemen Risiko", title: "Analis Jebakan Pasar & Likuiditas", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 5, name: "Analis Cadangan Bank Sentral", title: "Analis Devisa Emas Bank Sentral", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 6, name: "Analis Teknis & Smart Money", title: "Analis Order Block & FVG", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 7, name: "Analis Volatilitas Pasar", title: "Analis Opsi & Deviasi Standar", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 8, name: "Analis Komoditas & Inflasi", title: "Analis Pasokan Energi & Minyak", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 9, name: "Analis Arus Dana Institusi", title: "Analis Komitmen Pedagang COT", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 10, name: "Analis Likuiditas Global", title: "Analis Pasokan Uang M2 Dunia", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 11, name: "Analis Sentimen Pasar Ritel", title: "Analis Kontrarian Posisi Ritel", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 12, name: "Analis Rantai Katalis Berita", title: "Pelacak Dampak Berita Berantai", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 13, name: "Kepala Strategi Investasi", title: "Pengarah Alokasi Portofolio", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 14, name: "Warren Buffett", title: "Tokoh Investasi Nilai Intrinsik", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" },
    { id: 15, name: "Jerome Powell", title: "Pejabat Reaksi Kebijakan The Fed", bias: "PROCESSING", conviction: 0, pips: "-", thesis: "" }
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

  // Council HUD & Impact Matrix Reactive Computations
  $: activeSpecialistCount = specialistDesks.filter(d => d.thesis && d.bias !== 'PROCESSING').length;

  $: councilConvictionScore = (() => {
    const activeDesks = specialistDesks.filter(d => d.conviction && d.conviction > 0);
    if (activeDesks.length > 0) {
      const sum = activeDesks.reduce((acc, d) => acc + (d.conviction || 0), 0);
      return Math.round(sum / activeDesks.length);
    }
    return 0;
  })();

  $: councilVerdictLabel = arbitrageResult?.xau_verdict || autoVerdict.recommendation || ($language === 'en' ? "Awaiting Data" : "Menunggu Data");

  $: councilBias = (() => {
    const v = (councilVerdictLabel || "").toUpperCase();
    if (v.includes("BUY")) return "BULLISH";
    if (v.includes("SELL")) return "BEARISH";
    if (v.includes("TRAP")) return "TRAP";
    return "NEUTRAL";
  })();

  $: councilTargetPips = arbitrageResult?.expected_pips || autoVerdict.pipsEstimate || "-";

  $: councilSellCount = (() => {
    const active = specialistDesks.filter(d => d.thesis && d.bias !== 'PROCESSING');
    if (active.length > 0) {
      return active.filter(d => (d.bias || '').toUpperCase().includes('BEAR') || (d.bias || '').toUpperCase().includes('SELL')).length;
    }
    return autoVerdict.bearishCount || 0;
  })();

  $: councilNeutralCount = (() => {
    const active = specialistDesks.filter(d => d.thesis && d.bias !== 'PROCESSING');
    if (active.length > 0) {
      return active.filter(d => {
        const b = (d.bias || '').toUpperCase();
        return !b.includes('BEAR') && !b.includes('SELL') && !b.includes('BULL') && !b.includes('BUY');
      }).length;
    }
    return autoVerdict.neutralCount || 0;
  })();

  $: councilBuyCount = (() => {
    const active = specialistDesks.filter(d => d.thesis && d.bias !== 'PROCESSING');
    if (active.length > 0) {
      return active.filter(d => (d.bias || '').toUpperCase().includes('BULL') || (d.bias || '').toUpperCase().includes('BUY')).length;
    }
    return autoVerdict.bullishCount || 0;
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

  async function loadGoldIntel() {
    try {
      const res = await fetch(resolveApiUrl("/api/v1/xau"));
      if (res.ok) {
        goldIntel = await res.json();
      }
    } catch (e) {
      console.warn("Could not load XAU live intelligence:", e);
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
      isEditingSimulation = false;
      evaluateArbitrage();
      loadCatalystNews(id);
    }
  }

  async function evaluateArbitrage(isSimulation: boolean = false) {
    if (!editableMetrics || editableMetrics.length !== 4) return;
    isArbitrageLoading = true;
    arbitrageError = null;
    lastEvaluatedLang = $language;
    try {
      const res = await fetch(resolveApiUrl("/api/v1/xau/arbitrage-data/evaluate"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          catalyst_id: selectedCatalystId,
          lang: $language,
          is_simulation: isSimulation === true,
          metrics: editableMetrics,
        }),
      });
      if (res.ok) {
        arbitrageResult = await res.json();
        if (arbitrageResult && Array.isArray(arbitrageResult.council_specialists) && arbitrageResult.council_specialists.length > 0) {
          dynamicDesksFromAI = arbitrageResult.council_specialists;
        }
      } else {
        arbitrageError = $language === 'en'
          ? `Evaluation returned status ${res.status}.`
          : `Evaluasi gagal dengan status ${res.status}.`;
      }
    } catch (e) {
      console.warn("Arbitrage evaluation error:", e);
      arbitrageError = $language === 'en'
        ? "Unable to reach evaluation service. Check backend status and retry."
        : "Gagal terhubung ke layanan evaluasi. Periksa status backend lalu coba lagi.";
    } finally {
      isArbitrageLoading = false;
    }
  }

  async function loadData() {
    isRefreshing = true;
    try {
      // 0. Fetch Live XAU Intel, Arbitrage Templates & Live Catalyst News
      await Promise.allSettled([
        loadGoldIntel(),
        loadArbitrageTemplates(),
        loadCatalystNews(selectedCatalystId),
      ]);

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
          const playbookVal = dec.tactical_playbook || dec.tactical_guidance;
          if (playbookVal) {
            autoVerdict.tacticalPlaybook = typeof playbookVal === 'object'
              ? (playbookVal[$language] || playbookVal.id)
              : playbookVal;
          }
          const bVotes = dec.consensus?.bullish_count ?? dec.bullish_votes;
          const sVotes = dec.consensus?.bearish_count ?? dec.bearish_votes;
          const nVotes = dec.consensus?.neutral_count ?? dec.neutral_votes;
          if (bVotes !== undefined) autoVerdict.bullishCount = bVotes;
          if (sVotes !== undefined) autoVerdict.bearishCount = sVotes;
          if (nVotes !== undefined) autoVerdict.neutralCount = nVotes;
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
    }
  }

  $: if (arbitrageResult && $language !== lastEvaluatedLang) {
    evaluateArbitrage();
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

<div class="w-full text-white font-inter overflow-x-hidden">
  <!-- Gold Analysis Header Title -->
  <div class="flex items-start sm:items-center justify-between gap-3 mb-5 sm:mb-6">
    <div class="min-w-0">
      <div class="flex items-center gap-2 sm:gap-2.5 flex-wrap">
        <h2 class="section-title-dashboard flex items-center gap-2">
          <Sparkle size={20} weight="fill" class="text-amber-400 shrink-0" />
          <span>{$t("macro.xau_analysis.title")}</span>
        </h2>
        <span class="px-2.5 py-0.5 text-[10px] md:text-[11px] font-extrabold rounded bg-amber-500/15 text-amber-300 font-mono tracking-wider shadow-sm">
          {$language === 'en' ? 'DATA ARBITRAGE ENGINE' : 'MESIN ARBITRASE DATA'}
        </span>
      </div>
    </div>

    <div class="flex items-center gap-2 text-xs shrink-0">
      <GlobalLayoutDrawer showAssetColumns={true} showNewsColumns={false} />
      <button
        type="button"
        on:click={loadData}
        disabled={isRefreshing}
        title={$language === 'en' ? "Refresh Data" : "Segarkan Data"}
        aria-label={$language === 'en' ? "Refresh Data" : "Segarkan Data"}
        class="w-8 h-8 rounded flex items-center justify-center bg-slate-900/90 text-slate-300 hover:text-white hover:bg-slate-800 border border-white/10 transition-all cursor-pointer disabled:opacity-50"
      >
        <ArrowsClockwise size={15} aria-hidden="true" class={isRefreshing ? "animate-spin text-amber-400" : ""} />
      </button>
    </div>
  </div>

  <!-- Live Spot XAU/USD, DXY & US 10Y Multi-Horizon Telemetry Strip (1D / 1Q / 1Y) -->
  <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-6">
    <div class="rounded-xl bg-[#0B101B] border border-white/5 px-5 py-4 flex items-center justify-between gap-3">
      <div>
        <span class="text-xs font-mono uppercase tracking-[0.04em] text-slate-400 block">{$language === 'en' ? 'Spot Gold · XAU/USD' : 'Emas Spot · XAU/USD'}</span>
        <div class="text-lg sm:text-xl font-bold text-white mt-1">
          {goldIntel?.price_usd ? `$${Number(goldIntel.price_usd).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : "-"}
        </div>
      </div>
      <div class="text-right font-mono text-xs space-y-1">
        <div class={goldIntel?.change_24h_pct >= 0 ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}>
          1D: {goldIntel?.change_24h_pct != null ? `${goldIntel.change_24h_pct >= 0 ? '+' : ''}${Number(goldIntel.change_24h_pct).toFixed(2)}%` : "-"}
        </div>
        <div class="text-slate-400">
          1Q: {goldIntel?.historical_trends?.xau?.pct_1q != null ? `${goldIntel.historical_trends.xau.pct_1q >= 0 ? '+' : ''}${goldIntel.historical_trends.xau.pct_1q}%` : "-"} · 1Y: {goldIntel?.historical_trends?.xau?.pct_1y != null ? `${goldIntel.historical_trends.xau.pct_1y >= 0 ? '+' : ''}${goldIntel.historical_trends.xau.pct_1y}%` : "-"}
        </div>
      </div>
    </div>

    <div class="rounded-xl bg-[#0B101B] border border-white/5 px-5 py-4 flex items-center justify-between gap-3">
      <div>
        <span class="text-xs font-mono uppercase tracking-[0.04em] text-slate-400 block">{$language === 'en' ? 'Dollar Index · DXY' : 'Indeks Dolar · DXY'}</span>
        <div class="text-lg sm:text-xl font-bold text-white mt-1">
          {goldIntel?.macro_drivers?.dxy_dollar_index != null ? Number(goldIntel.macro_drivers.dxy_dollar_index).toFixed(2) : "-"}
        </div>
      </div>
      <div class="text-right font-mono text-xs space-y-1">
        <div class="text-slate-300 font-bold">
          1D: {goldIntel?.historical_trends?.dxy?.pct_1d != null ? `${goldIntel.historical_trends.dxy.pct_1d >= 0 ? '+' : ''}${goldIntel.historical_trends.dxy.pct_1d}%` : "-"}
        </div>
        <div class="text-slate-400">
          1Q: {goldIntel?.historical_trends?.dxy?.pct_1q != null ? `${goldIntel.historical_trends.dxy.pct_1q >= 0 ? '+' : ''}${goldIntel.historical_trends.dxy.pct_1q}%` : "-"} · 1Y: {goldIntel?.historical_trends?.dxy?.pct_1y != null ? `${goldIntel.historical_trends.dxy.pct_1y >= 0 ? '+' : ''}${goldIntel.historical_trends.dxy.pct_1y}%` : "-"}
        </div>
      </div>
    </div>

    <div class="rounded-xl bg-[#0B101B] border border-white/5 px-5 py-4 flex items-center justify-between gap-3 sm:col-span-2 lg:col-span-1">
      <div>
        <span class="text-xs font-mono uppercase tracking-[0.04em] text-slate-400 block">{$language === 'en' ? 'US 10Y Real Yield' : 'Yield Riil US 10Y'}</span>
        <div class="text-lg sm:text-xl font-bold text-white mt-1">
          {goldIntel?.macro_drivers?.us_10y_tips_real_yield_pct != null ? `${Number(goldIntel.macro_drivers.us_10y_tips_real_yield_pct).toFixed(2)}%` : "-"}
        </div>
      </div>
      <div class="text-right font-mono text-xs space-y-1">
        <div class="text-slate-300 font-bold">
          1D: {goldIntel?.historical_trends?.us10y?.pct_1d != null ? `${goldIntel.historical_trends.us10y.pct_1d >= 0 ? '+' : ''}${goldIntel.historical_trends.us10y.pct_1d}%` : "-"}
        </div>
        <div class="text-slate-400">
          1Q: {goldIntel?.historical_trends?.us10y?.pct_1q != null ? `${goldIntel.historical_trends.us10y.pct_1q >= 0 ? '+' : ''}${goldIntel.historical_trends.us10y.pct_1q}%` : "-"} · 1Y: {goldIntel?.historical_trends?.us10y?.pct_1y != null ? `${goldIntel.historical_trends.us10y.pct_1y >= 0 ? '+' : ''}${goldIntel.historical_trends.us10y.pct_1y}%` : "-"}
        </div>
      </div>
    </div>
  </div>

  <!-- Suite Tab Navigation (Mobile >= 44px Tap Targets) -->
  <div class="flex items-center gap-2 border-b border-white/5 mb-6 pb-3 text-sm font-semibold overflow-x-auto no-scrollbar">
    <button
      type="button"
      on:click={() => (activeTab = 'arbitrage')}
      class="px-4 min-h-[44px] sm:min-h-[40px] rounded-lg transition-all cursor-pointer shrink-0 flex items-center gap-2 {activeTab === 'arbitrage' ? 'bg-amber-500 text-slate-950 shadow-lg shadow-amber-500/20 font-bold' : 'bg-slate-900/60 text-slate-300 hover:text-white hover:bg-slate-800'}"
    >
      <Scales size={15} aria-hidden="true" />
      <span>{$language === 'en' ? 'Data Arbitrage' : 'Arbitrase Data'}</span>
      <span class="text-xs px-1.5 py-0.5 rounded font-bold {activeTab === 'arbitrage' ? 'bg-slate-950 text-amber-300' : 'bg-amber-500/20 text-amber-300'}">XAU</span>
    </button>

    <button
      type="button"
      on:click={() => (activeTab = 'council')}
      class="px-4 min-h-[44px] sm:min-h-[40px] rounded-lg transition-all cursor-pointer shrink-0 flex items-center gap-2 {activeTab === 'council' ? 'bg-amber-500 text-slate-950 shadow-lg shadow-amber-500/20 font-bold' : 'bg-slate-900/60 text-slate-400 hover:text-white hover:bg-slate-800'}"
    >
      <Buildings size={15} aria-hidden="true" />
      <span>{$t("macro.council.tab") || "Expert AI Agent"}</span>
      <span class="text-xs px-1.5 py-0.5 rounded font-bold {activeTab === 'council' ? 'bg-slate-950 text-amber-300' : 'bg-amber-500/20 text-amber-300'}">{selectedCatalystId}</span>
    </button>

    <button
      type="button"
      on:click={() => (activeTab = 'calendar')}
      class="px-4 min-h-[44px] sm:min-h-[40px] rounded-lg transition-all cursor-pointer shrink-0 flex items-center gap-2 {activeTab === 'calendar' ? 'bg-[#E1242E] text-white shadow-lg shadow-[#E1242E]/20' : 'bg-slate-900/60 text-slate-400 hover:text-white hover:bg-slate-800'}"
    >
      <CalendarBlank size={15} aria-hidden="true" />
      <span>{$t("macro.calendar.tab")}</span>
    </button>
  </div>

  <!-- Tab 0: Mesin Arbitrase Data Rilis Simultan (High-Impact PPI, CPI, NFP, FOMC) -->
  {#if activeTab === 'arbitrage'}
    <div class="bg-gradient-to-br from-[#0B101B] via-[#0D1322] to-slate-950 rounded-xl p-5 sm:p-6 shadow-2xl relative overflow-hidden mb-8 border border-white/5">
      <div class="absolute -top-24 -right-24 w-80 h-80 bg-amber-500/10 rounded-full blur-3xl pointer-events-none"></div>

      <!-- Header & Catalyst Selector -->
      <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4 sm:gap-5 pb-5 sm:pb-6 border-b border-white/5">
        <div>
          <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-amber-500/10 text-amber-300 text-xs font-semibold tracking-wide uppercase mb-2">
            <Scales size={14} aria-hidden="true" class="text-amber-400" />
            <span>{$language === 'en' ? 'Data Arbitrage' : 'Arbitrase Data'}</span>
          </div>
          <h2 class="section-title-dashboard">
            {activeArbitrageTemplate ? activeArbitrageTemplate.catalyst_name : ($language === 'en' ? "Release Arbitrage" : "Arbitrase Rilis Data")}
          </h2>
        </div>

        <!-- Catalyst Pills & Single What-If Simulation Control -->
        <div class="flex items-center gap-2 sm:gap-2.5 flex-wrap">
          <div class="flex items-center gap-1.5 p-1 rounded bg-slate-950/80 border border-white/5 overflow-x-auto no-scrollbar">
            {#each (arbitrageCatalysts.length > 0 ? arbitrageCatalysts : [{ catalyst_id: "PPI" }, { catalyst_id: "CPI" }, { catalyst_id: "NFP" }, { catalyst_id: "FOMC" }]) as cat}
              <button
                type="button"
                on:click={() => selectCatalyst(cat.catalyst_id)}
                class="px-3.5 min-h-[44px] sm:min-h-[34px] rounded text-xs font-bold transition-all cursor-pointer flex items-center gap-1.5 {selectedCatalystId === cat.catalyst_id ? 'bg-amber-500 text-slate-950 shadow-md shadow-amber-500/30 font-extrabold' : 'text-slate-400 hover:text-white hover:bg-slate-900'}"
              >
                <span>{cat.catalyst_id}</span>
              </button>
            {/each}
          </div>

          {#if !isEditingSimulation}
            <button
              type="button"
              on:click={startSimulationEdit}
              title={$language === 'en' ? `Edit Actual values for ${selectedCatalystId} what-if simulation` : `Edit nilai Aktual ${selectedCatalystId} untuk simulasi apa-jika`}
              aria-label={$language === 'en' ? `Edit Actual values for ${selectedCatalystId}` : `Edit nilai Aktual ${selectedCatalystId}`}
              class="w-11 h-11 sm:w-9 sm:h-9 rounded text-slate-300 hover:text-white bg-slate-900/80 hover:bg-slate-800 border border-white/10 hover:border-amber-400/50 transition-all flex items-center justify-center cursor-pointer shadow-sm focus-visible:ring-2 focus-visible:ring-amber-400"
            >
              <PencilSimple size={15} weight="bold" aria-hidden="true" />
            </button>
          {:else}
            <div class="flex items-center gap-2">
              <button
                type="button"
                on:click={resetSimulationToScraped}
                disabled={isArbitrageLoading}
                title={$language === 'en' ? "Reset Actual values to scraped data" : "Reset nilai Aktual ke data scraper asli"}
                aria-label={$language === 'en' ? "Reset Actual values to scraped data" : "Reset nilai Aktual ke data scraper asli"}
                class="w-11 h-11 sm:w-9 sm:h-9 rounded text-slate-300 hover:text-white bg-slate-900/80 hover:bg-slate-800 border border-white/10 transition-all flex items-center justify-center cursor-pointer disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-amber-400"
              >
                <ArrowCounterClockwise size={15} aria-hidden="true" />
              </button>
              <button
                type="button"
                on:click={saveSimulationEdit}
                disabled={isArbitrageLoading}
                title={$language === 'en' ? "Save & recalculate scenario verdict" : "Simpan & hitung ulang hasil skenario"}
                aria-label={$language === 'en' ? "Save simulation & recalculate" : "Simpan simulasi"}
                class="px-4 min-h-[44px] sm:min-h-[36px] rounded bg-amber-500 hover:bg-amber-400 text-slate-950 font-extrabold text-xs transition-all flex items-center gap-1.5 cursor-pointer shadow-md shadow-amber-500/25 disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-white"
              >
                <Check size={14} weight="bold" aria-hidden="true" />
                <span>{$language === 'en' ? "Save" : "Simpan"}</span>
              </button>
            </div>
          {/if}
        </div>
      </div>

      <!-- Composite Metrics Grid (Single Global Pencil for What-If Actual Simulation, Read-Only Proyeksi AI) -->
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5 sm:gap-4 py-5 sm:py-6 border-b border-white/5">
        {#each editableMetrics as m, idx}
          {@const evalM = arbitrageResult && arbitrageResult.evaluated_metrics && arbitrageResult.evaluated_metrics[idx]}
          <div class="bg-slate-900/70 border {isEditingSimulation ? 'border-amber-500/70 shadow-lg shadow-amber-500/10' : 'border-transparent'} rounded p-4 flex flex-col justify-between hover:border-amber-500/40 transition-all relative group">
            <div>
              <div class="flex items-center justify-between gap-2 mb-2">
                <div class="flex items-center gap-1.5 flex-wrap">
                  <span class="text-[10px] font-mono px-2 py-0.5 rounded font-bold uppercase tracking-wider {m.category === 'core' ? 'bg-purple-500/15 text-purple-300 border border-purple-500/30' : 'bg-amber-500/15 text-amber-300 border border-amber-500/30'}">
                    {m.category || 'headline'}
                  </span>
                  {#if !isEditingSimulation}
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
              </div>

              <h4 class="text-xs font-bold text-white mb-3 line-clamp-1" title={m.name}>{m.name}</h4>

              <div class="space-y-2 text-xs font-mono">
                <!-- Previous -->
                <div class="flex items-center justify-between">
                  <span class="text-slate-400">{$language === 'en' ? "Previous:" : "Sebelumnya:"}</span>
                  <span class="text-slate-300 font-semibold">{m.previous || "-"}</span>
                </div>

                <!-- Forecast (Proyeksi AI - Always Read-Only) -->
                <div class="flex items-center justify-between">
                  <div class="flex items-center gap-1">
                    <span class="text-slate-400">{$language === 'en' ? "Forecast:" : "Proyeksi:"}</span>
                    <span class="text-[9px] px-1 py-0.2 rounded bg-blue-500/15 text-blue-300 border border-blue-500/30 font-bold" title={$language === 'en' ? "Read-only AI Projection & Calendar Consensus" : "Proyeksi AI & Konsensus Kalender (Terkunci)"}>AI</span>
                  </div>
                  <span class="text-amber-300 font-bold" title={isEditingSimulation ? ($language === 'en' ? "Read-only AI forecast" : "Proyeksi AI terkunci (tidak dapat diedit)") : ""}>{m.forecast || "-"}</span>
                </div>

                <!-- Actual (Editable in Simulation Mode or Scraped Live) -->
                <div class="flex items-center justify-between">
                  <span class="text-slate-400 font-bold">{$language === 'en' ? "Actual:" : "Aktual:"}</span>
                  {#if isEditingSimulation}
                    <input
                      type="text"
                      bind:value={m.actual}
                      on:keydown={(e) => { if (e.key === 'Enter') saveSimulationEdit(); }}
                      aria-label={`${m.name} actual`}
                      class="w-20 text-right px-2 py-0.5 rounded bg-slate-950 border border-amber-500/60 text-white font-extrabold focus:outline-none focus-visible:ring-2 focus-visible:ring-amber-400"
                    />
                  {:else}
                    <span class="text-white font-extrabold px-1.5 py-0.5 rounded bg-slate-950/80 border border-slate-800">{m.actual || "-"}</span>
                  {/if}
                </div>
              </div>
            </div>

            <div class="mt-3 pt-2.5 border-t border-slate-800/80 text-[10px]">
              {#if evalM}
                <div class="space-y-1 font-mono">
                  <div class="flex items-center justify-between">
                    <span class="text-slate-400">{$language === 'en' ? "Signal:" : "Sinyal:"}</span>
                    <span class="font-bold {evalM.individual_bias === 'HAWKISH_USD' ? 'text-rose-400' : (evalM.individual_bias === 'DOVISH_USD' ? 'text-emerald-400' : 'text-slate-400')}">
                      {formatCleanSignal(evalM.individual_bias)}
                    </span>
                  </div>
                  {#if evalM.delta_vs_previous || evalM.momentum_direction}
                    <div class="flex items-center justify-between text-[9px] text-slate-400">
                      <span>{$language === 'en' ? "vs Previous:" : "vs Sebelumnya:"}</span>
                      <span class="font-semibold text-slate-300">{evalM.delta_vs_previous || "-"} ({evalM.momentum_direction || "FLAT"})</span>
                    </div>
                  {/if}
                  {#if m.trend_1q_summary || evalM.trend_1q_summary}
                    <div class="text-[9px] text-slate-400 truncate" title={m.trend_1q_summary || evalM.trend_1q_summary}>
                      {m.trend_1q_summary || evalM.trend_1q_summary}
                    </div>
                  {/if}
                  {#if m.trend_1y_summary || evalM.trend_1y_summary}
                    <div class="text-[9px] text-slate-400 truncate" title={m.trend_1y_summary || evalM.trend_1y_summary}>
                      {m.trend_1y_summary || evalM.trend_1y_summary}
                    </div>
                  {/if}
                </div>
              {:else}
                <span class="text-slate-400 font-mono text-[9px]">{$language === 'en' ? "Awaiting calculation..." : "Menunggu kalkulasi..."}</span>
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
            <div class="p-4 rounded bg-gradient-to-r from-rose-950/40 via-slate-900 to-slate-900 border border-rose-500/50 flex items-start gap-3 shadow-lg">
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
            <div class="bg-slate-900/80 rounded p-5 flex flex-col justify-between shadow-md">
              <div>
                <span class="text-[10px] font-mono text-slate-400 uppercase">{$language === 'en' ? "Composite Bias Ratio" : "Composite Bias Rasio"}</span>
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

            <div class="bg-slate-900/80 rounded p-5 flex flex-col justify-between shadow-md">
              <div>
                <span class="text-[10px] font-mono text-slate-400 uppercase">{$language === 'en' ? "XAU Scenario Verdict" : "Vonis Skenario XAU"}</span>
                <div class="text-xl font-extrabold font-outfit mt-1 {arbitrageResult.xau_verdict.includes('BUY') ? 'text-emerald-400' : (arbitrageResult.xau_verdict.includes('SELL') ? 'text-rose-400' : 'text-amber-400')}">
                  {formatCleanSignal(arbitrageResult.xau_verdict)}
                </div>
                <div class="mt-2.5 inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs font-mono font-bold">
                  <span>{arbitrageResult.expected_pips}</span>
                </div>
              </div>
              <div class="mt-4 pt-3 border-t border-white/5 text-[11px] font-mono text-slate-400 flex items-center justify-between">
                <span>{$language === 'en' ? "Macro Regime:" : "Rezim Makro:"}</span>
                <span class="font-bold {arbitrageResult.headline_trap_risk === 'HIGH' ? 'text-amber-300' : 'text-slate-200'}">{formatCleanSignal(arbitrageResult.macro_regime || arbitrageResult.headline_trap_risk)}</span>
              </div>
            </div>

            <div class="bg-slate-900/80 rounded p-5 flex flex-col justify-between shadow-md">
              <div>
                <span class="text-[10px] font-mono text-slate-400 uppercase">{$language === 'en' ? "Tactical Execution & Invalidation" : "Panduan Eksekusi & Pembatalan"}</span>
                <p class="text-xs text-slate-200 mt-1.5 leading-relaxed font-medium">
                  {arbitrageResult.tactical_action}
                </p>
                {#if arbitrageResult.invalidation_condition}
                  <p class="text-[11px] text-amber-300/90 mt-2 leading-relaxed font-mono">
                    {$language === 'en' ? "Invalidation:" : "Syarat Pembatalan:"} {arbitrageResult.invalidation_condition}
                  </p>
                {/if}
              </div>
              <div class="mt-4 pt-3 border-t border-white/5 text-[11px] font-mono text-slate-400 flex items-center justify-between gap-2">
                <span>{$language === 'en' ? "Wait M15 close post-release" : "Tunggu penutupan M15"}</span>
                <span class="text-slate-300 font-semibold truncate">{arbitrageResult.historical_context?.horizon_summary || ($language === 'en' ? "Live Calendar" : "Kalender Live")}</span>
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
                <span class="text-[10px] text-slate-400 font-mono">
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
                    class="p-3 rounded bg-slate-950/60 border border-white/5 hover:border-amber-500/30 text-xs text-slate-300 hover:text-white transition-all flex items-start justify-between gap-3 group"
                  >
                    <div class="flex items-start gap-2.5 min-w-0">
                      <span class="w-1.5 h-1.5 rounded-full bg-amber-400 shrink-0 mt-1.5"></span>
                      <div class="min-w-0">
                        <span class="line-clamp-2 leading-snug group-hover:text-amber-200 transition-colors font-medium">{cn.title}</span>
                        {#if cn.source || cn.source_name || cn.published_at || cn.time_ago || cn.time}
                          <div class="flex items-center gap-2 mt-1 text-[10px] font-mono text-slate-400">
                            {#if cn.source_name || cn.source}<span>{cn.source_name || cn.source}</span>{/if}
                            {#if (cn.source_name || cn.source) && (cn.published_at || cn.time_ago || cn.time)}<span>•</span>{/if}
                            {#if cn.published_at || cn.time_ago || cn.time}<span>{cn.time_ago || cn.published_at || cn.time}</span>{/if}
                          </div>
                        {/if}
                      </div>
                    </div>
                    <ArrowUpRight size={13} class="text-slate-400 group-hover:text-amber-400 shrink-0 mt-0.5 transition-colors" />
                  </a>
                {/each}
              </div>

              {#if catalystNews.length > 4}
                <div class="mt-3 flex justify-center">
                  <button
                    type="button"
                    on:click={() => (showAllCatalystNews = !showAllCatalystNews)}
                    class="inline-flex items-center gap-1.5 px-4 py-1.5 rounded text-xs font-semibold bg-slate-900/80 hover:bg-slate-800 text-amber-300 hover:text-amber-200 border border-white/5 transition-all cursor-pointer shadow-sm"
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

  <!-- Tab 2: Kalender Ekonomi (Mobile Card Stack + Desktop Financial Wire Table) -->
  {#if activeTab === 'calendar'}
    <div class="bg-gradient-to-b from-[#0B101B] via-[#0D1322] to-slate-950 rounded p-4 sm:p-5 md:p-6 mb-8 shadow-xl relative overflow-hidden">
      <!-- Header -->
      <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-3 sm:gap-4 pb-4 sm:pb-5 border-b border-white/5 mb-4 sm:mb-5">
        <div>
          <div class="flex items-center gap-2 flex-wrap mb-1">
            <CalendarBlank size={18} aria-hidden="true" class="text-amber-400" />
            <h3 class="subsection-title-dashboard">
              {$language === 'en' ? "Global Economic Releases Calendar" : "Kalender Rilis Peristiwa Ekonomi Global"}
            </h3>
            <span class="text-[10px] font-mono font-bold px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              {$language === 'en' ? 'LIVE TV SYNC' : 'SINKRONISASI TV LIVE'}
            </span>
          </div>
        </div>
      </div>

      <!-- Segmented Controls / Filters (Mobile >= 44px Touch Targets) -->
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
        <div class="flex items-center gap-1 p-1 bg-slate-950/80 border border-slate-800 rounded text-xs overflow-x-auto no-scrollbar">
          <button
            type="button"
            on:click={() => (calendarTimeRange = 'all')}
            class="px-3 min-h-[44px] sm:min-h-[32px] rounded text-xs font-medium shrink-0 transition-all {calendarTimeRange === 'all' ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30' : 'text-slate-400 hover:text-white'}"
          >
            {$t("macro.calendar.allReleases")}
          </button>
          <button
            type="button"
            on:click={() => (calendarTimeRange = 'upcoming')}
            class="px-3 min-h-[44px] sm:min-h-[32px] rounded text-xs font-medium shrink-0 transition-all {calendarTimeRange === 'upcoming' ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30' : 'text-slate-400 hover:text-white'}"
          >
            {$t("macro.calendar.upcoming")}
          </button>
          <button
            type="button"
            on:click={() => (calendarTimeRange = 'today')}
            class="px-3 min-h-[44px] sm:min-h-[32px] rounded text-xs font-medium shrink-0 transition-all {calendarTimeRange === 'today' ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30' : 'text-slate-400 hover:text-white'}"
          >
            {$t("macro.calendar.today")}
          </button>
          <button
            type="button"
            on:click={() => (calendarTimeRange = 'week')}
            class="px-3 min-h-[44px] sm:min-h-[32px] rounded text-xs font-medium shrink-0 transition-all {calendarTimeRange === 'week' ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30' : 'text-slate-400 hover:text-white'}"
          >
            {$t("macro.calendar.thisWeek")}
          </button>
        </div>

        <!-- Impact & Search Filters -->
        <div class="flex items-center gap-2 flex-wrap text-xs">
          <div class="flex items-center gap-1 p-1 bg-slate-950/80 border border-slate-800 rounded">
            <button
              type="button"
              on:click={() => (selectedImpactFilter = null)}
              class="px-2.5 min-h-[44px] sm:min-h-[32px] rounded text-xs font-medium transition-all {selectedImpactFilter === null ? 'bg-slate-800 text-white font-bold' : 'text-slate-400 hover:text-white'}"
            >
              {$language === 'en' ? 'All Impact' : 'Semua Dampak'}
            </button>
            <button
              type="button"
              on:click={() => (selectedImpactFilter = 3)}
              class="px-2.5 min-h-[44px] sm:min-h-[32px] rounded text-xs font-medium transition-all {selectedImpactFilter === 3 ? 'bg-rose-500/20 text-rose-300 font-bold border border-rose-500/40' : 'text-slate-400 hover:text-white'}"
            >
              {$language === 'en' ? 'High' : 'Tinggi'}
            </button>
            <button
              type="button"
              on:click={() => (selectedImpactFilter = 2)}
              class="px-2.5 min-h-[44px] sm:min-h-[32px] rounded text-xs font-medium transition-all {selectedImpactFilter === 2 ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/40' : 'text-slate-400 hover:text-white'}"
            >
              {$language === 'en' ? 'Medium' : 'Sedang'}
            </button>
          </div>

          <!-- Currency Selector -->
          <div class="flex items-center gap-1 p-1 bg-slate-950/80 border border-slate-800 rounded font-mono text-xs">
            {#each ["ALL", "USD", "EUR", "GBP"] as cCode}
              <button
                type="button"
                on:click={() => (selectedCurrencyFilter = cCode)}
                class="px-2.5 min-h-[44px] sm:min-h-[32px] rounded text-[11px] font-bold transition-all {selectedCurrencyFilter === cCode ? 'bg-amber-500/20 text-amber-300 border border-amber-500/30' : 'text-slate-400 hover:text-white'}"
              >
                {cCode === 'ALL' ? ($language === 'en' ? 'ALL' : 'SEMUA') : cCode}
              </button>
            {/each}
          </div>

          <!-- Quick Search -->
          <div class="relative w-full sm:w-auto">
            <label for="xau-calendar-search" class="sr-only">
              {$language === 'en' ? "Search economic release" : "Cari rilis kalender ekonomi"}
            </label>
            <input
              id="xau-calendar-search"
              type="text"
              bind:value={calendarSearchQuery}
              placeholder={$language === 'en' ? "Search releases..." : "Cari rilis..."}
              aria-label={$language === 'en' ? "Search economic release" : "Cari rilis kalender ekonomi"}
              class="w-full sm:w-44 min-h-[44px] sm:min-h-[36px] px-3 py-1.5 pl-8 rounded bg-slate-950 border border-slate-800 text-xs text-slate-200 placeholder-slate-400 focus:outline-none focus-visible:ring-2 focus-visible:ring-amber-400 font-inter"
            />
            <MagnifyingGlass size={13} aria-hidden="true" class="absolute left-2.5 top-3.5 sm:top-2.5 text-slate-400" />
          </div>
        </div>
      </div>

      <!-- Calendar Events Groups -->
      {#if calendarLoading}
        <div class="py-16 text-center text-xs flex flex-col items-center justify-center space-y-2">
          <ArrowsClockwise size={20} aria-hidden="true" class="animate-spin text-amber-400" />
          <span class="font-medium text-slate-400">{$language === 'en' ? "Loading economic calendar from TradingView..." : "Memuat data kalender ekonomi dari TradingView..."}</span>
        </div>
      {:else if groupedCalendarEvents.length === 0}
        <div class="py-16 text-center text-xs flex flex-col items-center justify-center space-y-3">
          <div class="w-12 h-12 rounded bg-slate-900 border border-slate-800 flex items-center justify-center text-slate-400">
            <CalendarBlank size={24} aria-hidden="true" />
          </div>
          <div>
            <div class="font-bold text-white mb-1">
              {$language === 'en' ? "No Release Events Match the Filters" : "Tidak Ada Data Rilis yang Cocok dengan Filter"}
            </div>
            <p class="text-slate-400 max-w-sm text-[11px] leading-relaxed">
              {$language === 'en'
                ? "No scheduled events for the selected period or search query. Try selecting All Releases or reset the filter."
                : "Tidak terdapat agenda rilis untuk periode waktu atau kata kunci yang dipilih. Silakan pilih Semua Rilis atau reset filter."}
            </p>
          </div>
          <button
            type="button"
            on:click={() => { calendarTimeRange = 'all'; selectedImpactFilter = null; selectedCurrencyFilter = 'ALL'; calendarSearchQuery = ''; }}
            class="px-4 min-h-[44px] sm:min-h-[36px] rounded bg-slate-900 border border-slate-700 text-amber-300 hover:text-white text-xs font-semibold cursor-pointer"
          >
            {$language === 'en' ? 'Reset Filters' : 'Reset Filter'}
          </button>
        </div>
      {:else}
        <div class="space-y-5 sm:space-y-6">
          {#each groupedCalendarEvents as group}
            <div class="border border-slate-800/80 rounded overflow-hidden bg-slate-950/40">
              <div class="px-4 py-2.5 bg-slate-900/80 border-b border-slate-800/80 flex items-center justify-between gap-2 flex-wrap">
                <div class="flex items-center gap-2 flex-wrap">
                  <CalendarBlank size={14} aria-hidden="true" class="text-amber-400" />
                  <span class="font-outfit font-bold text-xs md:text-sm text-white">{group.displayDate}</span>
                  {#if group.isToday}
                    <span class="text-[9px] font-mono font-extrabold px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 uppercase">
                      {$language === 'en' ? 'Today' : 'Hari Ini'}
                    </span>
                  {:else if group.isTomorrow}
                    <span class="text-[9px] font-mono font-extrabold px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-300 border border-blue-500/30 uppercase">
                      {$language === 'en' ? 'Tomorrow' : 'Besok'}
                    </span>
                  {/if}
                </div>
                <span class="text-[10px] text-slate-400 font-mono">{group.events.length} {$language === 'en' ? 'Events' : 'Peristiwa'}</span>
              </div>

              <!-- Mobile Card Stack (< md) to prevent horizontal table overflow -->
              <div class="md:hidden divide-y divide-slate-800/60">
                {#each group.events as ev}
                  {@const isTier1 = isTier1ArbitrageEvent(ev.title)}
                  <div class="p-3.5 space-y-2.5 {isTier1 ? 'bg-amber-500/[0.04]' : ''}">
                    <div class="flex items-center justify-between gap-2 text-[10px] font-mono">
                      <div class="flex items-center gap-1.5 flex-wrap">
                        <span class="text-slate-400">{ev.time || ($language === 'en' ? "All Day" : "Sepanjang Hari")}</span>
                        <span class="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 font-bold text-slate-300">
                          {ev.country || "US"}
                        </span>
                        {#if ev.impact === 3}
                          <span class="px-1.5 py-0.5 rounded bg-rose-500/15 text-rose-300 border border-rose-500/30 font-bold">
                            {$language === 'en' ? 'HIGH' : 'TINGGI'}
                          </span>
                        {:else if ev.impact === 2}
                          <span class="px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30 font-bold">
                            {$language === 'en' ? 'MED' : 'SEDANG'}
                          </span>
                        {:else}
                          <span class="px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 font-bold">
                            {$language === 'en' ? 'LOW' : 'RENDAH'}
                          </span>
                        {/if}
                      </div>
                      {#if isTier1}
                        <span class="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30 font-bold shrink-0">
                          {$language === 'en' ? 'ARBITRAGE' : 'ARBITRASE'}
                        </span>
                      {/if}
                    </div>
                    <div class="text-xs font-inter font-medium leading-snug {isTier1 ? 'text-amber-200 font-semibold' : 'text-slate-200'}">
                      {ev.title || ev.event}
                    </div>
                    <div class="grid grid-cols-3 gap-2 pt-2 border-t border-slate-800/50 text-[11px] font-mono">
                      <div>
                        <span class="text-[9px] text-slate-400 block uppercase">{$t("macro.calendar.prev")}</span>
                        <span class="text-slate-300">{ev.previous || "-"}</span>
                      </div>
                      <div>
                        <span class="text-[9px] text-slate-400 block uppercase">{$t("macro.calendar.forecast")}</span>
                        <span class="text-slate-200 font-semibold">{ev.forecast || "-"}</span>
                      </div>
                      <div class="text-right">
                        <span class="text-[9px] text-slate-400 block uppercase">{$t("macro.calendar.actual")}</span>
                        <span class="{!ev.actual || ev.actual === '—' || ev.actual === '-' || ev.actual === '' ? 'text-slate-400' : (ev.impact === 3 ? 'text-amber-300 font-bold' : 'text-emerald-400 font-bold')}">
                          {!ev.actual || ev.actual === '—' || ev.actual === '-' || ev.actual === '' ? '-' : ev.actual}
                        </span>
                      </div>
                    </div>
                  </div>
                {/each}
              </div>

              <!-- Desktop & Tablet Wire Table (>= md) -->
              <div class="hidden md:block overflow-x-auto no-scrollbar">
                <table class="w-full text-left text-[13px] leading-[18px] border-collapse">
                  <thead>
                    <tr class="text-xs font-mono text-slate-400 border-b border-slate-800/60 uppercase tracking-[0.04em]">
                      <th class="py-3 px-4 w-24">{$language === 'en' ? 'Time' : 'Waktu'}</th>
                      <th class="py-3 px-3.5 w-20">{$language === 'en' ? 'Country' : 'Negara'}</th>
                      <th class="py-3 px-3.5 w-20">{$language === 'en' ? 'Impact' : 'Dampak'}</th>
                      <th class="py-3 px-4">{$language === 'en' ? 'Event' : 'Peristiwa'}</th>
                      <th class="py-3 px-3.5 text-right w-24">{$t("macro.calendar.prev")}</th>
                      <th class="py-3 px-3.5 text-right w-24">{$t("macro.calendar.forecast")}</th>
                      <th class="py-3 px-4 text-right w-28">{$t("macro.calendar.actual")}</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-slate-800/40 font-mono text-[13px] leading-[18px]">
                    {#each group.events as ev}
                      {@const isTier1 = isTier1ArbitrageEvent(ev.title)}
                      <tr class="hover:bg-slate-900/60 transition-colors {isTier1 ? 'bg-amber-500/[0.03]' : ''}">
                        <td class="py-3.5 px-4 text-slate-400 text-xs whitespace-nowrap">
                          {ev.time || ($language === 'en' ? "All Day" : "Sepanjang Hari")}
                        </td>
                        <td class="py-3.5 px-3.5 whitespace-nowrap">
                          <span class="px-2 py-0.5 rounded bg-slate-900 border border-slate-800 font-bold text-slate-300 text-xs">
                            {ev.country || "US"}
                          </span>
                        </td>
                        <td class="py-3.5 px-3.5 whitespace-nowrap">
                          {#if ev.impact === 3}
                            <span class="px-2 py-0.5 rounded bg-rose-500/15 text-rose-300 border border-rose-500/30 text-xs font-bold">
                              {$language === 'en' ? 'HIGH' : 'TINGGI'}
                            </span>
                          {:else if ev.impact === 2}
                            <span class="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30 text-xs font-bold">
                              {$language === 'en' ? 'MED' : 'SEDANG'}
                            </span>
                          {:else}
                            <span class="px-2 py-0.5 rounded bg-slate-800 text-slate-400 text-xs font-bold">
                              {$language === 'en' ? 'LOW' : 'RENDAH'}
                            </span>
                          {/if}
                        </td>
                        <td class="py-3.5 px-4 text-slate-200">
                          <div class="flex items-center gap-2">
                            <span class="font-medium {isTier1 ? 'text-amber-200 font-semibold' : ''}">{ev.title || ev.event}</span>
                            {#if isTier1}
                              <span class="text-xs font-mono px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30 font-bold shrink-0">
                                {$language === 'en' ? 'ARBITRAGE' : 'ARBITRASE'}
                              </span>
                            {/if}
                          </div>
                        </td>
                        <td class="py-3.5 px-3.5 text-right text-slate-400 text-xs whitespace-nowrap">
                          {ev.previous || "-"}
                        </td>
                        <td class="py-3.5 px-3.5 text-right text-slate-300 font-semibold text-xs whitespace-nowrap">
                          {ev.forecast || "-"}
                        </td>
                        <td class="py-3.5 px-4 text-right font-bold text-xs whitespace-nowrap">
                          {#if !ev.actual || ev.actual === '—' || ev.actual === '-' || ev.actual === ''}
                            <span class="text-slate-600 font-mono">-</span>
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
    <!-- Cybernetic Conviction HUD Gauge Header -->
    <div class="mb-6">
      <CyberneticConvictionGauge
        convictionScore={councilConvictionScore}
        verdictLabel={councilVerdictLabel}
        bias={councilBias}
        targetPips={councilTargetPips}
        activeDesks={activeSpecialistCount}
        totalDesks={specialistDesks.length}
        catalystName={activeArbitrageTemplate?.catalyst_name || selectedCatalystId}
        sellCount={councilSellCount}
        neutralCount={councilNeutralCount}
        buyCount={councilBuyCount}
      />
    </div>

    <!-- Cross-Asset Impact Matrix (Instrumen Diproyeksikan Naik vs Turun) -->
    {#if arbitrageResult && arbitrageResult.impacted_instruments}
      <CrossAssetImpactMatrix
        matrix={arbitrageResult.impacted_instruments}
        catalystName={activeArbitrageTemplate?.catalyst_name || selectedCatalystId}
      />
    {/if}

    {#if arbitrageError}
      <div class="mb-6 p-4 rounded bg-rose-950/30 border border-rose-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
        <div class="text-rose-200">{arbitrageError}</div>
        <button
          type="button"
          on:click={() => evaluateArbitrage(false)}
          class="px-3.5 py-1.5 rounded bg-rose-500/20 hover:bg-rose-500/30 border border-rose-500/40 text-rose-200 font-semibold transition-all cursor-pointer shrink-0"
        >
          {$language === 'en' ? 'Retry Evaluation' : 'Coba Lagi'}
        </button>
      </div>
    {/if}

    {#if arbitrageResult?.agent_team}
      <section aria-labelledby="gold-agent-team-title" class="mb-6 bg-slate-900/60 rounded-xl border border-white/5 p-5 sm:p-6">
        <div class="flex flex-col sm:flex-row sm:items-baseline sm:justify-between gap-1 mb-3">
          <h3 id="gold-agent-team-title" class="font-bold text-sm text-white">
            {$language === 'en' ? 'AI team analysis' : 'Analisis tim AI'}
          </h3>
          <p class="text-xs text-slate-400">
            {$language === 'en'
              ? `${arbitrageResult.agent_team.agents_completed} of ${arbitrageResult.agent_team.agents_total} AI analysts finished, `
              : `${arbitrageResult.agent_team.agents_completed} dari ${arbitrageResult.agent_team.agents_total} analis AI selesai, `}
            <time datetime={arbitrageResult.agent_team.created_at}>
              {new Date(arbitrageResult.agent_team.created_at).toLocaleString($language === 'en' ? 'en-GB' : 'id-ID', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}
            </time>
          </p>
        </div>
        <p class="text-[13px] leading-relaxed text-slate-200">{arbitrageResult.agent_team.summary}</p>
        <dl class="mt-4 pt-3 border-t border-white/5 grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs leading-relaxed">
          <div>
            <dt class="text-slate-400">{$language === 'en' ? `About ${arbitrageResult.catalyst_id}` : `Tentang ${arbitrageResult.catalyst_id}`}</dt>
            <dd class="mt-0.5 text-slate-300">{arbitrageResult.agent_team.note}</dd>
          </div>
          <div>
            <dt class="text-slate-400">{$language === 'en' ? 'Invalidation' : 'Syarat pembatalan'}</dt>
            <dd class="mt-0.5 text-slate-300">{arbitrageResult.agent_team.invalidation}</dd>
          </div>
        </dl>
      </section>
    {/if}

    <p class="mb-3 text-xs text-slate-400">
      {$language === 'en'
        ? 'Simulated persona viewpoints, not statements by the real people.'
        : 'Simulasi sudut pandang persona, bukan ucapan tokoh aslinya.'}
    </p>
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-8">
      {#each specialistDesks as desk}
        <div class="bg-slate-900/60 rounded-xl border border-white/5 p-5 sm:p-6 flex flex-col justify-between transition-all shadow-md">
          <div>
            <div class="flex items-center justify-between gap-2 mb-2">
              <span class="font-bold text-sm text-white">{desk.name}</span>
              {#if !desk.thesis || desk.bias === 'PROCESSING'}
                <span class="text-xs font-bold px-2.5 py-0.5 rounded border {arbitrageError ? 'bg-rose-500/10 text-rose-300 border-rose-500/30' : 'bg-amber-500/10 text-amber-300 border-amber-500/30'} flex items-center gap-1">
                  <span class="w-1.5 h-1.5 rounded-full {arbitrageError ? 'bg-rose-400' : 'bg-amber-400 animate-pulse'}"></span>
                  {arbitrageError ? ($language === 'en' ? 'UNAVAILABLE' : 'TERTUNDA') : 'PROCESSING'}
                </span>
              {:else}
                <span class="text-xs font-bold px-2.5 py-0.5 rounded border {desk.bias === 'BULLISH' ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30' : (desk.bias === 'BEARISH' ? 'bg-rose-500/15 text-rose-400 border-rose-500/30' : 'bg-amber-500/15 text-amber-400 border-amber-500/30')}">
                  {formatCleanSignal(desk.bias)}
                </span>
              {/if}
            </div>
            <div class="text-xs text-purple-400 font-medium mb-3">{desk.title}</div>
            {#if !desk.thesis || desk.bias === 'PROCESSING'}
              <div class="py-5 px-4 flex flex-col items-center justify-center text-center space-y-1.5 rounded-lg bg-slate-950/40 border border-white/5 my-2">
                <div class="flex items-center gap-1.5 {arbitrageError ? 'text-rose-300' : 'text-amber-400'} text-xs font-mono font-medium">
                  <span class="w-2 h-2 rounded-full {arbitrageError ? 'bg-rose-400' : 'bg-amber-400 animate-pulse'}"></span>
                  <span>
                    {arbitrageError
                      ? ($language === 'en' ? 'Evaluation Unavailable' : 'Evaluasi Belum Tersedia')
                      : ($language === 'en' ? 'Evaluating Data...' : 'Memproses Analisis...')}
                  </span>
                </div>
                <p class="text-xs text-slate-400 max-w-xs leading-relaxed">
                  {arbitrageError
                    ? arbitrageError
                    : ($language === 'en' ? `Evaluating ${selectedCatalystId} data.` : `Mengevaluasi rilis ${selectedCatalystId}.`)}
                </p>
              </div>
            {:else}
              <p class="text-[13px] leading-relaxed text-slate-300 mb-4">{desk.thesis}</p>
            {/if}
          </div>

          {#if !desk.thesis || desk.bias === 'PROCESSING'}
            <div class="pt-3 border-t border-white/5 flex items-center justify-between text-xs font-mono text-slate-400">
              <span>{$t("macro.council.conviction")}: <span class="text-slate-300">-</span></span>
              <span>{$t("macro.council.impactPips")}: <span class="text-slate-300">-</span></span>
            </div>
          {:else}
            <div class="pt-3 border-t border-white/5 flex items-center justify-between text-xs font-mono text-slate-400">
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
