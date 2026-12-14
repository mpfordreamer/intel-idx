<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/stores';
  import { language } from '../../lib/i18n';
  import { authState } from '../../controllers/authController';
  import { DownloadSimple, X } from 'phosphor-svelte';
  import {
    detectDesktopPlatform,
    resolveDesktopReleaseUrl,
    getDesktopDownloadLabel,
    shouldShowDesktopBanner,
    isTerminalRoute,
    type DesktopOsPlatform,
  } from '../../utils/marketRoutes';

  interface BeforeInstallPromptEvent extends Event {
    prompt: () => Promise<void>;
    userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>;
  }

  const DISMISS_KEY = 'alterai_desktop_banner_dismissed';
  const winReleaseUrl = (import.meta.env.VITE_DESKTOP_WIN_URL || '').trim();
  const macReleaseUrl = (import.meta.env.VITE_DESKTOP_MAC_URL || '').trim();

  let ready = false;
  let isDismissed = true;
  let isStandalone = false;
  let deferredPrompt: BeforeInstallPromptEvent | null = null;
  let detectedPlatform: DesktopOsPlatform = 'other';
  let statusNotice = '';

  onMount(() => {
    try {
      isDismissed = localStorage.getItem(DISMISS_KEY) === '1';
    } catch {
      isDismissed = false;
    }

    if (typeof window !== 'undefined') {
      detectedPlatform = detectDesktopPlatform(navigator.userAgent);
      isStandalone =
        window.matchMedia('(display-mode: standalone)').matches ||
        Boolean((navigator as any).standalone);

      const handleBeforeInstall = (e: Event) => {
        e.preventDefault();
        deferredPrompt = e as BeforeInstallPromptEvent;
      };
      const handleInstalled = () => {
        isStandalone = true;
        deferredPrompt = null;
      };
      window.addEventListener('beforeinstallprompt', handleBeforeInstall);
      window.addEventListener('appinstalled', handleInstalled);
      ready = true;
      return () => {
        window.removeEventListener('beforeinstallprompt', handleBeforeInstall);
        window.removeEventListener('appinstalled', handleInstalled);
      };
    }
    ready = true;
  });

  function dismissBanner(): void {
    isDismissed = true;
    try {
      localStorage.setItem(DISMISS_KEY, '1');
    } catch {}
  }

  function triggerFileDownload(url: string, filename = ''): void {
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.rel = 'noopener noreferrer';
    document.body.appendChild(link);
    link.click();
    link.remove();
  }

  async function handleDirectOsDownload(): Promise<void> {
    statusNotice = '';
    const releaseUrl = resolveDesktopReleaseUrl(detectedPlatform, winReleaseUrl, macReleaseUrl);
    if (releaseUrl) {
      triggerFileDownload(releaseUrl);
      return;
    }
    if (deferredPrompt) {
      await deferredPrompt.prompt();
      const choice = await deferredPrompt.userChoice;
      deferredPrompt = null;
      if (choice.outcome === 'accepted') {
        dismissBanner();
      }
      return;
    }
    statusNotice = $language === 'en'
      ? 'Desktop installer package is not uploaded yet, or install directly via Chrome/Edge.'
      : 'Paket installer belum tersedia di server, atau install langsung lewat Chrome/Edge.';
  }

  $: visible =
    ready &&
    shouldShowDesktopBanner({
      isDismissed,
      isStandalone,
      authenticated: $authState.initialized && $authState.authenticated,
      inTerminal: isTerminalRoute($page.url.pathname),
    });
  $: buttonLabel = getDesktopDownloadLabel(detectedPlatform, $language);
</script>

{#if visible}
  <aside
    aria-label={$language === 'en' ? 'Desktop Application Download' : 'Unduh Aplikasi Desktop'}
    class="fixed bottom-4 left-4 right-[4.75rem] sm:left-1/2 sm:right-auto sm:-translate-x-1/2 sm:w-[460px] md:w-[500px] z-[85] font-inter"
  >
    <div class="relative">
      <button
        type="button"
        on:click={dismissBanner}
        aria-label={$language === 'en' ? 'Dismiss desktop download banner' : 'Tutup banner unduh desktop'}
        title={$language === 'en' ? 'Close' : 'Tutup'}
        class="absolute -top-2.5 -right-2.5 z-10 inline-flex items-center justify-center w-7 h-7 rounded-full bg-[#09090B] hover:bg-zinc-800 border border-zinc-700 text-zinc-400 hover:text-white transition-colors cursor-pointer shadow-lg before:content-[''] before:absolute before:-inset-2"
      >
        <X size={12} weight="bold" />
      </button>

      <div class="terminal-lamp-border rounded-xl shadow-2xl">
        <div class="terminal-lamp-inner bg-[#09090B] rounded-[10.5px] px-3 py-2.5">
          <button
            type="button"
            on:click={handleDirectOsDownload}
            class="w-full flex items-center justify-between gap-4 px-3.5 py-2 rounded-lg hover:bg-white/[0.04] transition-all cursor-pointer group min-h-[44px]"
          >
            <div class="min-w-0 text-left">
              <span class="block text-xs sm:text-sm font-semibold tracking-tight text-zinc-100 group-hover:text-white truncate">
                {buttonLabel}
              </span>
              {#if statusNotice}
                <span class="block text-[11px] text-amber-300 truncate mt-0.5">
                  {statusNotice}
                </span>
              {/if}
            </div>
            <span class="inline-flex items-center justify-center w-9 h-9 rounded-full bg-[#E1242E] group-hover:bg-[#ff2f3a] text-white shrink-0 transition-colors shadow-sm">
              <DownloadSimple size={18} weight="bold" />
            </span>
          </button>
        </div>
      </div>
    </div>
  </aside>
{/if}
