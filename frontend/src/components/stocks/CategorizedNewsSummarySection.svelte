<script lang="ts">
  import { language } from '../../lib/i18n';
  import { ArrowUpRight, Newspaper } from 'phosphor-svelte';

  export let digests: any[] = [];
  export let isLoading: boolean = false;

  let selectedCategory: string = 'ALL';

  $: visibleDigests =
    selectedCategory === 'ALL'
      ? digests
      : digests.filter((d) => d.category === selectedCategory);

  function getSentimentBadgeClass(sentiment: string): string {
    const s = String(sentiment || 'NEUTRAL').toUpperCase();
    if (s === 'BULLISH') return 'bg-emerald-500/10 text-emerald-300 border-emerald-500/25';
    if (s === 'BEARISH') return 'bg-rose-500/10 text-rose-300 border-rose-500/25';
    return 'bg-slate-800/80 text-slate-300 border-white/10';
  }
</script>

<section class="bg-[#0A0E17] border border-white/5 rounded-2xl p-5 sm:p-6 shadow-xl font-inter mt-6">
  <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 mb-5 border-b border-white/5">
    <div class="flex items-center gap-3">
      <div class="w-9 h-9 rounded-xl bg-slate-900 border border-white/10 flex items-center justify-center text-amber-400 shrink-0">
        <Newspaper size={18} />
      </div>
      <div>
        <h2 class="text-base sm:text-lg font-outfit font-bold text-white tracking-tight">
          {$language === 'en'
            ? 'Hermes News Classification & Summary'
            : 'Klasifikasi & Ringkasan Berita Lintas Pasar'}
        </h2>
        <p class="text-xs text-slate-400 mt-0.5">
          {$language === 'en'
            ? 'Concise sector digests across Indonesian Macro, US Macro, Global Macro, Gold, Silver, and Crypto.'
            : 'Ringkasan padat lintas kategori Makro Indonesia, Makro AS, Makro Global, Emas, Perak, dan Kripto.'}
        </p>
      </div>
    </div>

    <div class="flex flex-wrap items-center gap-1.5">
      <button
        type="button"
        on:click={() => (selectedCategory = 'ALL')}
        class={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition-all cursor-pointer ${
          selectedCategory === 'ALL'
            ? 'bg-[#E1242E] text-white border-[#E1242E]'
            : 'bg-slate-950/80 text-slate-400 border-white/5 hover:text-white'
        }`}
      >
        {$language === 'en' ? 'All' : 'Semua'}
      </button>
      {#each digests as d}
        <button
          type="button"
          on:click={() => (selectedCategory = d.category)}
          class={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition-all cursor-pointer ${
            selectedCategory === d.category
              ? 'bg-[#E1242E] text-white border-[#E1242E]'
              : 'bg-slate-950/80 text-slate-400 border-white/5 hover:text-white'
          }`}
        >
          {$language === 'en' ? d.label_en : d.label_id}
        </button>
      {/each}
    </div>
  </div>

  {#if isLoading && digests.length === 0}
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {#each Array(6) as _}
        <div class="h-44 rounded-xl bg-[#060911]/80 border border-white/5 animate-pulse"></div>
      {/each}
    </div>
  {:else if visibleDigests.length === 0}
    <div class="rounded-xl bg-[#060911]/80 border border-white/5 p-6 text-center text-xs text-slate-400">
      {$language === 'en'
        ? 'Synchronizing latest market news digests...'
        : 'Sedang menyinkronkan klasifikasi berita terbaru...'}
    </div>
  {:else}
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {#each visibleDigests as digest}
        <article class="bg-[#060911]/85 border border-white/5 rounded-xl p-4 flex flex-col justify-between gap-3">
          <div>
            <div class="flex items-center justify-between gap-2 mb-2.5">
              <h3 class="text-sm font-outfit font-bold text-white tracking-tight">
                {$language === 'en' ? digest.label_en : digest.label_id}
              </h3>
              <span class={`text-[10px] font-mono font-bold px-2 py-0.5 rounded-lg border ${getSentimentBadgeClass(digest.sentiment_class)}`}>
                {digest.sentiment_class}
              </span>
            </div>

            <p class="text-xs text-slate-300 leading-relaxed mb-3">
              {$language === 'en' ? digest.summary_en : digest.summary_id}
            </p>
          </div>

          {#if digest.articles && digest.articles.length > 0}
            <ul class="space-y-2 border-t border-white/5 pt-2.5">
              {#each digest.articles.slice(0, 3) as art}
                <li>
                  {#if art.url}
                    <a
                      href={art.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      class="group flex items-start justify-between gap-2 text-[11px] text-slate-400 hover:text-white transition-colors"
                    >
                      <span class="line-clamp-2 leading-snug">{art.title}</span>
                      <ArrowUpRight size={13} class="shrink-0 mt-0.5 text-slate-500 group-hover:text-amber-400" />
                    </a>
                  {:else}
                    <div class="text-[11px] text-slate-400 line-clamp-2 leading-snug">
                      {art.title}
                    </div>
                  {/if}
                  <div class="text-[10px] font-mono text-slate-500 mt-0.5">
                    {art.source}
                  </div>
                </li>
              {/each}
            </ul>
          {:else}
            <div class="text-[11px] text-slate-500 border-t border-white/5 pt-2.5">
              {$language === 'en' ? 'Monitoring latest headlines.' : 'Memantau rilis berita terbaru.'}
            </div>
          {/if}
        </article>
      {/each}
    </div>
  {/if}
</section>
