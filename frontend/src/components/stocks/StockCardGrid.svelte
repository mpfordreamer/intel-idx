<script lang="ts">
  import { t, language } from '../../lib/i18n';
  import type { StockCardItem } from '../../models/stockGrid.types';
  import StockCard from './StockCard.svelte';
  import { WarningCircle, CircleNotch, Buildings } from 'phosphor-svelte';

  export let stocks: StockCardItem[] = [];
  export let isLoading: boolean = false;
  export let page: number = 1;
  export let totalPages: number = 1;
  export let totalCount: number = 0;
  void page;
  void totalPages;
  void totalCount;
  export let selectedTicker: string = '';
  export let onSelectStock: (stock: StockCardItem) => void = () => {};
  export let onPageChange: (newPage: number) => void = () => {};
  void onPageChange;
  export let onOpenDetails: (stock: StockCardItem) => void = () => {};
  export let onOpenTopDown: () => void = () => {};
</script>

<div class="w-full relative">
  <!-- Full loading skeleton on initial cold boot when no data exists -->
  {#if isLoading && (!stocks || stocks.length === 0)}
    <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
      {#each Array(8) as _}
        <div class="bg-[#0A0E17] rounded-2xl p-5 animate-pulse h-80 flex flex-col justify-between shadow-sm">
          <div>
            <div class="flex justify-between mb-4">
              <div class="h-6 w-16 bg-slate-850 rounded"></div>
              <div class="h-6 w-12 bg-slate-850 rounded"></div>
            </div>
            <div class="h-4 w-3/4 bg-slate-850 rounded mb-2"></div>
            <div class="h-3 w-1/2 bg-slate-850 rounded mb-6"></div>
            <div class="h-8 w-1/3 bg-slate-850 rounded mb-4"></div>
          </div>
          <div class="h-10 w-full bg-slate-850 rounded-xl"></div>
        </div>
      {/each}
    </div>
  {:else if !isLoading && (!stocks || stocks.length === 0)}
    <!-- Empty state -->
    <div class="w-full py-16 text-center bg-[#0A0E17] rounded-2xl p-8 shadow-sm">
      <WarningCircle size={40} class="text-slate-600 mx-auto mb-3" />
      <h3 class="text-lg font-bold text-slate-300 mb-1">
        {$t("stocks.empty")}
      </h3>
      <p class="text-sm text-slate-400 max-w-md mx-auto">
        {$language === 'en' ? 'Try changing the market filter or use a different search keyword.' : 'Coba ganti filter pasar atau gunakan kata kunci pencarian lain.'}
      </p>
    </div>
  {:else if !stocks.some(s => s.market?.toLowerCase() === 'us')}
    <!-- AI Recommendation Header -->
    <div class="flex items-center justify-between mb-4 px-1 gap-2 flex-wrap">
      <div class="flex items-center gap-2">
        <h2 class="section-title-dashboard flex items-center gap-2">
          <span class="text-[#E1242E]" aria-hidden="true">✦</span>
          {$language === 'en' ? 'AI Recommended Stock Picks' : 'Saham Pilihan Rekomendasi AI'}
          <span class="ml-1 px-2.5 py-0.5 rounded-full bg-[#E1242E]/15 border border-[#E1242E]/30 text-[#E1242E] text-[10px] font-bold tracking-wider">
            {stocks.length} {$language === 'en' ? 'selected' : 'terpilih'}
          </span>
        </h2>
        {#if isLoading}
          <CircleNotch size={14} class="animate-spin text-[#E1242E]" />
        {/if}
      </div>

      <!-- Top-Down Macro Analysis Trigger Button -->
      <button
        type="button"
        on:click={onOpenTopDown}
        class="text-xs font-semibold px-3 py-1.5 rounded-xl bg-slate-900/90 hover:bg-slate-850 text-slate-200 border border-white/10 hover:border-white/20 transition-all flex items-center gap-1.5 shadow-sm active:scale-95 min-h-[44px] sm:min-h-[34px]"
        title={$language === 'en' ? 'View 3-tier fundamental analysis (RI Macro, IDX Sectors & Issuers)' : 'Lihat analisis fundamental 3 tingkat (Makroekonomi RI, Sektor BEI & Emiten)'}
      >
        <Buildings size={14} class="text-blue-400" aria-hidden="true" />
        <span>{$language === 'en' ? 'Top-Down Analysis' : 'Analisis Top-Down'}</span>
      </button>
    </div>

    <!-- Grid Container with smooth opacity transition -->
    <div
      class={`grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4 mb-8 transition-opacity duration-200 ${
        isLoading ? "opacity-60 pointer-events-none" : "opacity-100"
      }`}
    >
      {#each stocks as stock (`${stock.market}_${stock.ticker}`)}
        <StockCard
          {stock}
          isSelected={selectedTicker.toUpperCase() === stock.ticker.toUpperCase()}
          {onSelectStock}
          {onOpenDetails}
        />
      {/each}
    </div>
  {/if}
</div>

