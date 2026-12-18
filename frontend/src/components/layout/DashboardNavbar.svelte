<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { page } from '$app/stores';
  import { t, language, toggleLanguage } from '../../lib/i18n';
  import { List, X, House, Translate, FileText, ArrowLeft, SignOut } from 'phosphor-svelte';
  import UserMenuDropdown from './UserMenuDropdown.svelte';
  import { isDesktopAppMode, MARKET_ROUTE_BY_TYPE, shouldShowDocsNav } from '../../utils/marketRoutes';
  import {
    authState,
    getAccountBackTarget,
    isProtectedRoute,
    lastVisitedPath,
    performLogout,
  } from '../../controllers/authController';

  export let currentMarket: string = 'all';

  $: pathname = $page.url.pathname;
  $: isAccountPage = pathname === '/account';
  $: isPasswordPage = pathname === '/account/password';
  $: backHref = isPasswordPage
    ? '/account'
    : isAccountPage
      ? ($lastVisitedPath || getAccountBackTarget())
      : '/';
  $: backAriaLabel = isPasswordPage
    ? $t('auth.account.backToAccount')
    : isAccountPage
      ? $t('auth.account.back')
      : ($language === 'en' ? 'Back to Landing Page' : 'Kembali ke Halaman Utama');
  $: backTitle = isPasswordPage
    ? $t('auth.account.backToAccount')
    : isAccountPage
      ? $t('auth.account.back')
      : ($language === 'en' ? 'Landing Page' : 'Halaman Utama');

  let mobileOpen = false;
  let desktopApp = false;

  onMount(() => {
    desktopApp = isDesktopAppMode();
  });

  $: showBackButton = isAccountPage || isPasswordPage || !desktopApp;

  $: mobileAccount = $authState.account;
  $: mobileRoleLower = (mobileAccount?.role || 'member').toLowerCase();
  $: showDocsNav = shouldShowDocsNav(mobileAccount?.role, desktopApp);
  $: mobileRoleBadgeClass =
    mobileRoleLower === 'admin'
      ? 'bg-[#E1242E]/15 text-[#E1242E] border-[#E1242E]/40'
      : mobileRoleLower === 'pro'
        ? 'bg-amber-500/15 text-amber-300 border-amber-500/35'
        : 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35';

  async function handleMobileLogout(): Promise<void> {
    mobileOpen = false;
    await performLogout();
    if (isProtectedRoute($page.url.pathname)) {
      await goto('/login', { replaceState: true });
    }
  }

  $: navLinks = [
    {
      key: "home",
      label: "Home",
      href: MARKET_ROUTE_BY_TYPE.home,
      isHome: true,
      colorDot: null,
    },
    {
      key: "idx",
      label: "IHSG",
      href: MARKET_ROUTE_BY_TYPE.idx,
      isHome: false,
      colorDot: "bg-[#E1242E]",
    },
    {
      key: "us",
      label: "S&P 500",
      href: MARKET_ROUTE_BY_TYPE.us,
      isHome: false,
      colorDot: "bg-blue-400",
    },
    {
      key: "btc",
      label: "Crypto",
      href: MARKET_ROUTE_BY_TYPE.btc,
      isHome: false,
      colorDot: "bg-amber-400",
    },
    {
      key: "all",
      label: $t("nav.commodities"),
      href: MARKET_ROUTE_BY_TYPE.all,
      isHome: false,
      colorDot: "bg-emerald-400",
    },
    {
      key: "macro",
      label: $t("nav.global_macro"),
      href: MARKET_ROUTE_BY_TYPE.macro,
      isHome: false,
      colorDot: "bg-purple-400",
    },
  ];
</script>

