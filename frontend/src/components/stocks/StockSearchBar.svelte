<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { t, language } from '../../lib/i18n';
  import { MagnifyingGlass, X, Sparkle } from 'phosphor-svelte';
  import { stockGridService } from '../../services/stockGridService';
  import type { AutocompleteSuggestion } from '../../models/stockGrid.types';

  export let value: string = '';
  export let onChange: (val: string) => void = () => {};
  export let onSelectSuggestion: (item: AutocompleteSuggestion) => void = () => {};

  let inputEl: HTMLInputElement;
  let suggestions: AutocompleteSuggestion[] = [];
  let isOpen = false;
  let selectedIndex = -1;
  let debounceTimer: ReturnType<typeof setTimeout> | null = null;

  onMount(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "/" && document.activeElement !== inputEl) {
        e.preventDefault();
        inputEl?.focus();
      }
      if (e.key === "Escape") {
        isOpen = false;
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  });

  onDestroy(() => {
    if (debounceTimer) clearTimeout(debounceTimer);
  });

  $: {
    if (!value || value.trim().length < 1) {
      suggestions = [];
      isOpen = false;
    } else {
      if (debounceTimer) clearTimeout(debounceTimer);
      debounceTimer = setTimeout(async () => {
        try {
          const [usRes, idxRes] = await Promise.all([
            stockGridService.suggestStocks(value, "us"),
            stockGridService.suggestStocks(value, "idx"),
          ]);
          const combined = [
            ...(usRes.suggestions || []),
            ...(idxRes.suggestions || []),
          ].slice(0, 8);
          suggestions = combined;
          isOpen = combined.length > 0;
          selectedIndex = -1;
        } catch {
          suggestions = [];
        }
      }, 200);
    }
  }

  function handleSelect(item: AutocompleteSuggestion) {
    onChange(item.symbol);
    isOpen = false;
    onSelectSuggestion(item);
  }

  function handleKeyDown(e: KeyboardEvent) {
    if (!isOpen || suggestions.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      selectedIndex = selectedIndex < suggestions.length - 1 ? selectedIndex + 1 : 0;
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      selectedIndex = selectedIndex > 0 ? selectedIndex - 1 : suggestions.length - 1;
    } else if (e.key === "Enter" && selectedIndex >= 0) {
      e.preventDefault();
      handleSelect(suggestions[selectedIndex]);
    }
  }
</script>

<div class="relative w-full">
  <div class="relative flex items-center">
    <MagnifyingGlass
      size={18}
      class="absolute left-3.5 text-slate-400 pointer-events-none"
    />
    <input
      bind:this={inputEl}
      type="text"
      {value}
      on:input={(e) => onChange(e.currentTarget.value)}
      on:keydown={handleKeyDown}
      on:focus={() => {
        if (suggestions.length > 0) isOpen = true;
      }}
      placeholder={$t("stocks.searchPlaceholder")}
      class="w-full pl-10 pr-20 py-2.5 rounded-xl bg-[#0A0E17] border border-white/10 text-white placeholder-slate-500 text-sm focus:outline-none focus:border-[#E1242E] focus:ring-1 focus:ring-[#E1242E] transition-all shadow-sm"
    />

    {#if value}
      <button
        type="button"
        on:click={() => {
          onChange("");
          suggestions = [];
          isOpen = false;
        }}
        class="absolute right-12 p-1 text-slate-400 hover:text-white"
      >
        <X size={14} />
      </button>
    {/if}

    <!-- Hotkey hint -->
    <kbd class="absolute right-3.5 hidden sm:inline-flex items-center px-2 py-0.5 text-[10px] font-mono text-slate-400 bg-slate-800 rounded">
      /
    </kbd>
  </div>

  <!-- Autocomplete Dropdown -->
  {#if isOpen && suggestions.length > 0}
    <div class="absolute left-0 right-0 mt-1.5 bg-[#0A0E17] border border-white/10 rounded-xl shadow-2xl backdrop-blur-xl z-30 overflow-hidden">
      <div class="px-3 py-1.5 border-b border-white/5 text-[10px] uppercase tracking-wider text-slate-500 flex items-center justify-between">
        <span>{$language === 'en' ? 'Stock Search Suggestions' : 'Saran Pencarian Saham'}</span>
        <span class="flex items-center gap-1 text-[#E1242E]">
          <Sparkle size={10} /> Fast Autocomplete
        </span>
      </div>
      <ul class="max-h-64 overflow-y-auto divide-y divide-slate-800/50" role="listbox">
        {#each suggestions as item, idx}
          {@const isHighlighted = idx === selectedIndex}
          <li
            role="option"
            aria-selected={isHighlighted}
            tabindex="0"
            on:click={() => handleSelect(item)}
            on:keydown={(e) => (e.key === 'Enter' || e.key === ' ') && handleSelect(item)}
            on:mouseenter={() => (selectedIndex = idx)}
            class={`px-3.5 py-2.5 flex items-center justify-between cursor-pointer transition-colors ${
              isHighlighted ? "bg-slate-800 text-white" : "text-slate-300 hover:bg-slate-800/70"
            }`}
          >
            <div class="flex items-center gap-3">
              <span class="font-mono font-bold text-sm text-white">
                {item.symbol}
              </span>
              <span class="text-xs text-slate-400 truncate max-w-[240px]">
                {item.name}
              </span>
            </div>
            <div class="flex items-center gap-2">
              <span class="text-[10px] text-slate-500 truncate max-w-[120px]">
                {item.sector}
              </span>
              <span
                class={`text-[9px] font-bold px-1.5 py-0.5 rounded ${
                  item.market === "IDX"
                    ? "bg-[#E1242E]/20 text-[#E1242E]"
                    : "bg-blue-500/20 text-blue-400"
                }`}
              >
                {item.market}
              </span>
            </div>
          </li>
        {/each}
      </ul>
    </div>
  {/if}
</div>

