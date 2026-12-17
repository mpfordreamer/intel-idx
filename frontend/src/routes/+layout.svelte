<script lang="ts">
  import '../app.css';
  import { onMount, onDestroy } from 'svelte';
  import { afterNavigate, goto } from '$app/navigation';
  import { page } from '$app/stores';
  import FloatingTanyaAI from '../components/common/FloatingTanyaAI.svelte';
  import DesktopAppFloating from '../components/common/DesktopAppFloating.svelte';
  import {
    isAuthRoute,
    isDesktopAppMode,
    isTerminalRoute,
    resolveDesktopAppRedirect,
  } from '../utils/marketRoutes';
  import {
    authState,
    getAccountBackTarget,
    initAuthSession,
    isProtectedRoute,
    lastVisitedPath,
    recordLastVisitedRoute,
  } from '../controllers/authController';

  let modeSynced = false;
  let desktopApp = false;

  function syncTerminalTheme(active: boolean): void {
    if (typeof document === 'undefined') return;
    document.documentElement.classList.toggle('terminal-dark-mode', active);
    modeSynced = active;
  }

  onMount(() => {
    desktopApp = isDesktopAppMode();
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
    if (isDesktopAppMode()) {
      desktopApp = true;
    }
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

  $: isAuthScreen = isAuthRoute($page.url.pathname);
  $: isDesktopAllowedSurface =
    isAuthScreen || inTerminal || $page.url.pathname === '/chat' || $page.url.pathname.startsWith('/chat/');
  $: hidePageForDesktopRedirect = desktopApp && !isDesktopAllowedSurface;
  $: desktopRedirectTarget =
    typeof window !== 'undefined' && desktopApp && $authState.initialized
      ? resolveDesktopAppRedirect($page.url.pathname, $authState.authenticated, true)
      : null;

  $: if (desktopRedirectTarget) {
    void goto(desktopRedirectTarget, { replaceState: true });
  } else if (
    typeof window !== 'undefined' &&
    $authState.initialized &&
    !$authState.authenticated &&
    isProtectedRoute($page.url.pathname)
  ) {
    void goto('/login', { replaceState: true });
  }
</script>

<div class:terminal-shell={inTerminal}>
  {#if !hidePageForDesktopRedirect}
    <slot />
  {/if}
</div>

{#if !isAuthScreen && !hidePageForDesktopRedirect}
  {#if $authState.initialized && $authState.authenticated && inTerminal && !desktopApp}
    <DesktopAppFloating />
  {/if}
  <FloatingTanyaAI />
{/if}

