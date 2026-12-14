<script lang="ts">
  import { t, language, toggleLanguage } from "../../lib/i18n";
  import { requestPasswordReset } from "../../services/authService";
  import TurnstileWidget from "../../components/auth/TurnstileWidget.svelte";
  import {
    CheckCircle,
    CircleNotch,
    ShieldCheck,
    Translate,
    WarningCircle,
  } from "phosphor-svelte";

  let identifier = "";
  let isSubmitting = false;
  let errorMsg: string | null = null;
  let sentMessage: string | null = null;

  let turnstileEnabled = false;
  let turnstileToken: string | null = null;
  let turnstileWidget: TurnstileWidget | null = null;

  $: canSubmit =
    identifier.trim().length >= 2 &&
    !isSubmitting &&
    (!turnstileEnabled || Boolean(turnstileToken));

  async function handleSubmit(): Promise<void> {
    errorMsg = null;
    if (turnstileEnabled && !turnstileToken) {
      errorMsg = $t("auth.register.turnstileRequired");
      return;
    }

    isSubmitting = true;
    try {
      const res = await requestPasswordReset({
        identifier: identifier.trim(),
        turnstile_token: turnstileToken,
        locale: $language,
      });
      sentMessage = res.message;
    } catch (err: any) {
      errorMsg = err?.message || "Failed to send password reset email";
      turnstileWidget?.reset();
    } finally {
      isSubmitting = false;
    }
  }
</script>

<svelte:head>
  <title>{$t("auth.forgot.title")} | AlterAI Market ID</title>
</svelte:head>

<div class="min-h-[100dvh] bg-[#090D16] text-white flex flex-col items-center justify-center p-4 relative">
  <div class="fixed top-4 right-4 z-20 flex items-center gap-2">
    <button
      type="button"
      on:click={toggleLanguage}
      class="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 border border-white/10 text-white transition-all shadow-sm cursor-pointer min-h-[44px]"
      title="Ganti Bahasa / Switch Language"
    >
      <Translate size={14} class="text-[#E1242E]" aria-hidden="true" />
      <span>{$language === "id" ? "🇮🇩 ID" : "🇺🇸 EN"}</span>
    </button>
  </div>

  <div class="w-full max-w-md py-8">
    <div class="text-center mb-8">
      <a
        href="/"
        class="inline-flex items-center justify-center w-14 h-14 rounded-full overflow-hidden border border-amber-500/40 hover:border-[#E1242E]/60 mb-4 transition-all hover:scale-105"
        aria-label="AlterAI Market ID Home"
      >
        <img src="/assets/logos/aimarket-logo.webp" alt="AlterAI Market ID" width="56" height="56" class="w-full h-full object-cover rounded-full" />
      </a>
      <h1 class="text-2xl font-semibold text-white mb-2 font-outfit tracking-tight">
        {$t("auth.forgot.title")}
      </h1>
      <p class="text-sm text-slate-400">
        {$t("auth.forgot.subtitle")}
      </p>
    </div>

    <div class="p-6 sm:p-8 rounded-lg border border-white/10 bg-[#0A0E17] shadow-sm space-y-6">
      {#if sentMessage}
        <div class="space-y-4">
          <div
            role="status"
            class="bg-emerald-950/30 border border-emerald-500/30 rounded-lg p-4 text-sm text-emerald-300 space-y-2"
          >
            <div class="flex items-start gap-2.5 font-semibold text-emerald-200">
              <CheckCircle size={18} class="shrink-0 mt-0.5 text-emerald-400" aria-hidden="true" />
              <span>{$t("auth.forgot.sentTitle")}</span>
            </div>
            <p class="text-xs text-emerald-200/90 leading-relaxed">{sentMessage}</p>
            <p class="text-xs text-slate-400 leading-relaxed">{$t("auth.forgot.sentNote")}</p>
          </div>

          <a
            href="/login"
            class="w-full min-h-[44px] py-2.5 px-4 rounded-xl bg-[#E1242E] hover:bg-[#c81e27] text-white font-semibold text-sm transition-colors flex items-center justify-center"
          >
            {$t("auth.forgot.backToLogin")}
          </a>
        </div>
      {:else}
        {#if errorMsg}
          <div
            role="alert"
            class="bg-red-900/20 border border-red-500/30 rounded-lg p-3 text-sm text-red-300 flex items-start gap-2.5"
          >
            <WarningCircle size={18} class="shrink-0 mt-0.5 text-red-400" aria-hidden="true" />
            <span>{errorMsg}</span>
          </div>
        {/if}

        <form on:submit|preventDefault={handleSubmit} class="space-y-4">
          <div>
            <label for="forgot-identifier" class="block text-xs font-semibold text-slate-300 mb-1.5">
              {$t("auth.forgot.identifierLabel")}
            </label>
            <input
              id="forgot-identifier"
              type="text"
              autocomplete="email"
              bind:value={identifier}
              placeholder={$t("auth.forgot.identifierPlaceholder")}
              required
              class="w-full min-h-[44px] px-4 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-[#E1242E] transition-colors"
            />
          </div>

          <TurnstileWidget
            bind:this={turnstileWidget}
            bind:enabled={turnstileEnabled}
            bind:token={turnstileToken}
            locale={$language}
          />

          <button
            type="submit"
            disabled={!canSubmit}
            class="w-full min-h-[44px] py-2.5 px-4 rounded-xl bg-[#E1242E] hover:bg-[#c81e27] disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold text-sm transition-all flex items-center justify-center gap-2 cursor-pointer shadow-sm"
          >
            {#if isSubmitting}
              <CircleNotch size={16} class="animate-spin" aria-hidden="true" />
              <span>{$t("auth.forgot.loading")}</span>
            {:else}
              <span>{$t("auth.forgot.submit")}</span>
            {/if}
          </button>
        </form>

        <div class="pt-2 border-t border-white/5 text-center text-xs text-slate-400">
          <a href="/login" class="inline-flex items-center justify-center min-h-[44px] px-3 text-[#E1242E] hover:underline font-semibold">
            {$t("auth.forgot.backToLogin")}
          </a>
        </div>
      {/if}
    </div>

    <div class="mt-6 flex items-center justify-center gap-1.5 text-xs text-slate-500">
      <ShieldCheck size={14} class="text-slate-400" aria-hidden="true" />
      <span>{$t("auth.login.securityFooter")}</span>
    </div>
  </div>
</div>
