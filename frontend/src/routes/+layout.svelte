<script lang="ts">
  import '../app.css';
  import { onMount } from 'svelte';
  import { afterNavigate, goto } from '$app/navigation';
  import { page } from '$app/stores';
  import FloatingTanyaAI from '../components/common/FloatingTanyaAI.svelte';
  import {
    authState,
    getAccountBackTarget,
    initAuthSession,
    isProtectedRoute,
    lastVisitedPath,
    recordLastVisitedRoute,
  } from '../controllers/authController';

  onMount(() => {
    void initAuthSession();
    lastVisitedPath.set(getAccountBackTarget());
    recordLastVisitedRoute(`${window.location.pathname}${window.location.search}`);
  });

  afterNavigate(({ from, to }) => {
    if (from?.url) {
      recordLastVisitedRoute(`${from.url.pathname}${from.url.search}`);
    }
    if (to?.url) {
      recordLastVisitedRoute(`${to.url.pathname}${to.url.search}`);
    }
  });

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

<slot />
{#if !isAuthScreen}
  <FloatingTanyaAI />
{/if}

