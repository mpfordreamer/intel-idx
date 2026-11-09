<script lang="ts">
  import { t } from '../../lib/i18n';
  import type { StockCardItem } from '../../models/stockGrid.types';
  import StockCard from './StockCard.svelte';
  import { CaretLeft, CaretRight, WarningCircle, CircleNotch } from 'phosphor-svelte';

  export let stocks: StockCardItem[] = [];
  export let isLoading: boolean = false;
  export let page: number = 1;
  export let totalPages: number = 1;
  export let totalCount: number = 0;
  export let selectedTicker: string = '';
  export let onSelectStock: (stock: StockCardItem) => void = () => {};
  export let onPageChange: (newPage: number) => void = () => {};
  export let onOpenDetails: (stock: StockCardItem) => void = () => {};
</script>

<div class="w-full relative">
  <!-- Full loading skeleton on initial cold boot when no data exists -->
  {#if isLoading && (!stocks || stocks.length === 0)}
    <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
      {#each Array(8) as _}
        <div class="bg-slate-900/40 border border-slate-800 rounded-2xl p-5 animate-pulse h-80 flex flex-col justify-between">
          <div>
            <div class="flex justify-between mb-4">
              <div class="h-6 w-16 bg-slate-800 rounded"></div>
              <div class="h-6 w-12 bg-slate-800 rounded"></div>
            </div>
            <div class="h-4 w-3/4 bg-slate-800 rounded mb-2"></div>
            <div class="h-3 w-1/2 bg-slate-800 rounded mb-6"></div>
            <div class="h-8 w-1/3 bg-slate-800 rounded mb-4"></div>
          </div>
          <div class="h-10 w-full bg-slate-800 rounded-xl"></div>
        </div>
      {/each}
    </div>
  {:else if !isLoading && (!stocks || stocks.length === 0)}
    <!-- Empty state -->
    <div class="w-full py-16 text-center bg-slate-900/30 border border-slate-800/80 rounded-2xl p-8">
      <WarningCircle size={40} class="text-slate-600 mx-auto mb-3" />
      <h3 class="text-lg font-bold text-slate-300 mb-1">
        {$t("stocks.empty")}
      </h3>
      <p class="text-sm text-slate-500 max-w-md mx-auto">
        Coba ganti filter pasar atau gunakan kata kunci pencarian lain.
      </p>
    </div>
  {:else}
    <!-- Total count summary -->
    <div class="flex items-center justify-between text-xs text-slate-400 mb-4 px-1">
      <div class="flex items-center gap-2">
        <span>Menampilkan {stocks.length} dari {totalCount} instrumen</span>
        {#if isLoading}
          <CircleNotch size={14} class="animate-spin text-[#E1242E]" />
        {/if}
      </div>
      <span>Halaman {page} dari {totalPages || 1}</span>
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

    <!-- Pagination Controls -->
    {#if totalPages > 1}
      <div class="flex items-center justify-center gap-3 pt-4 border-t border-slate-800/80">
        <button
          type="button"
          disabled={page <= 1}
          on:click={() => onPageChange(page - 1)}
          class="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-slate-900/80 border border-slate-800 text-slate-300 hover:text-white hover:border-slate-700 disabled:opacity-40 disabled:cursor-not-allowed transition-all cursor-pointer"
        >
          <CaretLeft size={14} />
          <span>{$t("stocks.pagination.prev")}</span>
        </button>

        <span class="text-xs text-slate-400 font-mono px-3">
          {page} / {totalPages}
        </span>

        <button
          type="button"
          disabled={page >= totalPages}
          on:click={() => onPageChange(page + 1)}
          class="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-slate-900/80 border border-slate-800 text-slate-300 hover:text-white hover:border-slate-700 disabled:opacity-40 disabled:cursor-not-allowed transition-all cursor-pointer"
        >
          <span>{$t("stocks.pagination.next")}</span>
          <CaretRight size={14} />
        </button>
      </div>
    {/if}
  {/if}
</div>

