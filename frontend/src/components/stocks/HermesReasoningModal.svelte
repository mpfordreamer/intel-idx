<script lang="ts">
  import { X, Brain, ChartLineUp, Coin, Sparkle, ArrowsClockwise, Warning, Newspaper, Database } from 'phosphor-svelte';
  import { apiFetch } from '../../services/apiClient';
  import type { HermesAIStocksResponse, StockCardItem } from '../../models/stockGrid.types';

  export let isOpen: boolean = false;
  export let onClose: () => void = () => {};

  let reasoningData: HermesAIStocksResponse | null = null;
  let isLoading = false;
  let error: string | null = null;
  let wasOpen = false;

  async function fetchReasoning() {
    isLoading = true;
    error = null;
    reasoningData = null;
    try {
      const json = await apiFetch<HermesAIStocksResponse | StockCardItem[]>('/api/v1/macro/stocks/ai-recommended');
      if (Array.isArray(json)) {
        reasoningData = {
          stocks: json,
          total_recommended: json.length,
        };
      } else {
        reasoningData = json;
      }
    } catch (e: unknown) {
      error = e instanceof Error ? e.message : 'Gagal memuat data penalaran AI.';
    } finally {
      isLoading = false;
    }
  }

  $: if (typeof window !== 'undefined') {
    if (isOpen && !wasOpen) {
      wasOpen = true;
      fetchReasoning();
    } else if (!isOpen && wasOpen) {
      wasOpen = false;
    }
  }

  function handleBackdrop(e: MouseEvent) {
    if ((e.target as HTMLElement).dataset.backdrop === 'true') onClose();
  }

  function tradingStyleLabel(ts?: string | null): string {
    switch (ts) {
      case 'DAILY_TRADE': return 'DAILY TRADE';
      case 'SWING_TRADE': return 'SWING TRADE';
      case 'INVESTING': return 'INVESTING';
      default: return ts ?? '-';
    }
  }

  function tradingStyleClass(ts?: string | null): string {
    switch (ts) {
      case 'DAILY_TRADE': return 'bg-rose-500/15 text-rose-400 border-rose-500/30';
      case 'SWING_TRADE': return 'bg-sky-500/15 text-sky-400 border-sky-500/30';
      case 'INVESTING': return 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30';
      default: return 'bg-slate-700/40 text-slate-400 border-slate-700';
    }
  }

  $: timestampValue = reasoningData?.timestamp || reasoningData?.generated_at;
  $: totalSelected = reasoningData?.total_recommended ?? reasoningData?.total_selected ?? reasoningData?.stocks?.length;
  $: scannerCount = reasoningData?.fundamental_scanner_count;
  $: thinkingText = reasoningData?.cognitive_reasoning || reasoningData?.hermes_thinking;
  $: macroContext = reasoningData?.macro_regime || reasoningData?.macro_context;
  $: commodityContext = reasoningData?.commodity_signal || reasoningData?.commodity_context;
  $: ihsgContext =
    reasoningData?.ihsg_context ||
    (reasoningData?.ihsg_coverage ? `Cakupan ${reasoningData.ihsg_coverage} emiten IHSG & Scanner TradingView` : '');
  $: newsSources = Array.isArray(reasoningData?.idx_news_sources) ? reasoningData.idx_news_sources : [];
  $: newsHeadlines = Array.isArray(reasoningData?.idx_news_headlines) ? reasoningData.idx_news_headlines : [];
</script>

