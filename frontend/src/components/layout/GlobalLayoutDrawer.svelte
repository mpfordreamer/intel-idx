<script lang="ts">
  import { SlidersHorizontal, ArrowsClockwise, X } from 'phosphor-svelte';
  import { language } from '$lib/i18n';
  import {
    layoutPrefs,
    showLayoutDrawer,
    type GridColumnCount
  } from '$lib/stores/layoutPreferences';

  export let showAssetColumns: boolean = true;
  export let showNewsColumns: boolean = false;
  export let buttonClass: string = 'w-8 h-8';

  const COLUMN_OPTIONS: GridColumnCount[] = [1, 2, 3];
  let menuContainer: HTMLElement | null = null;

  function toggleMenu(e: MouseEvent) {
    e.stopPropagation();
    showLayoutDrawer.update((v) => !v);
  }

  function closeDrawer() {
    showLayoutDrawer.set(false);
  }

  function handleWindowClick(e: MouseEvent) {
    if ($showLayoutDrawer && menuContainer && !menuContainer.contains(e.target as Node)) {
      closeDrawer();
    }
  }

  function handleWindowKeydown(e: KeyboardEvent) {
    if ($showLayoutDrawer && e.key === 'Escape') {
      closeDrawer();
    }
  }
</script>

<svelte:window on:click={handleWindowClick} on:keydown={handleWindowKeydown} />

<div class="relative inline-block font-inter" bind:this={menuContainer}>
  <button
    type="button"
    on:click={toggleMenu}
    aria-label={$language === 'en' ? 'Grid Settings' : 'Atur Grid'}
    aria-expanded={$showLayoutDrawer}
    title={$language === 'en' ? 'Grid Settings' : 'Atur Grid'}
    class="{buttonClass} rounded flex items-center justify-center border transition-colors cursor-pointer {$showLayoutDrawer
      ? 'bg-[#E1242E] text-white border-[#E1242E]'
      : 'bg-slate-900/90 text-slate-300 hover:text-white hover:bg-slate-800 border-white/10'}"
  >
    <SlidersHorizontal size={15} />
  </button>

  {#if $showLayoutDrawer}
    <div
      role="dialog"
      aria-label={$language === 'en' ? 'Grid Settings' : 'Atur Grid'}
      on:click|stopPropagation
      on:keydown|stopPropagation
      tabindex="-1"
      class="absolute right-0 top-full mt-2 w-64 max-w-[calc(100vw-2rem)] z-40 bg-[#0A0E17] border border-white/15 rounded-xl shadow-2xl p-3 space-y-2.5"
    >
      <div class="flex items-center justify-between pb-2 border-b border-white/10">
        <span class="text-xs font-outfit font-bold text-white">
          {$language === 'en' ? 'Grid' : 'Atur Grid'}
        </span>
        <div class="flex items-center gap-1.5">
          <button
            type="button"
            on:click={() => layoutPrefs.reset()}
            aria-label="Reset"
            title="Reset"
            class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[#060911] hover:bg-slate-800 border border-white/10 text-[11px] font-medium text-slate-300 hover:text-white transition-colors cursor-pointer"
          >
            <ArrowsClockwise size={11} />
            <span>Reset</span>
          </button>
          <button
            type="button"
            on:click={closeDrawer}
            aria-label={$language === 'en' ? 'Close' : 'Tutup'}
            class="w-6 h-6 rounded flex items-center justify-center bg-[#060911] hover:bg-slate-800 border border-white/10 text-slate-400 hover:text-white transition-colors cursor-pointer"
          >
            <X size={12} />
          </button>
        </div>
      </div>

      {#if showAssetColumns}
        <div class="flex items-center justify-between gap-2">
          <span class="text-xs text-slate-300 font-medium">
            {$language === 'en' ? 'Columns' : 'Kolom'}
          </span>
          <div class="flex items-center gap-1">
            {#each COLUMN_OPTIONS as cols}
              <button
                type="button"
                on:click={() => layoutPrefs.setAssetColumns(cols)}
                aria-label={`${cols} ${$language === 'en' ? 'columns' : 'kolom'}`}
                class="w-7 h-7 rounded text-xs font-mono tabular-nums font-bold border transition-colors cursor-pointer {$layoutPrefs.assetColumns === cols
                  ? 'bg-[#E1242E] text-white border-[#E1242E]'
                  : 'bg-[#060911] text-slate-300 border-white/10 hover:text-white'}"
              >
                {cols}
              </button>
            {/each}
          </div>
        </div>
      {/if}

      {#if showNewsColumns}
        <div class="flex items-center justify-between gap-2">
          <span class="text-xs text-slate-300 font-medium">
            {$language === 'en' ? 'News' : 'Berita'}
          </span>
          <div class="flex items-center gap-1">
            {#each COLUMN_OPTIONS as cols}
              <button
                type="button"
                on:click={() => layoutPrefs.setNewsColumns(cols)}
                aria-label={`${cols} ${$language === 'en' ? 'news columns' : 'kolom berita'}`}
                class="w-7 h-7 rounded text-xs font-mono tabular-nums font-bold border transition-colors cursor-pointer {$layoutPrefs.newsColumns === cols
                  ? 'bg-[#E1242E] text-white border-[#E1242E]'
                  : 'bg-[#060911] text-slate-300 border-white/10 hover:text-white'}"
              >
                {cols}
              </button>
            {/each}
          </div>
        </div>
      {/if}

      <div class="flex items-center justify-between gap-2">
        <span class="text-xs text-slate-300 font-medium">
          {$language === 'en' ? 'View' : 'Tampilan'}
        </span>
        <div class="flex items-center gap-1">
          <button
            type="button"
            on:click={() => {
              if ($layoutPrefs.compact) layoutPrefs.toggleCompact();
            }}
            class="px-2.5 h-7 rounded text-[11px] font-medium border transition-colors cursor-pointer {!$layoutPrefs.compact
              ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
              : 'bg-[#060911] text-slate-300 border-white/10 hover:text-white'}"
          >
            {$language === 'en' ? 'Standard' : 'Standar'}
          </button>
          <button
            type="button"
            on:click={() => {
              if (!$layoutPrefs.compact) layoutPrefs.toggleCompact();
            }}
            class="px-2.5 h-7 rounded text-[11px] font-medium border transition-colors cursor-pointer {$layoutPrefs.compact
              ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
              : 'bg-[#060911] text-slate-300 border-white/10 hover:text-white'}"
          >
            {$language === 'en' ? 'Compact' : 'Ringkas'}
          </button>
        </div>
      </div>
    </div>
  {/if}
</div>
