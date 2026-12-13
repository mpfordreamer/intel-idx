<script lang="ts">
  import { onDestroy, onMount } from "svelte";
  import { page } from "$app/stores";
  import { t, language, toggleLanguage } from "../../lib/i18n";
  import {
    resendVerificationEmail,
    verifyEmailToken,
  } from "../../services/authService";
  import { applySession } from "../../controllers/authController";
  import {
    CheckCircle,
    CircleNotch,
    ShieldCheck,
    Translate,
    WarningCircle,
  } from "phosphor-svelte";

  let status: "verifying" | "success" | "error" = "verifying";
  let errorMsg = "";

  let resendIdentifier = "";
  let resending = false;
  let resendStatusMsg: string | null = null;
  let resendErrorMsg: string | null = null;
  let resendCooldown = 0;
  let cooldownTimer: ReturnType<typeof setInterval> | null = null;

  function startCooldown(seconds: number = 60): void {
    if (cooldownTimer) {
      clearInterval(cooldownTimer);
      cooldownTimer = null;
    }
    resendCooldown = Math.max(0, seconds);
    if (resendCooldown <= 0) return;
    cooldownTimer = setInterval(() => {
      resendCooldown = Math.max(0, resendCooldown - 1);
      if (resendCooldown <= 0 && cooldownTimer) {
        clearInterval(cooldownTimer);
        cooldownTimer = null;
      }
    }, 1000);
  }

  onDestroy(() => {
    if (cooldownTimer) {
      clearInterval(cooldownTimer);
      cooldownTimer = null;
    }
  });

  onMount(async () => {
    const token = ($page.url.searchParams.get("token") || "").trim();
    if (!token) {
      status = "error";
      errorMsg = $t("auth.verify.missingToken");
      return;
    }

    try {
      const session = await verifyEmailToken(token, $language);
      applySession(session);
      status = "success";
    } catch (err: any) {
      status = "error";
      errorMsg = err?.message || $t("auth.verify.errorTitle");
    }
  });

  async function handleResend(): Promise<void> {
    if (!resendIdentifier.trim() || resending || resendCooldown > 0) return;
    resending = true;
    resendErrorMsg = null;
    resendStatusMsg = null;
    try {
      const res = await resendVerificationEmail({
        identifier: resendIdentifier.trim(),
        locale: $language,
      });
      resendStatusMsg = res.message;
      startCooldown(res.cooldown_seconds ?? 60);
    } catch (err: any) {
      resendErrorMsg = err?.message || "Failed to resend activation email";
    } finally {
      resending = false;
    }
  }
</script>

<svelte:head>
  <title>{$t("auth.verify.successTitle")} | AI Market ID</title>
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
        aria-label="AI Market ID Home"
      >
        <img src="/assets/logos/aimarket-logo.webp" alt="AI Market ID" width="56" height="56" class="w-full h-full object-cover rounded-full" />
      </a>
      <h1 class="text-2xl font-semibold text-white mb-2 font-outfit tracking-tight">
        {#if status === "verifying"}
          {$t("auth.verify.verifyingTitle")}
        {:else if status === "success"}
          {$t("auth.verify.successTitle")}
        {:else}
          {$t("auth.verify.errorTitle")}
        {/if}
      </h1>
    </div>

    <div class="p-6 sm:p-8 rounded-lg border border-white/10 bg-[#0A0E17] shadow-sm space-y-6">
      {#if status === "verifying"}
        <div class="py-6 flex flex-col items-center justify-center gap-3 text-slate-300 text-sm text-center">
          <CircleNotch size={26} class="animate-spin text-[#E1242E]" aria-hidden="true" />
          <span>{$t("auth.verify.verifyingSubtitle")}</span>
        </div>
      {:else if status === "success"}
        <div class="space-y-4">
          <div
            role="status"
            class="bg-emerald-950/30 border border-emerald-500/30 rounded-lg p-4 text-sm text-emerald-300 flex items-start gap-2.5"
          >
            <CheckCircle size={18} class="shrink-0 mt-0.5 text-emerald-400" aria-hidden="true" />
            <span>{$t("auth.verify.successSubtitle")}</span>
          </div>

          <a
            href="/market-system?market=home"
            class="w-full min-h-[44px] py-2.5 px-4 rounded-xl bg-[#E1242E] hover:bg-[#c81e27] text-white font-semibold text-sm transition-colors flex items-center justify-center"
          >
            {$t("auth.verify.continueBtn")}
          </a>
        </div>
      {:else}
        <div class="space-y-4">
          <div
            role="alert"
            class="bg-red-900/20 border border-red-500/30 rounded-lg p-4 text-sm text-red-300 flex items-start gap-2.5"
          >
            <WarningCircle size={18} class="shrink-0 mt-0.5 text-red-400" aria-hidden="true" />
            <span>{errorMsg}</span>
          </div>

          <form on:submit|preventDefault={handleResend} class="space-y-3 pt-2 border-t border-white/5">
            <div>
              <label for="verify-resend-ident" class="block text-xs font-semibold text-slate-300 mb-1.5">
                {$t("auth.verify.resendHintLabel")}
              </label>
              <input
                id="verify-resend-ident"
                type="text"
                bind:value={resendIdentifier}
                placeholder={$t("auth.verify.resendPlaceholder")}
                required
                class="w-full min-h-[44px] px-4 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-[#E1242E] transition-colors"
              />
            </div>

            {#if resendStatusMsg}
              <div role="status" class="rounded-lg p-3 text-xs text-emerald-300 bg-emerald-950/30 border border-emerald-500/30">
                {resendStatusMsg}
              </div>
            {/if}
            {#if resendErrorMsg}
              <div role="alert" class="rounded-lg p-3 text-xs text-red-300 bg-red-900/20 border border-red-500/30">
                {resendErrorMsg}
              </div>
            {/if}

            <button
              type="submit"
              disabled={!resendIdentifier.trim() || resending || resendCooldown > 0}
              class="w-full min-h-[44px] py-2.5 px-4 rounded-xl bg-[#E1242E] hover:bg-[#c81e27] disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold text-sm transition-colors flex items-center justify-center gap-2 cursor-pointer"
            >
              {#if resending}
                <CircleNotch size={16} class="animate-spin" aria-hidden="true" />
                <span>{$t("auth.verify.resending")}</span>
              {:else if resendCooldown > 0}
                <span>{$t("auth.verify.resendCooldown").replace("{sec}", String(resendCooldown))}</span>
              {:else}
                <span>{$t("auth.verify.resendButton")}</span>
              {/if}
            </button>
          </form>

          <div class="text-center pt-1">
            <a href="/login" class="inline-flex items-center justify-center min-h-[44px] px-3 text-xs text-slate-300 hover:text-white hover:underline">
              {$t("auth.verify.backToLogin")}
            </a>
          </div>
        </div>
      {/if}
    </div>

    <div class="mt-6 flex items-center justify-center gap-1.5 text-xs text-slate-500">
      <ShieldCheck size={14} class="text-slate-400" aria-hidden="true" />
      <span>{$t("auth.login.securityFooter")}</span>
    </div>
  </div>
</div>