{#if isOpen}
  <!-- Backdrop -->
  <!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
  <div
    data-backdrop="true"
    on:click={handleBackdrop}
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4"
  >
    <!-- Modal Panel -->
    <div class="relative w-full max-w-2xl max-h-[85vh] flex flex-col bg-[#0D1420] border border-slate-700/80 rounded-2xl shadow-2xl shadow-black/60 overflow-hidden">
      <!-- Header -->
      <div class="flex items-center justify-between px-5 py-4 border-b border-slate-800/80 bg-slate-900/60 shrink-0">
        <div class="flex items-center gap-2.5">
          <div class="p-1.5 rounded-lg bg-[#E1242E]/10 border border-[#E1242E]/30">
            <Brain size={18} class="text-[#E1242E]" />
          </div>
          <div>
            <h2 class="font-outfit font-bold text-white text-base leading-tight">Transparansi Penalaran AI</h2>
            <p class="text-[11px] text-slate-500 mt-0.5">Proses kognitif kurasi saham AI</p>
          </div>
        </div>
        <button
          type="button"
          on:click={onClose}
          class="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors cursor-pointer"
          aria-label="Tutup modal"
        >
          <X size={18} />
        </button>
      </div>

      <!-- Body (scrollable) -->
      <div class="flex-1 overflow-y-auto px-5 py-4 space-y-4">
        {#if isLoading}
          <div class="flex flex-col items-center justify-center py-16 gap-3">
            <div class="w-8 h-8 border-2 border-[#E1242E] border-t-transparent rounded-full animate-spin"></div>
            <p class="text-sm text-slate-400">Memuat penalaran AI…</p>
          </div>
        {:else if error}
          <div class="flex items-start gap-3 p-4 rounded-xl bg-rose-500/10 border border-rose-500/30">
            <Warning size={18} class="text-rose-400 shrink-0 mt-0.5" />
            <div>
              <p class="text-sm font-semibold text-rose-400">Gagal Memuat</p>
              <p class="text-xs text-slate-400 mt-0.5">{error}</p>
            </div>
          </div>
        {:else if reasoningData}
          <!-- Meta Info -->
          <div class="flex items-center gap-2 text-[11px] text-slate-500 flex-wrap">
            {#if timestampValue}
              <span>🕐 {new Date(timestampValue).toLocaleString('id-ID')}</span>
            {/if}
            {#if totalSelected !== undefined}
              <span class="px-2 py-0.5 rounded-full bg-[#E1242E]/10 border border-[#E1242E]/25 text-[#E1242E] font-semibold">
                {totalSelected} saham terpilih
              </span>
            {/if}
            {#if scannerCount !== undefined && scannerCount !== null && scannerCount > 0}
              <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-500/10 border border-emerald-500/25 text-emerald-300 font-semibold">
                <Database size={11} />
                <span>{scannerCount} emiten IDX discan</span>
              </span>
            {/if}
          </div>

          <!-- Real IDX News Sources & Headlines -->
          {#if newsSources.length > 0}
            <div class="p-3 rounded-xl bg-slate-900/70 border border-slate-800/90 space-y-2">
              <div class="flex items-center gap-1.5 text-[10px] font-bold text-purple-300 uppercase tracking-wider">
                <Newspaper size={12} class="text-purple-400" />
                <span>Sumber Berita IDX Terverifikasi</span>
              </div>
              <div class="flex flex-wrap gap-1.5">
                {#each newsSources as src}
                  <span class="px-2 py-0.5 rounded-md bg-purple-500/15 border border-purple-500/30 text-[10px] font-semibold text-purple-300">
                    {src}
                  </span>
                {/each}
              </div>
              {#if newsHeadlines.length > 0}
                <ul class="pt-1.5 border-t border-slate-800/70 space-y-1">
                  {#each newsHeadlines.slice(0, 5) as hl}
                    <li class="text-[11px] text-slate-400 leading-snug flex items-start gap-1.5">
                      <span class="text-purple-400 shrink-0">•</span>
                      <span class="line-clamp-1">{hl}</span>
                    </li>
                  {/each}
                </ul>
              {/if}
            </div>
          {/if}

          <!-- Pre-Market Note -->
          {#if reasoningData.pre_market_note}
            <div class="p-3 rounded-xl bg-amber-500/10 border border-amber-500/25 text-xs text-amber-300">
              <p class="font-semibold mb-0.5">⚠️ Pre-Market Note</p>
              <p class="text-slate-300 leading-relaxed">{reasoningData.pre_market_note}</p>
            </div>
          {/if}

          <!-- Hermes Cognitive Thinking Block -->
          {#if thinkingText}
            <div class="rounded-xl border border-slate-700/80 bg-slate-950/50 overflow-hidden">
              <div class="px-3 py-2 bg-slate-800/60 border-b border-slate-700/60 flex items-center gap-2">
                <Sparkle size={13} class="text-[#E1242E]" />
                <span class="text-[11px] font-semibold text-slate-300 uppercase tracking-wider">Blok Penalaran Kognitif</span>
              </div>
              <pre class="p-3 text-[11px] text-slate-400 font-mono leading-relaxed whitespace-pre-wrap break-words max-h-48 overflow-y-auto">{thinkingText}</pre>
            </div>
          {/if}

          <!-- Context Pillars -->
          {#if macroContext || ihsgContext || commodityContext}
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
              {#if macroContext}
                <div class="p-3 rounded-xl bg-blue-500/8 border border-blue-500/20">
                  <p class="text-[10px] font-bold text-blue-400 uppercase tracking-wider mb-1">Makro</p>
                  <p class="text-[11px] text-slate-300 leading-relaxed">{macroContext}</p>
                </div>
              {/if}
              {#if ihsgContext}
                <div class="p-3 rounded-xl bg-emerald-500/8 border border-emerald-500/20">
                  <p class="text-[10px] font-bold text-emerald-400 uppercase tracking-wider mb-1">IHSG</p>
                  <p class="text-[11px] text-slate-300 leading-relaxed">{ihsgContext}</p>
                </div>
              {/if}
              {#if commodityContext}
                <div class="p-3 rounded-xl bg-amber-500/8 border border-amber-500/20">
                  <p class="text-[10px] font-bold text-amber-400 uppercase tracking-wider mb-1">Komoditas</p>
                  <p class="text-[11px] text-slate-300 leading-relaxed">{commodityContext}</p>
                </div>
              {/if}
            </div>
          {/if}

          <!-- Selected Stocks Table -->
          {#if reasoningData.stocks && reasoningData.stocks.length > 0}
            <div class="rounded-xl border border-slate-700/80 overflow-hidden">
              <div class="px-3 py-2 bg-slate-800/60 border-b border-slate-700/60 flex items-center gap-2">
                <ChartLineUp size={13} class="text-sky-400" />
                <span class="text-[11px] font-semibold text-slate-300 uppercase tracking-wider">Daftar Saham Terpilih</span>
              </div>
              <div class="divide-y divide-slate-800/60">
                {#each reasoningData.stocks as s}
                  <div class="flex items-start gap-3 px-3 py-2.5">
                    <div class="shrink-0 w-14">
                      <span class="font-mono font-extrabold text-sm text-white">{s.ticker}</span>
                    </div>
                    <div class="flex-1 min-w-0">
                      {#if s.company_name}
                        <p class="text-[11px] font-medium text-slate-200 truncate">{s.company_name}</p>
                      {/if}
                      {#if s.primary_catalyst}
                        <p class="text-[10px] text-sky-300/90 mt-0.5 line-clamp-2 flex items-start gap-1">
                          <ArrowsClockwise size={10} class="text-sky-400 shrink-0 mt-0.5" />
                          <span>{s.primary_catalyst}</span>
                        </p>
                      {/if}
                      {#if s.hermes_reasoning}
                        <p class="text-[10px] text-slate-400 mt-1 leading-relaxed">{s.hermes_reasoning}</p>
                      {/if}
                    </div>
                    <div class="shrink-0 flex flex-col items-end gap-1">
                      {#if s.trading_style}
                        <span class={`text-[9px] font-bold px-1.5 py-0.5 rounded border ${tradingStyleClass(s.trading_style)}`}>
                          {tradingStyleLabel(s.trading_style)}
                        </span>
                      {/if}
                      {#if s.is_jumbo_dividend}
                        <span class="text-[9px] font-bold px-1.5 py-0.5 rounded border bg-yellow-500/15 text-yellow-300 border-yellow-500/30 flex items-center gap-1">
                          <Coin size={9} />
                          Jumbo Div
                        </span>
                      {/if}
                    </div>
                  </div>
                {/each}
              </div>
            </div>
          {/if}
        {/if}
      </div>

      <!-- Footer -->
      <div class="shrink-0 px-5 py-3 border-t border-slate-800/80 bg-slate-900/40 flex items-center justify-between">
        <p class="text-[10px] text-slate-600">Penalaran bersifat informatif, bukan saran investasi.</p>
        <button
          type="button"
          on:click={onClose}
          class="px-4 py-1.5 rounded-lg text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 hover:text-white border border-slate-700 hover:border-slate-600 transition-all cursor-pointer"
        >
          Tutup
        </button>
      </div>
    </div>
  </div>
{/if}