<header class="sticky top-0 z-50 backdrop-blur-md bg-[#090D16]/95 border-b border-white/5 px-4 md:px-8 py-2.5">
  <div class="max-w-7xl mx-auto flex items-center justify-between">
    <!-- Left Navigation: Icon-Only Back to Landing Page + Brand Logo Stacked -->
    <div class="flex items-center gap-2 sm:gap-3 min-w-0">
      {#if showBackButton}
        <a
          href={backHref}
          aria-label={backAriaLabel}
          title={backTitle}
          class="w-11 h-11 lg:w-9 lg:h-9 rounded bg-slate-900/75 hover:bg-slate-800 text-slate-300 hover:text-white border border-white/5 hover:border-white/15 transition-all flex items-center justify-center shrink-0"
        >
          <ArrowLeft size={16} weight="bold" />
        </a>
      {/if}
      <a href={MARKET_ROUTE_BY_TYPE.home} class="flex items-center gap-1.5 group text-decoration-none min-w-0">
        <img
          src="/assets/logos/aimarket-logo.webp"
          alt="AlterAI Market ID"
          width="40"
          height="40"
          class="w-8 h-8 md:w-10 md:h-10 rounded-full object-cover object-center border border-amber-500/35 shrink-0"
        />
        <div class="flex items-center gap-1.5 min-w-0">
          <span class="font-outfit font-extrabold text-base md:text-xl text-white tracking-tight group-hover:text-[#E1242E] transition-colors truncate">
            AlterAI Market
          </span>
          <span class="font-outfit font-extrabold text-[11px] md:text-sm bg-[#E1242E] text-white px-2 py-0.5 rounded-md uppercase tracking-wider shrink-0">
            ID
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

      {#if showDocsNav}
        <!-- API Docs Utility Button -->
        <div class="h-4 w-px bg-white/10 mx-1"></div>
        <a
          href="/docs"
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold text-slate-300 hover:text-white bg-slate-900/90 hover:bg-slate-800 border border-white/10 transition-all"
          title={$language === 'en' ? 'API Integration Guide' : 'Panduan Integrasi API'}
        >
          <FileText size={14} weight="bold" />
          <span>Docs</span>
        </a>
      {/if}
    </nav>

    <!-- Right Action Controls -->
    <div class="flex items-center gap-2 shrink-0">
      <!-- Top Corner Language Switcher -->
      <button
        on:click={toggleLanguage}
        type="button"
        class="inline-flex items-center justify-center gap-1.5 min-h-[44px] lg:min-h-0 text-xs font-bold px-3 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white transition-all shadow-sm cursor-pointer"
        title="Ganti Bahasa / Switch Language"
      >
        <Translate size={14} class="text-[#E1242E]" />
        <span>{$language === "id" ? "🇮🇩 ID" : "🇺🇸 EN"}</span>
      </button>

      <!-- Desktop User Menu Dropdown (hidden on mobile; rendered inside hamburger drawer on mobile) -->
      <div class="hidden lg:inline-flex">
        <UserMenuDropdown variant="dashboard" />
      </div>

      <!-- Mobile Hamburger Button -->
      <button
        on:click={() => (mobileOpen = !mobileOpen)}
        class="min-h-[44px] min-w-[44px] p-2 text-slate-300 hover:text-white lg:hidden flex items-center justify-center cursor-pointer"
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
    <div class="lg:hidden mt-3 pt-3 border-t border-slate-800 flex flex-col gap-2.5 bg-slate-950/95 p-4 rounded">
      <div class="text-[10px] uppercase font-bold text-slate-500 tracking-wider">
        {$language === 'en' ? 'Market & Instrument Menu' : 'Menu Pasar & Instrumen'}
      </div>
      <div class="grid grid-cols-2 gap-2">
        {#each navLinks as link}
          <a
            href={link.href}
            on:click={() => (mobileOpen = false)}
            class="min-h-[44px] text-xs font-semibold text-slate-200 bg-slate-900 p-2.5 rounded-lg border border-slate-800 flex items-center gap-2 min-w-0"
          >
            {#if link.isHome}
              <House size={15} class="shrink-0" />
            {/if}
            {#if link.colorDot}
              <span class={`w-1.5 h-1.5 rounded-full shrink-0 ${link.colorDot}`}></span>
            {/if}
            <span class="truncate">{link.label}</span>
          </a>
        {/each}
      </div>

      {#if $authState.authenticated && mobileAccount}
        <div class="pt-2 border-t border-white/5 flex items-center justify-between gap-2 px-1">
          <div class="min-w-0">
            <p class="text-xs font-bold text-white truncate">{mobileAccount.full_name}</p>
            <p class="text-[11px] font-mono text-slate-400 truncate">@{mobileAccount.username}</p>
          </div>
          <span
            class={`shrink-0 inline-flex items-center px-2 py-0.5 rounded border text-[10px] font-extrabold tracking-wider uppercase ${mobileRoleBadgeClass}`}
          >
            {mobileAccount.role_badge || mobileRoleLower.toUpperCase()}
          </span>
        </div>
      {/if}

      <!-- Row beside Docs: Docs + Edit Profil (2 cols), followed by 1-grid Logout below -->
      <div class="pt-2 border-t border-white/5 space-y-2">
        <div class={`grid gap-2 ${showDocsNav ? 'grid-cols-2' : 'grid-cols-1'}`}>
          {#if showDocsNav}
            <a
              href="/docs"
              on:click={() => (mobileOpen = false)}
              class="min-h-[44px] flex items-center justify-center gap-2 px-3 py-2.5 rounded-lg text-xs font-semibold text-slate-200 bg-slate-900/90 hover:bg-slate-800 hover:text-white border border-white/10 transition-all"
            >
              <FileText size={15} weight="bold" />
              <span>Docs</span>
            </a>
          {/if}

          {#if $authState.authenticated}
            <a
              href="/account"
              on:click={() => (mobileOpen = false)}
              class="min-h-[44px] flex items-center justify-center px-3 py-2.5 rounded-lg text-xs font-semibold text-slate-200 bg-slate-900/90 hover:bg-slate-800 hover:text-white border border-white/10 transition-all truncate"
            >
              <span>{$t('auth.account.editProfile')}</span>
            </a>
          {:else}
            <a
              href="/login"
              on:click={() => (mobileOpen = false)}
              class="min-h-[44px] flex items-center justify-center px-3 py-2.5 rounded-lg text-xs font-semibold text-white bg-[#E1242E] hover:bg-[#c81e27] transition-all"
            >
              <span>{$t('auth.menu.login')}</span>
            </a>
          {/if}
        </div>

        <div class="grid grid-cols-1">
          {#if $authState.authenticated}
            <button
              type="button"
              on:click={handleMobileLogout}
              class="min-h-[44px] w-full flex items-center justify-center gap-2 px-3 py-2.5 rounded-lg text-xs font-semibold text-red-300 hover:text-white bg-red-950/30 hover:bg-[#E1242E] border border-red-500/20 hover:border-[#E1242E] transition-all cursor-pointer"
            >
              <SignOut size={15} />
              <span>{$t('auth.menu.logout')}</span>
            </button>
          {:else}
            <a
              href="/register"
              on:click={() => (mobileOpen = false)}
              class="min-h-[44px] w-full flex items-center justify-center px-3 py-2.5 rounded-lg text-xs font-semibold text-slate-200 bg-slate-900/90 hover:bg-slate-800 hover:text-white border border-white/10 transition-all"
            >
              <span>{$t('auth.menu.register')}</span>
            </a>
          {/if}
        </div>
      </div>
    </div>
  {/if}
</header>

