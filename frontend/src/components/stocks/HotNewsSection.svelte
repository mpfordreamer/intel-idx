<script lang="ts">
  import {
    Newspaper,
    Sparkle,
    Clock,
    ArrowUpRight,
    CalendarBlank,
    CaretDown,
    CaretUp,
  } from "phosphor-svelte";
  import { t, language } from "../../lib/i18n";
  import { formatCleanLabel } from "../../lib/utils/format";
  import { advisorRefreshTick } from "../../lib/stores/layoutPreferences";
  import { apiFetchSWR, getSyncCache } from "../../services/apiClient";
  import { clientCacheDB } from "../../models/clientCacheDB";

  export let currentMarket: string = "all";

  interface NormalizedNewsItem {
    title: string;
    source: string;
    source_name?: string;
    url?: string;
    source_url?: string;
    date?: string;
    time?: string;
    category?: string;
    impact?: string;
    ticker?: string;
    stock_effect?: string;
    beneficiary_tickers?: string[];
    affected_sectors?: string[];
  }

  interface IHSGMacroSummary {
    overall_regime?: string;
    ihsg_direction?: string;
    macro_transmission?: string;
    leading_sectors?: string[];
    risk_factors?: string[];
    top_beneficiary_tickers?: string[];
  }

  interface AIBriefing {
    stance_badge?: string;
    date_wib?: string;
    points?: string[];
    market_recommendation?: string;
    title?: string;
    ihsg_macro_summary?: IHSGMacroSummary;
  }

  let isLoading = false;
  let newsItems: NormalizedNewsItem[] = [];
  let newsSources: string[] = [];
  let showAllNews = false;
  let lastLoadedMarket = "";
  let aiBriefing: AIBriefing | null = null;

  const DEFAULT_IDX_SOURCES = [
    "CNBC Indonesia",
    "Kontan",
    "IDX Channel",
    "Google News",
  ];

  function getImpactBadgeClass(impact?: string): string {
    const imp = (impact || "").toLowerCase();
    if (imp === "tinggi" || imp === "high") {
      return "bg-rose-500/15 text-rose-300 border-rose-500/30";
    }
    if (imp === "sedang" || imp === "medium") {
      return "bg-amber-500/15 text-amber-300 border-amber-500/30";
    }
    return "bg-slate-700/40 text-slate-300 border-slate-600/40";
  }

  function formatImpact(impact?: string): string {
    const imp = (impact || "").toLowerCase();
    if (imp === "tinggi" || imp === "high") {
      return $t("news.impact.high");
    }
    if (imp === "sedang" || imp === "medium") {
      return $t("news.impact.medium");
    }
    if (imp === "rendah" || imp === "low") {
      return $t("news.impact.low");
    }
    return impact || $t("news.impact.high");
  }

  // Market-specific AI Executive Summaries (Static Fallback)
  $: marketSummary = (() => {
    switch (currentMarket) {
      case "idx":
        return {
          title: $t("news.summary.title.idx"),
          badge: "BULLISH",
          points: [
            $t("news.summary.points.idx.0"),
            $t("news.summary.points.idx.1"),
            $t("news.summary.points.idx.2"),
          ],
        };
      case "us":
        return {
          title: $t("news.summary.title.us"),
          badge: "SIDEWAYS",
          points: [
            $t("news.summary.points.us.0"),
            $t("news.summary.points.us.1"),
            $t("news.summary.points.us.2"),
          ],
        };
      case "btc":
        return {
          title: $t("news.summary.title.btc"),
          badge: "BULLISH",
          points: [
            $t("news.summary.points.btc.0"),
            $t("news.summary.points.btc.1"),
            $t("news.summary.points.btc.2"),
          ],
        };
      case "xau":
        return {
          title: $t("news.summary.title.xau"),
          badge: "BULLISH",
          points: [
            $t("news.summary.points.xau.0"),
            $t("news.summary.points.xau.1"),
            $t("news.summary.points.xau.2"),
          ],
        };
      case "congress":
        return {
          title: $t("news.summary.title.congress"),
          badge: "SIDEWAYS",
          points: [
            $t("news.summary.points.congress.0"),
            $t("news.summary.points.congress.1"),
            $t("news.summary.points.congress.2"),
          ],
        };
      default:
        return {
          title: $t("news.summary.title.default"),
          badge: "BULLISH",
          points: [
            $t("news.summary.points.default.0"),
            $t("news.summary.points.default.1"),
            $t("news.summary.points.default.2"),
          ],
        };
    }
  })();

  // Dynamic AI Briefing values (prefer backend API data if available)
  $: activeBriefingTitle = aiBriefing?.title || marketSummary.title;
  $: activeBriefingPoints =
    aiBriefing?.points && aiBriefing.points.length > 0
      ? aiBriefing.points
      : marketSummary.points;
  $: activeBriefingDate = aiBriefing?.date_wib || "";

  // Standardized Stance Badge: BULLISH (emerald), SIDEWAYS (amber), BEARISH (rose)
  $: normalizedStance = (() => {
    const raw = (aiBriefing?.stance_badge || marketSummary.badge || "").toUpperCase();
    if (
      raw.includes("BULLISH") ||
      raw.includes("AKUMULASI") ||
      raw.includes("POSITIF") ||
      raw.includes("EKSPANSI")
    ) {
      return {
        key: "news.stance.bullish",
        label: "BULLISH",
        badgeClass: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
      };
    }
    if (
      raw.includes("BEARISH") ||
      raw.includes("WASPADA") ||
      raw.includes("AVOID") ||
      raw.includes("DISTRIBUSI") ||
      raw.includes("DEFENSIVE")
    ) {
      return {
        key: "news.stance.bearish",
        label: "BEARISH",
        badgeClass: "bg-rose-500/20 text-rose-300 border-rose-500/40",
      };
    }
    return {
      key: "news.stance.sideways",
      label: "SIDEWAYS",
      badgeClass: "bg-amber-500/20 text-amber-300 border-amber-500/40",
    };
  })();

  // Tactical Market Recommendation Bar (from API or structured fallback)
  $: activeMarketRecommendation = (() => {
    if (aiBriefing?.market_recommendation) {
      return aiBriefing.market_recommendation.replace(/^🎯\s*(?:Rekomendasi\s*Pasar\s*:\s*)?/i, "").trim();
    }
    switch (currentMarket) {
      case "idx":
        return $t("news.market_recommendation.idx");
      case "us":
        return $t("news.market_recommendation.us");
      case "btc":
        return $t("news.market_recommendation.btc");
      case "xau":
        return $t("news.market_recommendation.xau");
      case "congress":
        return $t("news.market_recommendation.congress");
      default:
        return $t("news.market_recommendation.default");
    }
  })();

  function formatDateSafe(rawDate?: string): string {
    if (!rawDate) return "";
    const d = new Date(rawDate);
    if (Number.isNaN(d.getTime())) return rawDate;
    return d.toLocaleDateString($language === "en" ? "en-US" : "id-ID", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  }

  function normalizeItem(raw: any): NormalizedNewsItem | null {
    if (!raw || typeof raw !== "object") return null;
    const title =
      raw.title ||
      (raw.representative && raw.ticker
        ? `${raw.representative}: ${raw.transaction_type || "Trade"} ${raw.ticker}`
        : "");
    if (!title) return null;
    const src =
      raw.source_name ||
      raw.source ||
      (raw.chamber ? `US ${raw.chamber}` : "Bursa Feed");
    const url = String(raw.url || raw.source_url || "");
    const lowerUrl = url.toLowerCase();
    const upperSrc = String(src).toUpperCase();
    if (
      lowerUrl.includes("idx.co.id/staticdata/newsandannouncement") ||
      upperSrc === "BEI KETERBUKAAN" ||
      upperSrc === "BEI_OFFICIAL"
    ) {
      return null;
    }
    const dateVal =
      raw.date ||
      formatDateSafe(
        raw.publication_date || raw.published_at || raw.disclosure_date,
      );
    return {
      title: String(title),
      source: String(src),
      source_name: String(src),
      url: url ? String(url) : undefined,
      source_url: url ? String(url) : undefined,
      date: dateVal || undefined,
      time: raw.time ? String(raw.time) : (dateVal ? $t("news.time_recent") : $t("news.time_just_now")),
      category: raw.category
        ? String(raw.category)
        : raw.ticker
          ? `Emiten ${raw.ticker}`
          : $t("news.capital_market"),
      impact: raw.impact ? String(raw.impact) : "Tinggi",
      ticker: raw.ticker ? String(raw.ticker) : undefined,
      stock_effect: raw.stock_effect ? String(raw.stock_effect) : undefined,
      beneficiary_tickers: Array.isArray(raw.beneficiary_tickers)
        ? raw.beneficiary_tickers
        : undefined,
      affected_sectors: Array.isArray(raw.affected_sectors)
        ? raw.affected_sectors
        : undefined,
    };
  }

  function extractItemsAndSources(json: any): {
    items: NormalizedNewsItem[];
    sources: string[];
    ai_briefing?: AIBriefing | null;
  } {
    const rawCandidate = json?.news ?? json?.data ?? json?.trades ?? json;
    let rawList: any[] = [];
    if (Array.isArray(rawCandidate)) {
      rawList = rawCandidate;
    } else if (rawCandidate && typeof rawCandidate === "object") {
      rawList = Object.values(rawCandidate).filter(Array.isArray).flat();
    }

    const items = rawList
      .map(normalizeItem)
      .filter((x): x is NormalizedNewsItem => x !== null)
      .slice(0, 20);

    const apiSources: string[] = Array.isArray(json?.sources)
      ? json.sources
          .map((s: unknown) => String(s))
          .filter(
            (s: string) =>
              Boolean(s) &&
              !["BEI KETERBUKAAN", "BEI_OFFICIAL"].includes(s.toUpperCase()),
          )
      : [];
    const derivedSources = Array.from(
      new Set(items.map((it) => it.source_name || it.source).filter(Boolean)),
    );

    return {
      items,
      sources: apiSources.length > 0 ? apiSources : derivedSources,
      ai_briefing: json?.ai_briefing || null,
    };
  }

  async function fetchMarketNews(market: string, forceRefresh: boolean = false) {
    showAllNews = false;
    let endpoint = "/api/v1/news/feed?market=macro&limit=20";
    if (market === "idx") endpoint = "/api/v1/idx/news?limit=20";
    else if (market === "us") endpoint = "/api/v1/us/news";
    else if (market === "btc") endpoint = "/api/v1/crypto/btc/news";
    else if (market === "congress") endpoint = "/api/v1/us/congress/recent";

    let hasWarmCache = false;
    if (!forceRefresh) {
      const syncRaw = getSyncCache<any>(endpoint);
      if (syncRaw) {
        const parsedSync = extractItemsAndSources(syncRaw);
        if (parsedSync.items.length > 0) {
          newsItems = parsedSync.items;
          newsSources = parsedSync.sources;
          aiBriefing = parsedSync.ai_briefing || null;
          hasWarmCache = true;
        }
      }
    }

    if (!forceRefresh && !hasWarmCache) {
      try {
        const cached = await clientCacheDB.getNavbarCategoryCache<any>(market, "hot_news");
        if (cached && cached.data && !Array.isArray(cached.data) && cached.data.items?.length > 0) {
          newsItems = cached.data.items;
          newsSources = cached.data.sources || (market === "idx" ? DEFAULT_IDX_SOURCES : []);
          aiBriefing = cached.data.ai_briefing || null;
          hasWarmCache = true;
        }
      } catch {
        // Ignore IndexedDB pre-read error
      }
    }

    isLoading = !hasWarmCache;
    try {
      const json = await apiFetchSWR<any>(endpoint, forceRefresh ? { forceRefresh: true } : undefined);
      const parsed = extractItemsAndSources(json);
      if (parsed.items.length > 0) {
        newsItems = parsed.items;
        newsSources = parsed.sources;
        aiBriefing = parsed.ai_briefing || null;
        await clientCacheDB.saveNavbarCategoryCache(
          market,
          "hot_news",
          {
            items: newsItems,
            sources: newsSources,
            ai_briefing: aiBriefing,
          },
          300000,
        );
      } else if (!hasWarmCache) {
        newsItems = [];
        newsSources = market === "idx" ? DEFAULT_IDX_SOURCES : [];
        aiBriefing = parsed.ai_briefing || null;
      }
    } catch {
      if (!hasWarmCache) {
        newsItems = [];
        newsSources = market === "idx" ? DEFAULT_IDX_SOURCES : [];
        aiBriefing = null;
      }
    } finally {
      isLoading = false;
    }
  }

  let lastRefreshTick = 0;

  $: if (
    typeof window !== "undefined" &&
    currentMarket &&
    currentMarket !== lastLoadedMarket
  ) {
    lastLoadedMarket = currentMarket;
    lastRefreshTick = $advisorRefreshTick;
    fetchMarketNews(currentMarket);
  }

  $: if (
    typeof window !== "undefined" &&
    currentMarket &&
    $advisorRefreshTick > lastRefreshTick
  ) {
    lastRefreshTick = $advisorRefreshTick;
    fetchMarketNews(currentMarket, true);
  }

  $: activeNews = newsItems;
  $: displayedNews = showAllNews
    ? activeNews.slice(0, 20)
    : activeNews.slice(0, 3);
  $: effectiveSources =
    newsSources.length > 0
      ? newsSources
      : currentMarket === "idx"
        ? DEFAULT_IDX_SOURCES
        : Array.from(new Set(activeNews.map((n) => n.source_name || n.source)));
</script>

<section class="w-full mt-10 pt-8 border-t border-white/5 space-y-6">
  <!-- Vertical Top-Bottom Stack (matching MacroNewsCouncilSuite) -->
  <div class="flex flex-col gap-6">
    <!-- Top Section: Ringkasan Eksekutif AI Card (Omitted on idx & us to avoid redundancy with IHSGMacroSuite / USMacroSuite) -->
    {#if currentMarket !== 'idx' && currentMarket !== 'us' && currentMarket !== 'btc'}
    <div
      class="w-full bg-[#0A0E17] rounded p-5 md:p-6 shadow-xl"
    >
      <div class="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div class="flex items-center gap-2">
          <Sparkle size={18} class="text-amber-400 animate-pulse" />
          <h3 class="section-title-dashboard">
            {activeBriefingTitle}
          </h3>
        </div>
        <div class="flex items-center gap-2 flex-wrap">
          {#if activeBriefingDate}
            <span class="text-[11px] text-slate-400 font-mono">
              {activeBriefingDate}
            </span>
          {/if}
          <span
            class={`text-[10px] font-bold px-2.5 py-0.5 rounded-full border tracking-wide uppercase ${normalizedStance.badgeClass}`}
          >
            {$t(normalizedStance.key)}
          </span>
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-3 gap-3 mb-4">
        {#each activeBriefingPoints as point, idx}
          <div
            class="flex items-start gap-2.5 bg-[#060911] border border-white/5 hover:border-white/10 p-3 rounded transition-colors"
          >
            <span
              class="flex items-center justify-center w-5 h-5 rounded bg-blue-500/15 text-blue-400 border border-blue-500/30 font-bold text-[10px] shrink-0 mt-0.5"
            >
              {idx + 1}
            </span>
            <span class="text-xs text-slate-300 leading-relaxed font-sans">{point}</span>
          </div>
        {/each}
      </div>

      <!-- Tactical Market Recommendation Bar -->
      <div
        class="mt-3 p-3 rounded bg-[#060911] border border-white/5 flex items-start sm:items-center gap-2.5 text-xs text-slate-200"
      >
        <span class="text-base shrink-0 leading-none">🎯</span>
        <div class="leading-relaxed font-sans">
          <span class="font-bold text-amber-300 mr-1.5 font-outfit">
            {$t("news.market_recommendation.label")}:
          </span>
          <span class="text-slate-200">{activeMarketRecommendation}</span>
        </div>
      </div>

      <div
        class="mt-4 pt-3 border-t border-white/5 text-[10px] text-slate-500 flex flex-wrap items-center justify-between gap-2 font-mono"
      >
        <span>{$t("news.sources_verified")} {effectiveSources.join(", ")}</span>
        <span class="text-emerald-400 font-semibold">{$t("news.verified_badge")}</span>
      </div>
    </div>
    {/if}

    <!-- Bottom Section: 1-Column Vertical News Stack -->
    <div class="w-full flex flex-col space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2 px-1 mb-1">
        <div>
          <div class="flex items-center gap-2">
            <Newspaper size={20} class="text-purple-400" />
            <h3 class="section-title-dashboard">
              {$t("news.top_stories")}
            </h3>
          </div>
        </div>

        <div class="flex items-center gap-3 flex-wrap">
          <span class="text-[11px] text-slate-500 font-mono hidden sm:inline">
            {effectiveSources.slice(0, 5).join(" • ")}
          </span>
          <a
            href="/news"
            class="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-purple-500/15 hover:bg-purple-500/30 text-purple-300 hover:text-white border border-purple-500/30 text-[11px] font-semibold transition-all"
          >
            <span>{$t("news.news_center")}</span>
            <ArrowUpRight size={12} />
          </a>
        </div>
      </div>

      {#if isLoading && newsItems.length === 0}
        <div class="grid grid-cols-1 gap-3">
          {#each Array(3) as _}
            <div
              class="bg-[#0A0E17] rounded p-3.5 animate-pulse h-20"
            ></div>
          {/each}
        </div>
      {:else if displayedNews.length === 0}
        <div class="p-6 text-center bg-[#0A0E17] rounded border border-white/5 text-xs text-slate-400 font-mono">
          {$language === 'en' ? 'No market news yet.' : 'Belum ada berita pasar.'}
        </div>
      {:else}
        <div class="grid grid-cols-1 gap-2.5">
          {#each displayedNews as item}
            <div
              class="bg-[#0A0E17] hover:bg-[#0E1422] rounded p-3.5 transition-all duration-200 group flex items-start justify-between gap-3 shadow-sm border-b border-white/5 last:border-b-0"
            >
              <div class="flex-1 min-w-0">
                <div
                  class="flex items-center gap-2 text-[10px] text-slate-400 font-mono mb-1.5 flex-wrap"
                >
                  {#if item.url || item.source_url}
                    <a
                      href={item.url || item.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-purple-500/15 hover:bg-purple-500/30 text-purple-300 hover:text-white border border-purple-500/30 hover:border-purple-400/60 font-bold uppercase tracking-wider transition-all cursor-pointer"
                      title={$t("news.publisher_article")}
                    >
                      <span
                        >{item.source_name || item.source || $t("news.bursa_feed")}</span
                      >
                      <ArrowUpRight
                        size={11}
                        class="text-purple-400 group-hover:text-purple-200"
                      />
                    </a>
                  {:else}
                    <span
                      class="px-2 py-0.5 rounded bg-purple-500/15 text-purple-300 border border-purple-500/30 font-bold uppercase tracking-wider"
                    >
                      {item.source_name || item.source || $t("news.bursa_feed")}
                    </span>
                  {/if}

                  {#if item.date}
                    <span>•</span>
                    <span
                      class="flex items-center gap-1 text-slate-300 font-mono"
                    >
                      <CalendarBlank size={11} class="text-purple-400" />
                      <span>{item.date}</span>
                    </span>
                  {/if}

                  <span>•</span>
                  <span class="flex items-center gap-1">
                    <Clock size={11} />
                    <span>{item.time || $t("news.time_just_now")}</span>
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
                    <ArrowUpRight
                      size={13}
                      class="shrink-0 text-slate-500 group-hover/link:text-purple-400 transition-colors mt-0.5"
                    />
                  </a>
                {:else}
                  <h4
                    class="text-xs md:text-sm font-semibold text-slate-200 group-hover:text-white leading-snug"
                  >
                    {item.title}
                  </h4>
                {/if}

                <!-- Efek ke Saham Langsung (Stock Effect Quote) -->
                {#if item.stock_effect}
                  <div
                    class="mt-2 text-xs text-slate-300 leading-relaxed bg-slate-950/50 p-2.5 rounded border border-slate-800/80"
                  >
                    <span class="text-emerald-400 font-medium">{$t("news.stock_effect")}</span
                    >
                    {item.stock_effect}
                  </div>
                {/if}

                <!-- Beneficiary Tickers & Affected Sectors -->
                {#if (item.beneficiary_tickers && item.beneficiary_tickers.length > 0) || (item.affected_sectors && item.affected_sectors.length > 0)}
                  <div class="mt-2 flex items-center gap-2 flex-wrap">
                    {#if item.beneficiary_tickers && item.beneficiary_tickers.length > 0}
                      <span
                        class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-500/15 border border-emerald-500/30 text-[10px] font-semibold text-emerald-300"
                      >
                        <span>{$t("news.beneficiary")}</span>
                        <span class="font-mono"
                          >{item.beneficiary_tickers
                            .slice(0, 3)
                            .map((t) => `$${t.replace(/^\$/, "")}`)
                            .join(", ")}</span
                        >
                      </span>
                    {/if}
                    {#if item.affected_sectors && item.affected_sectors.length > 0}
                      <span
                        class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-slate-800/60 border border-slate-700/60 text-[10px] text-slate-400"
                      >
                        <span>{$t("news.sector")} {item.affected_sectors.join(", ")}</span>
                      </span>
                    {/if}
                  </div>
                {/if}
              </div>

              <!-- 3-Tier Impact Badge -->
              <span
                class={`shrink-0 text-[10px] font-bold px-2 py-0.5 rounded border uppercase tracking-wider ${getImpactBadgeClass(item.impact)}`}
              >
                {formatImpact(item.impact)}
              </span>
            </div>
          {/each}
        </div>
      {/if}

      <!-- Lihat Selengkapnya Expander (3 -> up to 20 items) -->
      {#if activeNews.length > 3}
        <div class="flex justify-center pt-2">
          <button
            type="button"
            on:click={() => (showAllNews = !showAllNews)}
            class="flex items-center gap-2 px-4 py-2 rounded bg-slate-900/80 hover:bg-slate-800 border border-slate-700/80 hover:border-purple-500/40 text-xs font-medium text-slate-300 hover:text-white transition-all cursor-pointer shadow-sm"
          >
            {#if showAllNews}
              <CaretUp size={14} class="text-purple-400" />
              <span>{$t("news.show_less")}</span>
            {:else}
              <CaretDown size={14} class="text-purple-400" />
              <span>{$t("news.show_more")}</span>
            {/if}
          </button>
        </div>
      {/if}
    </div>
  </div>
</section>
