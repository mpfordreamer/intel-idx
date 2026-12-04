<script lang="ts">
  import { onMount } from 'svelte';
  import { language } from '../../lib/i18n';
  import { formatCleanLabel, formatRelativeTime } from '../../lib/utils/format';
  import { apiFetchSWR, getSyncCache } from '../../services/apiClient';
  import { ArrowRight, ArrowUpRight, Bank, Clock, GlobeHemisphereWest, Newspaper } from 'phosphor-svelte';

  export let digests: any[] = [];
  export let isLoading: boolean = false;
  export let gridColumns: 1 | 2 | 3 = 2;
  export let compact: boolean = false;
  export let embeddedMode: boolean = true;

  let selectedCategory: string = 'ALL';
  let sharedFeedNews: any[] = [];

  const CATEGORY_LOGO: Record<string, string> = {
    INDONESIAN_MACRO: '/assets/logos/idx-logo.webp',
    US_MACRO: '/assets/logos/snp500-logo.webp',
    GOLD: '/assets/logos/xau.webp',
    SILVER: '/assets/logos/cme-group.webp',
    CRYPTO: '/assets/logos/btc.webp',
  };

  function classifyCategoryKey(title: string, fallbackCat: string): string {
    const low = String(title || '').toLowerCase();
    if (low.includes('silver') || low.includes('perak') || low.includes('xag') || low.includes('platinum') || low.includes('copper')) {
      return 'SILVER';
    }
    if (low.includes('gold') || low.includes('emas') || low.includes('xau') || low.includes('bullion') || low.includes('logam mulia')) {
      return 'GOLD';
    }
    if (low.includes('bitcoin') || low.includes('btc') || low.includes('crypto') || low.includes('kripto') || low.includes('ethereum')) {
      return 'CRYPTO';
    }
    if (
      fallbackCat === 'INDONESIAN_MACRO' ||
      low.includes('ihsg') ||
      low.includes('rupiah') ||
      low.includes('bi-rate') ||
      low.includes('sbn') ||
      low.includes('bei') ||
      low.includes('indonesia')
    ) {
      return 'INDONESIAN_MACRO';
    }
    if (
      fallbackCat === 'US_MACRO' ||
      low.includes('fed') ||
      low.includes('wall street') ||
      low.includes('s&p') ||
      low.includes('nasdaq') ||
      low.includes('treasury')
    ) {
      return 'US_MACRO';
    }
    return 'GLOBAL_MACRO';
  }

  function detectCategoryBadge(catKey: string): { labelId: string; labelEn: string; cls: string } {
    switch (catKey) {
      case 'SILVER':
        return { labelId: 'Perak', labelEn: 'Silver', cls: 'bg-slate-700/60 text-slate-200 border-white/15' };
      case 'GOLD':
        return { labelId: 'Emas', labelEn: 'Gold', cls: 'bg-amber-500/15 text-amber-300 border-amber-500/30' };
      case 'CRYPTO':
        return { labelId: 'Kripto', labelEn: 'Crypto', cls: 'bg-orange-500/15 text-orange-300 border-orange-500/30' };
      case 'INDONESIAN_MACRO':
        return { labelId: 'Saham IDX', labelEn: 'IDX Market', cls: 'bg-[#E1242E]/15 text-rose-300 border-[#E1242E]/35' };
      case 'US_MACRO':
        return { labelId: 'Saham US', labelEn: 'US Market', cls: 'bg-sky-500/15 text-sky-300 border-sky-500/35' };
      default:
        return { labelId: 'Makro Global', labelEn: 'Global Macro', cls: 'bg-cyan-500/10 text-cyan-300 border-cyan-500/30' };
    }
  }

  function pushUnique(map: Map<string, any>, raw: any, defaultCat: string) {
    const title = String(raw?.title || '').trim();
    if (!title) return;
    const key = title.toLowerCase();
    if (map.has(key)) return;
    const published = raw?.published_at || raw?.publication_date || raw?.date || raw?.time || '';
    const parsedTs = Date.parse(String(published)) || 0;
    const catKey = classifyCategoryKey(title, defaultCat);
    const badge = detectCategoryBadge(catKey);
    map.set(key, {
      title,
      source: formatCleanLabel(raw?.source || raw?.source_name, 'Market Feed'),
      url: String(raw?.url || raw?.source_url || raw?.link || '').trim(),
      published_at: String(published),
      sort_ts: parsedTs,
      catKey,
      badge,
    });
  }

  const NEWS_CACHE_MAX_AGE_MS = 24 * 60 * 60 * 1000;
  const NEWS_MIN_REVALIDATE_MS = 60 * 1000;

  async function hydrateFromExistingPageEndpoints() {
    const merged = new Map<string, any>();

    const endpoints: Array<{ url: string; cat: string; extract: (d: any) => any[] }> = [
      { url: '/api/v1/news/feed?market=macro&limit=25', cat: 'GLOBAL_MACRO', extract: (d) => d?.news || [] },
      { url: '/api/v1/idx/news?limit=20', cat: 'INDONESIAN_MACRO', extract: (d) => d?.news || [] },
      { url: '/api/v1/us/news', cat: 'US_MACRO', extract: (d) => Object.values(d || {}).flat() },
      { url: '/api/v1/news/feed?market=xau&limit=15', cat: 'GOLD', extract: (d) => d?.news || [] },
      { url: '/api/v1/crypto/btc/news', cat: 'CRYPTO', extract: (d) => Object.values(d || {}).flat() },
    ];

    for (const ep of endpoints) {
      const cached = getSyncCache<any>(ep.url, NEWS_CACHE_MAX_AGE_MS);
      if (cached) {
        for (const item of ep.extract(cached)) pushUnique(merged, item, ep.cat);
      }
    }
    if (merged.size > 0) {
      sharedFeedNews = Array.from(merged.values()).sort((a, b) => b.sort_ts - a.sort_ts);
    }

    await Promise.allSettled(
      endpoints.map((ep) =>
        apiFetchSWR<any>(ep.url, {
          forceRefresh: false,
          maxAgeMs: NEWS_CACHE_MAX_AGE_MS,
          minRevalidateIntervalMs: NEWS_MIN_REVALIDATE_MS,
        }).then((val) => {
          if (!val) return;
          for (const item of ep.extract(val)) {
            pushUnique(merged, item, ep.cat);
          }
          sharedFeedNews = Array.from(merged.values()).sort((a, b) => b.sort_ts - a.sort_ts);
        }),
      ),
    );
  }

  onMount(() => {
    hydrateFromExistingPageEndpoints();
  });

  $: latestStream = (() => {
    const map = new Map<string, any>();
    for (const item of sharedFeedNews) {
      map.set(item.title.toLowerCase(), item);
    }
    for (const d of digests || []) {
      for (const art of d.articles || []) {
        pushUnique(map, art, d.category);
      }
    }
    return Array.from(map.values())
      .sort((a, b) => b.sort_ts - a.sort_ts)
      .slice(0, embeddedMode ? 8 : 15);
  })();

  $: hydratedDigests = (digests || []).map((d) => {
    const backendArts = Array.isArray(d.articles) ? d.articles : [];
    const matchingShared = sharedFeedNews.filter((it) => {
      if (d.category === 'SILVER') {
        return it.catKey === 'SILVER' || it.catKey === 'GOLD';
      }
      return it.catKey === d.category;
    });

    const combinedMap = new Map<string, any>();
    for (const a of backendArts) {
      if (a?.title) {
        combinedMap.set(a.title.toLowerCase(), {
          ...a,
          url: String(a.url || a.source_url || a.link || '').trim(),
          source: formatCleanLabel(a.source, 'Market Feed'),
        });
      }
    }
    for (const s of matchingShared) {
      if (!combinedMap.has(s.title.toLowerCase())) {
        combinedMap.set(s.title.toLowerCase(), {
          title: s.title,
          source: formatCleanLabel(s.source, 'Market Feed'),
          url: s.url,
          published_at: s.published_at,
        });
      }
    }
    const articles = Array.from(combinedMap.values()).slice(0, embeddedMode ? 4 : 7);

    const isPlaceholderEn = !d.summary_en || String(d.summary_en).includes('No fresh');
    const isPlaceholderId = !d.summary_id || String(d.summary_id).includes('Belum ada berita');
    const topTitles = articles.slice(0, 2).map((x: any) => x.title).join('; ');

    return {
      ...d,
      articles,
      summary_en: formatCleanLabel(isPlaceholderEn && topTitles ? `Key ${d.label_en} headlines: ${topTitles}.` : d.summary_en),
      summary_id: formatCleanLabel(isPlaceholderId && topTitles ? `Sorotan ${d.label_id}: ${topTitles}.` : d.summary_id),
    };
  });

  $: visibleDigests =
    selectedCategory === 'ALL'
      ? hydratedDigests
      : hydratedDigests.filter((d) => d.category === selectedCategory);

  $: gridColsClass =
    gridColumns === 1
      ? 'grid-cols-1'
      : gridColumns === 2
      ? 'grid-cols-1 md:grid-cols-2'
      : 'grid-cols-1 md:grid-cols-2 lg:grid-cols-3';

  function getSentimentBadgeClass(sentiment: string): string {
    const s = String(sentiment || 'NEUTRAL').toUpperCase();
    if (s === 'BULLISH') return 'bg-emerald-500/20 text-emerald-300 border-emerald-500/45';
    if (s === 'BEARISH') return 'bg-rose-500/20 text-rose-300 border-rose-500/45';
    return 'bg-slate-700/50 text-slate-200 border-slate-500/40';
  }
