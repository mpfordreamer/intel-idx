<script lang="ts">
  import { t, language, toggleLanguage } from '../../lib/i18n';
  import { List, X, House, Translate, FileText, ArrowLeft } from 'phosphor-svelte';

  export let currentMarket: string = 'all';

  let mobileOpen = false;

  $: navLinks = [
    {
      key: "home",
      label: "Home",
      href: "/market-system?market=home",
      isHome: true,
      colorDot: null,
    },
    {
      key: "idx",
      label: "IHSG",
      href: "/market-system?market=idx",
      isHome: false,
      colorDot: "bg-[#E1242E]",
    },
    {
      key: "us",
      label: "S&P 500",
      href: "/market-system?market=us",
      isHome: false,
      colorDot: "bg-blue-400",
    },
    {
      key: "btc",
      label: "Crypto",
      href: "/market-system?market=btc",
      isHome: false,
      colorDot: "bg-amber-400",
    },
    {
      key: "all",
      label: $t("nav.commodities"),
      href: "/market-system?market=all",
      isHome: false,
      colorDot: "bg-emerald-400",
    },
    {
      key: "macro",
      label: $t("nav.global_macro"),
      href: "/market-system?market=macro",
      isHome: false,
      colorDot: "bg-purple-400",
    },
  ];
</script>

<header class="sticky top-0 z-50 backdrop-blur-md bg-[#090D16]/95 border-b border-white/5 px-4 md:px-8 py-2.5">
  <div class="max-w-7xl mx-auto flex items-center justify-between">
    <!-- Left Navigation: Icon-Only Back to Landing Page + Brand Logo Stacked -->
    <div class="flex items-center gap-3">
      <a
        href="/"
        aria-label={$language === "en" ? "Back to Landing Page" : "Kembali ke Halaman Utama"}
        title={$language === "en" ? "Landing Page" : "Halaman Utama"}
        class="w-9 h-9 rounded-xl bg-slate-900/75 hover:bg-slate-800 text-slate-300 hover:text-white border border-white/5 hover:border-white/15 transition-all flex items-center justify-center shrink-0"
      >
        <ArrowLeft size={16} weight="bold" />
      </a>
      <a href="/market-system?market=home" class="flex flex-col group text-decoration-none">
        <div class="flex items-center gap-2">
          <span class="font-outfit font-extrabold text-base md:text-xl text-white tracking-tight group-hover:text-[#E1242E] transition-colors">
            IDX-Intel AI
          </span>
          <span class="bg-[#E1242E] text-white text-[9px] md:text-[10px] font-bold px-2 py-0.5 rounded-full uppercase tracking-wider">
            IHSG
          </span>
        </div>
        <div class="flex items-center gap-2 -mt-1">
          <span class="font-outfit font-semibold text-[11px] md:text-xs text-slate-400">
            Global Market Intel AI
          </span>
          <span class="bg-[#2563EB] text-white text-[8px] md:text-[9px] font-bold px-1.5 py-0.2 rounded-full uppercase tracking-wider">
            GLOBAL
          </span>
        </div>
      </a>
    </div>

    <!-- Desktop Nav Links -->
    <nav class="hidden lg:flex items-center gap-3">
      {#each navLinks as link}
        {@const isActive = currentMarket === link.key}
        <a
          href={link.href}
          class={`text-xs font-semibold px-3 py-1.5 rounded-xl transition-all flex items-center gap-2 ${
            isActive
              ? "bg-[#E1242E] text-white shadow-sm font-bold"
              : "text-slate-300 hover:text-white hover:bg-slate-800/70"
          }`}
        >
          {#if link.isHome}
            <House size={15} />
          {/if}
          {#if link.colorDot}
            <span class={`w-1.5 h-1.5 rounded-full ${link.colorDot}`}></span>
          {/if}
          <span>{link.label}</span>
        </a>
      {/each}

      <!-- Distinct Docs Utility Layout (Separated from asset market tabs) -->
      <div class="h-4 w-px bg-white/10 mx-1"></div>
      <a
        href="/docs"
        class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-mono font-medium text-slate-400 hover:text-white bg-slate-900/60 hover:bg-slate-800 border border-white/5 hover:border-white/15 transition-all shadow-sm group"
        title="Documentation & Methodology"
      >
        <FileText size={14} class="text-slate-400 group-hover:text-amber-400 transition-colors" />
        <span>Docs</span>
      </a>
    </nav>

    <!-- Right Action Controls -->
    <div class="flex items-center gap-2.5">
      <!-- Top Corner Language Switcher -->
      <button
        on:click={toggleLanguage}
        type="button"
        class="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white transition-all shadow-sm cursor-pointer"
        title="Ganti Bahasa / Switch Language"
      >
        <Translate size={14} class="text-[#E1242E]" />
        <span>{$language === "id" ? "🇮🇩 ID" : "🇺🇸 EN"}</span>
      </button>

      <!-- Mobile Hamburger Button -->
      <button
        on:click={() => (mobileOpen = !mobileOpen)}
        class="p-1.5 text-slate-300 hover:text-white lg:hidden"
        aria-label="Toggle menu"
      >
        {#if mobileOpen}
          <X size={24} />
        {:else}
          <List size={24} />
        {/if}
      </button>
    </div>
  </div>

  <!-- Mobile Drawer -->
  {#if mobileOpen}
    <div class="lg:hidden mt-3 pt-3 border-t border-slate-800 flex flex-col gap-2.5 bg-slate-950/95 p-4 rounded-xl">
      <div class="text-[10px] uppercase font-bold text-slate-500 tracking-wider">
        {$language === 'en' ? 'Market & Instrument Menu' : 'Menu Pasar & Instrumen'}
      </div>
      <div class="grid grid-cols-2 gap-2">
        {#each navLinks as link}
          <a
            href={link.href}
            on:click={() => (mobileOpen = false)}
            class="text-xs font-semibold text-slate-200 bg-slate-900 p-2.5 rounded-lg border border-slate-800 flex items-center gap-2"
          >
            {#if link.isHome}
              <House size={15} />
            {/if}
            {#if link.colorDot}
              <span class={`w-1.5 h-1.5 rounded-full ${link.colorDot}`}></span>
            {/if}
            <span>{link.label}</span>
          </a>
        {/each}
      </div>

      <!-- Distinct Docs Utility Row for Mobile -->
      <div class="pt-2 border-t border-white/5">
        <a
          href="/docs"
          on:click={() => (mobileOpen = false)}
          class="w-full flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl text-xs font-mono font-medium text-slate-300 bg-slate-900/80 hover:bg-slate-800 border border-white/5 hover:border-white/15 transition-all"
        >
          <FileText size={15} class="text-amber-400" />
          <span>{$language === 'en' ? 'System Documentation (Docs)' : 'Dokumentasi Sistem (Docs)'}</span>
        </a>
      </div>
    </div>
  {/if}
</header>

