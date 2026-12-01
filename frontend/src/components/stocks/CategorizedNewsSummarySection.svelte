<script lang="ts">
  import { language } from '../../lib/i18n';
  import { ArrowUpRight, Bank, GlobeHemisphereWest } from 'phosphor-svelte';

  export let digests: any[] = [];
  export let isLoading: boolean = false;
  export let gridColumns: 1 | 2 | 3 = 3;
  export let compact: boolean = false;

  let selectedCategory: string = 'ALL';

  const CATEGORY_LOGO: Record<string, string> = {
    INDONESIAN_MACRO: '/assets/logos/idx-logo.webp',
    US_MACRO: '/assets/logos/snp500-logo.webp',
    GOLD: '/assets/logos/xau.webp',
    SILVER: '/assets/logos/cme-group.webp',
    CRYPTO: '/assets/logos/btc.webp',
  };

  $: visibleDigests =
    selectedCategory === 'ALL'
      ? digests
      : digests.filter((d) => d.category === selectedCategory);

  $: gridColsClass =
    gridColumns === 1
      ? 'grid-cols-1'
      : gridColumns === 2
      ? 'grid-cols-1 md:grid-cols-2'
      : 'grid-cols-1 md:grid-cols-2 lg:grid-cols-3';

  function getSentimentBadgeClass(sentiment: string): string {
    const s = String(sentiment || 'NEUTRAL').toUpperCase();
    if (s === 'BULLISH') return 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30';
    if (s === 'BEARISH') return 'bg-rose-500/10 text-rose-300 border-rose-500/30';
    return 'bg-slate-800/80 text-slate-300 border-white/10';
  }
</script>

<section class={`bg-[#0A0E17] border border-white/10 rounded-md shadow-xl font-inter ${compact ? 'p-3.5 sm:p-4' : 'p-4 sm:p-5'}`}>
  <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 pb-3 mb-4 border-b border-white/10">
    <div class="flex items-center gap-2.5">
      <div class="w-7 h-7 rounded bg-[#060911] border border-white/10 flex items-center justify-center text-amber-400 shrink-0">
        <GlobeHemisphereWest size={15} weight="bold" />
      </div>
      <h2 class="text-sm sm:text-base font-outfit font-bold text-white tracking-tight">
        {$language === 'en' ? 'Market News Classification' : 'Klasifikasi Berita Pasar'}
      </h2>
    </div>

    <div class="flex flex-wrap items-center gap-1">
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
      {#each digests as d}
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
  </div>

  {#if isLoading && digests.length === 0}
    <div class={`grid ${gridColsClass} gap-3`}>
      {#each Array(6) as _}
        <div class="h-32 rounded bg-[#060911] border border-white/10 animate-pulse"></div>
      {/each}
    </div>
  {:else if visibleDigests.length === 0}
    <div class="rounded bg-[#060911] border border-white/10 p-4 text-center text-xs font-mono text-slate-400">
      {$language === 'en' ? 'No classified news available yet.' : 'Belum ada berita terklasifikasi.'}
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
              <span class={`text-[10px] font-mono font-bold px-1.5 py-0.5 rounded border shrink-0 ${getSentimentBadgeClass(digest.sentiment_class)}`}>
                {digest.sentiment_class}
              </span>
            </div>

            <div class="text-[11px] text-slate-300 font-mono truncate bg-[#0A0E17] border border-white/5 rounded px-2 py-1">
              {$language === 'en' ? digest.summary_en : digest.summary_id}
            </div>
          </div>

          {#if digest.articles && digest.articles.length > 0}
            <ul class="divide-y divide-white/5 border-t border-white/10 pt-1.5">
              {#each digest.articles.slice(0, 3) as art}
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
                      <span class="text-[10px] font-mono text-slate-500 shrink-0 flex items-center gap-0.5">
                        {art.source}
                        <ArrowUpRight size={11} class="text-slate-500" />
                      </span>
                    {:else}
                      <span class="text-slate-300 line-clamp-1 flex-1" title={art.title}>{art.title}</span>
                      <span class="text-[10px] font-mono text-slate-500 shrink-0">{art.source}</span>
                    {/if}
                  </div>
                </li>
              {/each}
            </ul>
          {:else}
            <div class="text-[10px] font-mono text-slate-500 border-t border-white/10 pt-2">
              {$language === 'en' ? 'Monitoring headlines' : 'Memantau rilis berita'}
            </div>
          {/if}
        </article>
      {/each}
    </div>
  {/if}
</section>
