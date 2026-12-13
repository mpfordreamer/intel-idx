<script lang="ts">
  import { t, language, toggleLanguage } from '../../lib/i18n';
  import { List, X } from 'phosphor-svelte';

  let mobileOpen = false;
</script>

<header class="sticky top-0 z-50 backdrop-blur-md bg-[#090D16]/60 border-b border-white/5 px-4 md:px-8 py-3 animate-fly-in-down transition-colors">
  <div class="max-w-7xl mx-auto flex items-center justify-between">
    <!-- Brand Logo Stacked -->
    <a href="/" class="flex items-center gap-2.5 group text-decoration-none min-w-0">
      <img
        src="/assets/logos/aimarket-logo.webp"
        alt="AI Market ID"
        width="40"
        height="40"
        class="w-9 h-9 md:w-10 md:h-10 rounded-full object-cover object-center border border-amber-500/35 shrink-0"
      />
      <div class="flex flex-col min-w-0">
        <div class="flex items-center gap-2">
          <span class="font-outfit font-extrabold text-lg md:text-xl text-white tracking-tight">
            AI Market ID
          </span>
          <span class="bg-[#E1242E] text-white text-[10px] font-bold px-2 py-0.5 rounded-full uppercase tracking-wider">
            IHSG
          </span>
        </div>
        <div class="flex items-center gap-2 -mt-1">
          <span class="font-outfit font-semibold text-[11px] sm:text-xs text-slate-400 truncate">
            AI for Market ID &amp; Global
          </span>
          <span class="hidden sm:inline-block bg-[#2563EB] text-white text-[9px] font-bold px-1.5 py-0.2 rounded-full uppercase tracking-wider">
            GLOBAL
          </span>
        </div>
      </div>
    </a>

    <!-- Desktop Nav Links -->
    <nav class="hidden md:flex items-center gap-6">
      <a
        href="/#problem"
        class="text-sm font-semibold text-slate-300 hover:text-white transition-colors"
      >
        {$t("nav.why")}
      </a>
      <a
        href="/#deliverables"
        class="text-sm font-semibold text-slate-300 hover:text-white transition-colors"
      >
        {$t("nav.features")}
      </a>
      <a
        href="/#pricing"
        class="text-sm font-semibold text-slate-300 hover:text-white transition-colors"
      >
        {$t("nav.pricing")}
      </a>
      <a
        href="/#faq"
        class="text-sm font-semibold text-slate-300 hover:text-white transition-colors"
      >
        {$t("nav.faq")}
      </a>
      <a
        href="/docs"
        class="text-sm font-semibold text-slate-300 hover:text-white transition-colors"
      >
        {$t("nav.docs") || "Docs"}
      </a>

      <!-- Bilingual Toggle Button -->
      <button
        on:click={toggleLanguage}
        type="button"
        class="text-xs font-bold px-2.5 py-1 rounded-lg border border-slate-700 bg-slate-800/80 text-white hover:border-[#E1242E] transition-all cursor-pointer"
        title="Ganti Bahasa / Toggle ID/EN Language"
      >
        {$language === "id" ? "🇮🇩 ID" : "🇺🇸 EN"}
      </button>

      <!-- CTA Button -->
      <a href="/connect" class="btn-patriot text-xs py-2 px-5">
        {$t("nav.getStarted")}
      </a>
    </nav>

    <!-- Mobile Hamburger Button -->
    <div class="flex md:hidden items-center gap-2">
      <button
        on:click={toggleLanguage}
        type="button"
        class="text-xs font-bold px-2 py-1 rounded-lg border border-slate-700 bg-slate-800 text-white"
      >
        {$language === "id" ? "ID" : "EN"}
      </button>
      <button
        on:click={() => (mobileOpen = !mobileOpen)}
        class="p-1.5 text-slate-300 hover:text-white"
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
    <div class="md:hidden mt-3 pt-3 border-t border-slate-800 flex flex-col gap-3">
      <a
        href="/#problem"
        on:click={() => (mobileOpen = false)}
        class="text-sm font-semibold text-slate-200 py-1"
      >
        {$t("nav.why")}
      </a>
      <a
        href="/#deliverables"
        on:click={() => (mobileOpen = false)}
        class="text-sm font-semibold text-slate-200 py-1"
      >
        {$t("nav.features")}
      </a>
      <a
        href="/#pricing"
        on:click={() => (mobileOpen = false)}
        class="text-sm font-semibold text-slate-200 py-1"
      >
        {$t("nav.pricing")}
      </a>
      <a
        href="/#faq"
        on:click={() => (mobileOpen = false)}
        class="text-sm font-semibold text-slate-200 py-1"
      >
        {$t("nav.faq")}
      </a>
      <a
        href="/docs"
        on:click={() => (mobileOpen = false)}
        class="text-sm font-semibold text-slate-200 py-1"
      >
        {$t("nav.docs") || "Docs"}
      </a>
      <a
        href="/connect"
        on:click={() => (mobileOpen = false)}
        class="btn-patriot text-xs py-2.5 text-center mt-2"
      >
        {$t("nav.getStarted")}
      </a>
    </div>
  {/if}
</header>

