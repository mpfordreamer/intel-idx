<script lang="ts">
  import { onDestroy, onMount, tick } from "svelte";
  import { t } from "../../lib/i18n";
  import { getAuthConfig } from "../../services/authService";

  export let enabled = false;
  export let token: string | null = null;
  export let locale: "id" | "en" = "id";

  let container: HTMLDivElement | null = null;
  let siteKey: string | null = null;
  let widgetId: string | null = null;
  let lastRenderedLocale: "id" | "en" = locale;
  let scriptReady = false;
  let widgetLoading = false;
  let widgetError: string | null = null;
  let scriptLoadTimer: ReturnType<typeof setTimeout> | null = null;

  function clearScriptTimer(): void {
    if (scriptLoadTimer) {
      clearTimeout(scriptLoadTimer);
      scriptLoadTimer = null;
    }
  }

  export function reset(): void {
    token = null;
    widgetError = null;
    if (typeof window === "undefined") return;
    const ts = (window as any).turnstile;
    if (ts && widgetId !== null) {
      try {
        ts.reset(widgetId);
      } catch {
        // Re-render only if widget handle became stale across client navigation.
        widgetId = null;
        if (enabled && siteKey) void ensureScriptAndRender();
      }
    } else if (enabled && siteKey) {
      void ensureScriptAndRender();
    }
  }

  function renderWidget(): void {
    if (typeof window === "undefined" || !enabled || !siteKey || !container) return;
    const ts = (window as any).turnstile;
    if (!ts) return;

    clearScriptTimer();
    widgetLoading = false;
    widgetError = null;

    if (widgetId !== null) {
      try {
        ts.remove(widgetId);
      } catch {
        // Ignore stale handle during route transitions.
      }
      widgetId = null;
    }

    // Clear leftover nodes so Turnstile never rejects duplicate mounts on the same container.
    container.replaceChildren();
    token = null;
    lastRenderedLocale = locale;
    widgetId = ts.render(container, {
      sitekey: siteKey,
      theme: "dark",
      language: locale,
      size: window.innerWidth < 360 ? "compact" : "normal",
      callback: (tok: string) => {
        token = tok;
        widgetError = null;
      },
      "expired-callback": () => {
        token = null;
      },
      "error-callback": (errCode?: string) => {
        token = null;
        widgetLoading = false;
        const codeStr = errCode ? String(errCode) : "";
        const hostHint =
          codeStr === "110200" && typeof window !== "undefined" && window.location?.hostname
            ? `${codeStr}: ${window.location.hostname}`
            : codeStr;
        widgetError = hostHint
          ? `${$t("auth.turnstile.failed")} (${hostHint})`
          : $t("auth.turnstile.failed");
      },
    });
  }

  async function ensureScriptAndRender(): Promise<void> {
    if (typeof window === "undefined" || !enabled || !siteKey) return;
    await tick();
    if (!container) return;

    widgetError = null;
    if ((window as any).turnstile) {
      scriptReady = true;
      renderWidget();
      return;
    }

    widgetLoading = true;
    clearScriptTimer();
    scriptLoadTimer = setTimeout(() => {
      if (!scriptReady && enabled) {
        widgetLoading = false;
        widgetError = $t("auth.turnstile.failed");
      }
    }, 8000);

    const onLoaded = () => {
      scriptReady = true;
      void tick().then(() => renderWidget());
    };

    const onError = () => {
      clearScriptTimer();
      widgetLoading = false;
      widgetError = $t("auth.turnstile.failed");
    };

    const existing = document.querySelector('script[src*="challenges.cloudflare.com/turnstile"]');
    if (!existing) {
      const script = document.createElement("script");
      script.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
      script.async = true;
      script.defer = true;
      script.setAttribute("data-cfasync", "false");
      script.addEventListener("load", onLoaded, { once: true });
      script.addEventListener("error", onError, { once: true });
      document.head.appendChild(script);
    } else {
      existing.addEventListener("load", onLoaded, { once: true });
      existing.addEventListener("error", onError, { once: true });
    }
  }

  function retryWidget(): void {
    widgetId = null;
    widgetError = null;
    scriptReady = false;
    if (typeof document !== "undefined" && !(window as any).turnstile) {
      const stale = document.querySelector('script[src*="challenges.cloudflare.com/turnstile"]');
      if (stale) stale.remove();
    }
    void ensureScriptAndRender();
  }

  $: if (
    enabled &&
    siteKey &&
    container &&
    widgetId !== null &&
    locale !== lastRenderedLocale &&
    typeof window !== "undefined" &&
    (window as any).turnstile
  ) {
    renderWidget();
  }

  onMount(async () => {
    try {
      const cfg = await getAuthConfig();
      enabled = Boolean(cfg.turnstile_enabled && cfg.turnstile_site_key);
      siteKey = cfg.turnstile_site_key;
      if (enabled && siteKey) {
        await ensureScriptAndRender();
      }
    } catch {
      enabled = false;
    }
  });

  onDestroy(() => {
    clearScriptTimer();
    if (typeof window !== "undefined") {
      const ts = (window as any).turnstile;
      if (ts && widgetId !== null) {
        try {
          ts.remove(widgetId);
        } catch {
          // Ignore stale widget handle on unmount.
        }
      }
    }
  });
</script>

<div class="w-full pt-1 space-y-2" class:hidden={!enabled}>
  {#if widgetLoading && !widgetError}
    <div class="text-xs text-center text-slate-400 py-2">
      {$t("auth.turnstile.loading")}
    </div>
  {/if}

  <div class="w-full overflow-x-auto flex justify-center">
    <div bind:this={container}></div>
  </div>

  {#if widgetError}
    <div role="alert" class="rounded-lg p-3 text-xs text-amber-200 bg-amber-950/30 border border-amber-500/30 text-center space-y-2">
      <p>{widgetError}</p>
      <button
        type="button"
        on:click={retryWidget}
        class="inline-flex items-center justify-center min-h-[44px] px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 border border-white/10 text-xs font-semibold text-white transition-colors cursor-pointer"
      >
        {$t("auth.turnstile.retry")}
      </button>
    </div>
  {/if}
</div>
