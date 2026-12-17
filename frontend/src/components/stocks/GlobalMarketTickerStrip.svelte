<script lang="ts">
  import { onMount, onDestroy } from "svelte";
  import { language } from "../../lib/i18n";
  import {
    macroService,
    type MarketSessionItem,
    type CurrencyQuoteItem,
  } from "../../services/macroService";
  import {
    Globe,
    ArrowUpRight,
    ArrowDownRight,
    Sparkle,
  } from "phosphor-svelte";
  import { advisorRefreshTick } from "../../lib/stores/layoutPreferences";

  // 100% Dynamic data state (Zero hardcoded / seed fake prices)
  let sessions: MarketSessionItem[] = [];
  let currencies: CurrencyQuoteItem[] = [];

  let updatedAtWita: string = "";
  let isLoading: boolean = true;
  let currenciesTimer: ReturnType<typeof setInterval> | null = null;
  let sessionsTimer: ReturnType<typeof setInterval> | null = null;

  async function loadInitialData() {
    try {
      const payload = await macroService.getTickerStripData();
      if (payload && payload.success) {
        sessions = payload.sessions || [];
        currencies = payload.currencies || [];
        updatedAtWita = payload.updated_at_wita || "";
      }
    } catch (e) {
      console.warn("Failed to load dynamic ticker data:", e);
    } finally {
      isLoading = false;
    }
  }

  async function refreshCurrencies() {
    try {
      const res = await macroService.getTickerCurrencies();
      if (res && res.currencies && res.currencies.length > 0) {
        currencies = res.currencies;
      }
    } catch (e) {
      console.debug("Currencies ticker refresh error:", e);
    }
  }

  async function refreshSessions() {
    try {
      const res = await macroService.getTickerSessions();
      if (res && res.sessions && res.sessions.length > 0) {
        sessions = res.sessions;
      }
    } catch (e) {
      console.debug("Sessions ticker refresh error:", e);
    }
  }

  let mounted = false;
  let lastRefreshTick = 0;

  onMount(() => {
    lastRefreshTick = $advisorRefreshTick;
    mounted = true;
    loadInitialData();

    // Auto-update currencies every 5 minutes (300,000 ms)
    currenciesTimer = setInterval(refreshCurrencies, 300000);

    // Auto-update market sessions every 1 hour (3,600,000 ms)
    sessionsTimer = setInterval(refreshSessions, 3600000);
  });

  $: if (mounted && $advisorRefreshTick > lastRefreshTick) {
    lastRefreshTick = $advisorRefreshTick;
    void Promise.allSettled([
      loadInitialData(),
      refreshCurrencies(),
      refreshSessions(),
    ]);
  }

  onDestroy(() => {
    if (currenciesTimer) clearInterval(currenciesTimer);
    if (sessionsTimer) clearInterval(sessionsTimer);
  });
</script>

<div
  class="w-full mb-6 relative overflow-hidden rounded sm:rounded bg-[#0A0E17] shadow-lg shadow-black/20"