</script>

<div class="space-y-3 font-inter">
  <h2 class="section-title-dashboard flex items-center gap-2">
    <Newspaper size={20} weight="bold" class="text-[#E1242E] shrink-0" />
    <span>{$language === 'en' ? 'Market News & Analysis' : 'Berita & Analisis Pasar'}</span>
  </h2>

  <section class={`bg-[#0A0E17] border border-white/10 rounded shadow-xl ${compact ? 'p-3.5 sm:p-4' : 'p-4 sm:p-5'}`}>
    <div class="flex flex-wrap items-center justify-between gap-2 pb-3 mb-4 border-b border-white/10">
      <div class="flex flex-wrap items-center gap-1.5">
        <button
          type="button"
          on:click={() => (selectedCategory = 'ALL')}
          class={`px-2.5 py-1 rounded text-[11px] font-semibold border transition-colors cursor-pointer ${
            selectedCategory === 'ALL'
              ? 'bg-[#E1242E] text-white border-[#E1242E]'
              : 'bg-[#060911] text-slate-400 border-white/10 hover:text-white'
          }`}
        >
          {$language === 'en' ? 'All' : 'Semua'}
        </button>
        {#each hydratedDigests as d}
          <button
            type="button"
            on:click={() => (selectedCategory = d.category)}
            class={`px-2.5 py-1 rounded text-[11px] font-semibold border transition-colors cursor-pointer ${
              selectedCategory === d.category
                ? 'bg-[#E1242E] text-white border-[#E1242E]'
                : 'bg-[#060911] text-slate-400 border-white/10 hover:text-white'
            }`}
          >
            {$language === 'en' ? d.label_en : d.label_id}
          </button>
        {/each}
      </div>

      {#if embeddedMode}
        <a
          href="/news"
          aria-label={$language === 'en' ? 'Open full Market News page' : 'Buka halaman Berita & Analisis Pasar'}
          title={$language === 'en' ? 'Open full Market News page' : 'Buka halaman Berita & Analisis Pasar'}
          class="inline-flex items-center gap-1 px-2.5 py-1 rounded text-[11px] font-semibold bg-[#060911] hover:bg-slate-800 text-slate-200 hover:text-white border border-white/15 transition-colors cursor-pointer shrink-0"
        >
          <span>{$language === 'en' ? 'Full Page' : 'Halaman Berita'}</span>
          <ArrowRight size={13} />
        </a>
      {/if}
    </div>

  <div class="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
    <div class="order-1 xl:order-2 xl:col-span-8">
      {#if isLoading && hydratedDigests.length === 0}
        <div class={`grid ${gridColsClass} gap-3`}>
          {#each Array(4) as _}
            <div class="h-36 rounded bg-[#060911] border border-white/10 animate-pulse"></div>
          {/each}
        </div>
      {:else if visibleDigests.length === 0}
        <div class="rounded bg-[#060911] border border-white/10 p-4 text-center text-xs text-slate-400">
          {$language === 'en' ? 'No classified news available yet.' : 'Belum ada ringkasan kategori berita.'}
        </div>
      {:else}
        <div class={`grid ${gridColsClass} gap-3`}>
          {#each visibleDigests as digest}
            {@const logoSrc = CATEGORY_LOGO[digest.category]}
            <article class={`bg-[#060911] border border-white/10 rounded flex flex-col justify-between gap-2.5 ${compact ? 'p-3' : 'p-3.5'}`}>
              <div>
                <div class="flex items-center justify-between gap-2 mb-2">
                  <div class="flex items-center gap-2 min-w-0">
                    {#if logoSrc}
                      <img
                        src={logoSrc}
                        alt={digest.label_en}
                        class="w-6 h-6 rounded bg-[#0A0E17] border border-white/10 p-0.5 object-contain shrink-0"
                      />
                    {:else if digest.category === 'GLOBAL_MACRO'}
                      <div class="w-6 h-6 rounded bg-[#0A0E17] border border-white/10 flex items-center justify-center text-sky-400 shrink-0">
                        <GlobeHemisphereWest size={14} weight="bold" />
                      </div>
                    {:else}
                      <div class="w-6 h-6 rounded bg-[#0A0E17] border border-white/10 flex items-center justify-center text-slate-300 shrink-0">
                        <Bank size={14} weight="bold" />
                      </div>
                    {/if}
                    <h3 class="text-xs sm:text-sm font-outfit font-bold text-white tracking-tight truncate">
                      {$language === 'en' ? digest.label_en : digest.label_id}
                    </h3>
                  </div>
                  <span class={`text-[10px] font-bold px-1.5 py-0.5 rounded border shrink-0 uppercase tracking-wide ${getSentimentBadgeClass(digest.sentiment_class)}`}>
                    {formatCleanLabel(digest.sentiment_class)}
                  </span>
                </div>

                <div class="text-xs text-slate-300 bg-[#0A0E17] border border-white/5 rounded p-2 leading-relaxed">
                  {$language === 'en' ? digest.summary_en : digest.summary_id}
                </div>
              </div>

              {#if digest.articles && digest.articles.length > 0}
                <ul class="divide-y divide-white/5 border-t border-white/10 pt-1.5">
                  {#each digest.articles.slice(0, embeddedMode ? 3 : 6) as art}
                    <li class="py-1.5 first:pt-1 last:pb-0">
                      <div class="flex items-start justify-between gap-2 text-[11px]">
                        {#if art.url}
                          <a
                            href={art.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            class="text-slate-300 hover:text-white transition-colors line-clamp-1 flex-1"
                            title={art.title}
                          >
                            {art.title}
                          </a>
                          <a
                            href={art.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            aria-label={`${formatCleanLabel(art.source)} - ${art.title}`}
                            title={formatCleanLabel(art.source)}
                            class="text-[10px] font-medium text-slate-400 hover:text-white hover:underline shrink-0 flex items-center gap-0.5 cursor-pointer transition-colors"
                          >
                            <span>{formatCleanLabel(art.source)}</span>
                            <ArrowUpRight size={11} class="text-slate-400" />
                          </a>
                        {:else}
                          <span class="text-slate-300 line-clamp-1 flex-1" title={art.title}>{art.title}</span>
                          <span class="text-[10px] font-medium text-slate-400 shrink-0">{formatCleanLabel(art.source)}</span>
                        {/if}
                      </div>
                    </li>
                  {/each}
                </ul>
              {:else}
                <div class="text-[10px] text-slate-500 border-t border-white/10 pt-2">
                  {$language === 'en' ? 'Synchronizing shared market feeds...' : 'Menyinkronkan berita pasar...'}
                </div>
              {/if}
            </article>
          {/each}
        </div>
      {/if}
    </div>

    <div class="order-2 xl:order-1 xl:col-span-4 bg-[#060911] border border-white/10 rounded p-3.5">
      <div class="flex items-center justify-between pb-2.5 mb-2 border-b border-white/10">
        <span class="text-xs font-outfit font-bold uppercase tracking-wider text-white flex items-center gap-1.5">
          <span class="w-2 h-2 rounded-full bg-[#E1242E]"></span>
          {$language === 'en' ? 'Latest News' : 'Berita Terbaru'}
        </span>
        <span class="text-[10px] text-slate-400">
          <span class="font-mono tabular-nums">{latestStream.length}</span> {$language === 'en' ? 'items' : 'berita'}
        </span>
      </div>

      {#if isLoading && latestStream.length === 0}
        <div class="space-y-2.5 py-2">
          {#each Array(6) as _}
            <div class="h-12 rounded bg-[#0A0E17] border border-white/5 animate-pulse"></div>
          {/each}
        </div>
      {:else if latestStream.length === 0}
        <div class="py-6 text-center text-xs text-slate-400">
          {$language === 'en' ? 'Awaiting latest feed headlines.' : 'Menunggu berita terbaru dari pasar.'}
        </div>
      {:else}
        <ul class="divide-y divide-white/10">
          {#each latestStream as news}
            <li class="py-2.5 first:pt-1 last:pb-1">
              <div class="flex items-center justify-between gap-2 mb-1">
                <span class={`px-1.5 py-0.5 rounded text-[9px] font-bold border uppercase tracking-wide ${news.badge.cls}`}>
                  {$language === 'en' ? news.badge.labelEn : news.badge.labelId}
                </span>
                <span class="text-[10px] font-mono tabular-nums text-slate-500 flex items-center gap-1 shrink-0">
                  <Clock size={10} />
                  {formatRelativeTime(news.published_at, $language)}
                </span>
              </div>
              {#if news.url}
                <a
                  href={news.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  class="text-xs font-semibold text-slate-200 hover:text-white leading-snug line-clamp-2 flex items-start justify-between gap-1.5 group"
                >
                  <span>{news.title}</span>
                  <ArrowUpRight size={12} class="text-slate-500 group-hover:text-white shrink-0 mt-0.5" />
                </a>
                <a
                  href={news.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  class="inline-flex items-center gap-1 text-[10px] font-medium text-slate-500 hover:text-white hover:underline mt-1 cursor-pointer transition-colors"
                >
                  <span>{formatCleanLabel(news.source)}</span>
                  <ArrowUpRight size={10} />
                </a>
              {:else}
                <div class="text-xs font-semibold text-slate-200 leading-snug line-clamp-2">{news.title}</div>
                <div class="text-[10px] font-medium text-slate-500 mt-1">{formatCleanLabel(news.source)}</div>
              {/if}
            </li>
          {/each}
        </ul>
      {/if}
    </div>
  </div>
</section>
</div>
