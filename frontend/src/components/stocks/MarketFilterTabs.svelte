<script lang="ts">
  import { t } from '../../lib/i18n';
  import type { MarketType } from '../../models/stockGrid.types';
  import { Globe, Buildings, CurrencyBtc, Coins, Scales } from 'phosphor-svelte';

  export let currentMarket: MarketType = 'all';
  export let onSelectMarket: (market: MarketType) => void = () => {};

  $: tabs = [
    { key: "all" as MarketType, label: $t("stocks.tabs.all"), type: "all" },
    { key: "idx" as MarketType, label: $t("stocks.tabs.idx"), type: "idx", badge: "955" },
    { key: "us" as MarketType, label: $t("stocks.tabs.us"), type: "us", badge: "503" },
    { key: "btc" as MarketType, label: $t("stocks.tabs.btc"), type: "btc" },
    { key: "xau" as MarketType, label: $t("stocks.tabs.xau"), type: "xau" },
    { key: "congress" as MarketType, label: $t("stocks.tabs.congress"), type: "congress", badge: "STOCK Act" },
  ];
</script>

<div class="flex items-center gap-2 overflow-x-auto pb-2 scrollbar-none w-full">
  {#each tabs as tab}
    {@const isActive = currentMarket === tab.key}
    <button
      type="button"
      on:click={() => onSelectMarket(tab.key)}
      class={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition-all border ${
        isActive
          ? "bg-[#E1242E] text-white border-[#E1242E] shadow-md shadow-[#E1242E]/20"
          : "bg-slate-900/60 border-slate-800 text-slate-300 hover:text-white hover:border-slate-700 hover:bg-slate-900"
      }`}
    >
      <span class={isActive ? "text-white" : "text-slate-400"}>
        {#if tab.type === 'all'}
          <Globe size={16} />
        {:else if tab.type === 'idx' || tab.type === 'us'}
          <Buildings size={16} />
        {:else if tab.type === 'btc'}
          <CurrencyBtc size={16} />
        {:else if tab.type === 'xau'}
          <Coins size={16} />
        {:else if tab.type === 'congress'}
          <Scales size={16} />
        {/if}
      </span>
      <span>{tab.label}</span>
      {#if tab.badge}
        <span
          class={`text-[10px] px-1.5 py-0.2 rounded-full font-bold ${
            isActive
              ? "bg-white/20 text-white"
              : "bg-slate-800 text-slate-400 border border-slate-700"
          }`}
        >
          {tab.badge}
        </span>
      {/if}
    </button>
  {/each}
</div>