>
  <!-- Gradient Fade Mask on Left and Right for Smooth Carousel Feel -->
  <div
    class="pointer-events-none absolute inset-y-0 left-0 w-6 sm:w-16 bg-gradient-to-r from-[#0A0E17] to-transparent z-10"
  ></div>
  <div
    class="pointer-events-none absolute inset-y-0 right-0 w-6 sm:w-16 bg-gradient-to-l from-[#0A0E17] to-transparent z-10"
  ></div>

  <!-- Header Banner: Meta Bar (Mobile-Friendly Responsive Flexbox) -->
  <div
    class="px-3.5 sm:px-4 py-2 border-b border-white/5 flex flex-col sm:flex-row sm:items-center justify-between gap-1.5 sm:gap-4 text-[10px] sm:text-[11px] text-slate-400"
  >
    <div class="flex items-center gap-2 font-semibold">
      <Globe size={13} class="text-[#E1242E] animate-pulse shrink-0" />
      <span class="tracking-wider uppercase text-slate-300">
        Global Market Ticker
      </span>
      <span
        class="text-[9px] px-1.5 py-0.2 rounded font-mono font-bold bg-[#E1242E]/20 text-[#E1242E] border border-[#E1242E]/30 shrink-0"
      >
        WITA UTC+8
      </span>
    </div>
    <div class="flex items-center gap-2.5 text-[10px] font-mono text-slate-500">
      <span class="inline">
        {$language === "en" ? "Rates: Auto 5m" : "Kurs: Auto 5m"}
      </span>
      <span>•</span>
      <span class="inline">
        {$language === "en" ? "Sessions: Auto 1h" : "Sesi: Auto 1h"}
      </span>
      {#if updatedAtWita}
        <span>•</span>
        <span class="text-slate-400 font-sans truncate">{updatedAtWita}</span>
      {/if}
    </div>
  </div>

  {#if isLoading && sessions.length === 0}
    <!-- Clean Shimmer Skeleton Placeholder While Initializing Pure Live Feed -->
    <div
      class="py-6 px-4 flex items-center justify-center gap-2 text-xs text-slate-500 animate-pulse select-none"
    >
      <Sparkle size={15} class="text-[#E1242E] animate-spin" />
      <span>
        {$language === "en"
          ? "Connecting to live global exchange & currency feed..."
          : "Menghubungkan live feed bursa & kurs global..."}
      </span>
    </div>
  {:else}
    <!-- TRACK 1 (TOP): SESI BURSA GLOBAL (Moves Left - Slower 75s - No Time Text) -->
    <div
      class="relative py-2 sm:py-2.5 overflow-hidden border-b border-white/5 select-none"
    >
      <div class="animate-marquee-left flex items-center gap-4 sm:gap-6">
        <!-- Repeated items for smooth seamless infinite loop -->
        {#each [...sessions, ...sessions] as item, idx}
          <div
            class="inline-flex items-center gap-2 text-[11px] sm:text-xs whitespace-nowrap px-2.5 py-1 rounded bg-slate-900/80 hover:bg-slate-800 transition-colors"
          >
            <span class="text-sm">{item.flag}</span>
            <span class="font-bold text-slate-200">{item.city}</span>
            <span class="text-[10px] text-slate-500 font-mono">
              [{item.code}]
            </span>

            {#if item.is_open}
              <span
                class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
              >
                <span
                  class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"
                ></span>
                {item.status_text}
              </span>
            {:else}
              <span
                class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-slate-800/80 text-slate-400 border border-slate-700/50"
              >
                <span class="w-1.5 h-1.5 rounded-full bg-slate-500"></span>
                {item.status_text}
              </span>
            {/if}
          </div>
        {/each}
      </div>
    </div>

    <!-- TRACK 2 (BOTTOM): KURS MATA UANG & ACUAN (Moves Right - Opposite Direction - Slower 85s - No Time Text) -->
    <div
      class="relative py-2 sm:py-2.5 overflow-hidden select-none bg-slate-950/40"
    >
      <div class="animate-marquee-right flex items-center gap-3.5 sm:gap-5">
        <!-- Repeated items for smooth seamless infinite loop -->
        {#each [...currencies, ...currencies] as curr, idx}
          <div
            class="inline-flex items-center gap-2 sm:gap-2.5 text-[11px] sm:text-xs whitespace-nowrap px-2.5 sm:px-3 py-1 rounded bg-slate-900/80 hover:bg-slate-800 transition-all font-mono"
          >
            <span class="text-sm font-sans">{curr.flag}</span>
            <span class="font-bold text-slate-300">{curr.code}</span>
            <span class="text-white font-extrabold tracking-tight">
              {curr.price_formatted}
            </span>

            {#if curr.direction === "up"}
              <span
                class="inline-flex items-center gap-0.5 text-[10px] sm:text-[11px] font-semibold text-emerald-400 bg-emerald-500/10 px-1.5 py-0.5 rounded border border-emerald-500/20"
              >
                <ArrowUpRight size={11} weight="bold" />
                {curr.change_pct_formatted}
              </span>
            {:else if curr.direction === "down"}
              <span
                class="inline-flex items-center gap-0.5 text-[10px] sm:text-[11px] font-semibold text-rose-400 bg-rose-500/10 px-1.5 py-0.5 rounded border border-rose-500/20"
              >
                <ArrowDownRight size={11} weight="bold" />
                {curr.change_pct_formatted}
              </span>
            {:else}
              <span
                class="inline-flex items-center text-[10px] sm:text-[11px] font-semibold text-slate-400 bg-slate-800/50 px-1.5 py-0.5 rounded border border-slate-700/30"
              >
                {curr.change_pct_formatted || "--"}
              </span>
            {/if}
          </div>
        {/each}
      </div>
    </div>
  {/if}
</div>

<style>
  @keyframes marquee-left {
    0% {
      transform: translateX(0%);
    }
    100% {
      transform: translateX(-50%);
    }
  }

  @keyframes marquee-right {
    0% {
      transform: translateX(-50%);
    }
    100% {
      transform: translateX(0%);
    }
  }

  .animate-marquee-left {
    display: flex;
    width: max-content;
    animation: marquee-left 75s linear infinite;
  }

  .animate-marquee-left:hover,
  .animate-marquee-left:active {
    animation-play-state: paused;
  }

  .animate-marquee-right {
    display: flex;
    width: max-content;
    animation: marquee-right 85s linear infinite;
  }

  .animate-marquee-right:hover,
  .animate-marquee-right:active {
    animation-play-state: paused;
  }
</style>
