<script lang="ts">
  import '../app.css';
  import { onMount, onDestroy } from 'svelte';
  import { afterNavigate, goto } from '$app/navigation';
  import { page } from '$app/stores';
  import FloatingTanyaAI from '../components/common/FloatingTanyaAI.svelte';
  import DesktopAppFloating from '../components/common/DesktopAppFloating.svelte';
  import { isTerminalRoute } from '../utils/marketRoutes';
  import {
    authState,
    getAccountBackTarget,
    initAuthSession,
    isProtectedRoute,
    lastVisitedPath,
    recordLastVisitedRoute,
  } from '../controllers/authController';

  let modeSynced = false;

  function syncTerminalTheme(active: boolean): void {
    if (typeof document === 'undefined') return;
    document.documentElement.classList.toggle('terminal-dark-mode', active);
    modeSynced = active;
  }

  onMount(() => {
    void initAuthSession();
    lastVisitedPath.set(getAccountBackTarget());
    recordLastVisitedRoute(`${window.location.pathname}${window.location.search}`);
    if ('serviceWorker' in navigator) {
      void navigator.serviceWorker.register('/sw.js').catch(() => {});
    }
  });

  onDestroy(() => {
    if (modeSynced) {
      syncTerminalTheme(false);
    }
  });

  afterNavigate(({ from, to }) => {
    if (from?.url) {
      recordLastVisitedRoute(`${from.url.pathname}${from.url.search}`);
    }
    if (to?.url) {
      recordLastVisitedRoute(`${to.url.pathname}${to.url.search}`);
    }
  });

  $: inTerminal = isTerminalRoute($page.url.pathname);
  $: if (typeof window !== 'undefined') {
    syncTerminalTheme(inTerminal);
  }

  $: isAuthScreen =
    $page.url.pathname === '/login' ||
    $page.url.pathname === '/register' ||
    $page.url.pathname === '/forgot-password' ||
    $page.url.pathname === '/reset-password' ||
    $page.url.pathname === '/verify-email';

  $: if (
    typeof window !== 'undefined' &&
    $authState.initialized &&
    !$authState.authenticated &&
    isProtectedRoute($page.url.pathname)
  ) {
    void goto('/login', { replaceState: true });
  }
</script>

<div class:terminal-shell={inTerminal}>
  <slot />
</div>

{#if !isAuthScreen}
  {#if $authState.initialized && $authState.authenticated && inTerminal}
    <DesktopAppFloating />
  {/if}
  <FloatingTanyaAI />
{/if}

