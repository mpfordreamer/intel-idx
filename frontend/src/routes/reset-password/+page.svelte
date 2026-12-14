<script lang="ts">
  import { onMount } from "svelte";
  import { goto } from "$app/navigation";
  import { page } from "$app/stores";
  import { t, language, toggleLanguage } from "../../lib/i18n";
  import {
    confirmPasswordReset,
    validateResetToken,
  } from "../../services/authService";
  import {
    CheckCircle,
    CircleNotch,
    Eye,
    EyeSlash,
    ShieldCheck,
    Translate,
    WarningCircle,
  } from "phosphor-svelte";

  let token = "";
  let validating = true;
  let tokenValid = false;
  let tokenMessage = "";

  let newPassword = "";
  let confirmPassword = "";
  let showNewPwd = false;
  let showConfirmPwd = false;
  let isSubmitting = false;
  let errorMsg: string | null = null;
  let resetSuccessMsg: string | null = null;

  $: canSubmit =
    tokenValid &&
    newPassword.length >= 8 &&
    confirmPassword === newPassword &&
    !isSubmitting;

  onMount(async () => {
    token = ($page.url.searchParams.get("token") || "").trim();
    if (!token) {
      validating = false;
      tokenValid = false;
      tokenMessage = $t("auth.reset.invalidTitle");
      return;
    }

    try {
      const res = await validateResetToken(token, $language);
      tokenValid = Boolean(res.valid);
      tokenMessage = res.message;
    } catch (err: any) {
      tokenValid = false;
      tokenMessage = err?.message || $t("auth.reset.invalidTitle");
    } finally {
      validating = false;
    }
  });

  async function handleSubmit(): Promise<void> {
    errorMsg = null;
    if (newPassword !== confirmPassword) {
      errorMsg = $t("auth.register.passwordMismatch");
      return;
    }

    isSubmitting = true;
    try {
      const res = await confirmPasswordReset({
        token,
        new_password: newPassword,
        locale: $language,
      });
      resetSuccessMsg = res.message;
      await goto("/login?reset=1", { replaceState: true });
    } catch (err: any) {
      errorMsg = err?.message || "Failed to reset password";
    } finally {
      isSubmitting = false;
    }
  }
</script>

<svelte:head>
  <title>{$t("auth.reset.title")} | AlterAI Market ID</title>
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
        {$t("auth.reset.title")}
      </h1>
      <p class="text-sm text-slate-400">
        {$t("auth.reset.subtitle")}
      </p>
    </div>

    <div class="p-6 sm:p-8 rounded-lg border border-white/10 bg-[#0A0E17] shadow-sm space-y-6">
      {#if validating}
        <div class="py-6 flex flex-col items-center justify-center gap-3 text-slate-300 text-sm">
          <CircleNotch size={24} class="animate-spin text-[#E1242E]" aria-hidden="true" />
          <span>{$t("auth.reset.validating")}</span>
        </div>
      {:else if resetSuccessMsg}
        <div class="space-y-4">
          <div
            role="status"
            class="bg-emerald-950/30 border border-emerald-500/30 rounded-lg p-4 text-sm text-emerald-300 flex items-start gap-2.5"
          >
            <CheckCircle size={18} class="shrink-0 mt-0.5 text-emerald-400" aria-hidden="true" />
            <span>{resetSuccessMsg}</span>
          </div>
          <a
            href="/login?reset=1"
            class="w-full min-h-[44px] py-2.5 px-4 rounded-xl bg-[#E1242E] hover:bg-[#c81e27] text-white font-semibold text-sm transition-colors flex items-center justify-center"
          >
            {$t("auth.reset.goToLogin")}
          </a>
        </div>
      {:else if !tokenValid}
        <div class="space-y-4">
          <div
            role="alert"
            class="bg-red-900/20 border border-red-500/30 rounded-lg p-4 text-sm text-red-300 space-y-1.5"
          >
            <div class="flex items-start gap-2.5 font-semibold text-red-200">
              <WarningCircle size={18} class="shrink-0 mt-0.5 text-red-400" aria-hidden="true" />
              <span>{$t("auth.reset.invalidTitle")}</span>
            </div>
            <p class="text-xs text-red-200/90 leading-relaxed">{tokenMessage}</p>
          </div>
          <a
            href="/forgot-password"
            class="w-full min-h-[44px] py-2.5 px-4 rounded-xl bg-[#E1242E] hover:bg-[#c81e27] text-white font-semibold text-sm transition-colors flex items-center justify-center"
          >
            {$t("auth.reset.requestNewLink")}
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
            <label for="reset-new-pwd" class="block text-xs font-semibold text-slate-300 mb-1.5">
              {$t("auth.reset.newPasswordLabel")}
            </label>
            <div class="relative">
              {#if showNewPwd}
                <input
                  id="reset-new-pwd"
                  type="text"
                  autocomplete="new-password"
                  bind:value={newPassword}
                  required
                  minlength={8}
                  class="w-full min-h-[44px] pl-4 pr-12 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white focus:outline-none focus:border-[#E1242E] transition-colors"
                />
              {:else}
                <input
                  id="reset-new-pwd"
                  type="password"
                  autocomplete="new-password"
                  bind:value={newPassword}
                  required
                  minlength={8}
                  class="w-full min-h-[44px] pl-4 pr-12 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white focus:outline-none focus:border-[#E1242E] transition-colors"
                />
              {/if}
              <button
                type="button"
                on:click={() => (showNewPwd = !showNewPwd)}
                class="absolute right-0 top-0 h-full min-w-[44px] flex items-center justify-center text-slate-400 hover:text-white cursor-pointer"
                aria-label={showNewPwd ? $t("auth.login.hidePassword") : $t("auth.login.showPassword")}
              >
                {#if showNewPwd}
                  <EyeSlash size={18} aria-hidden="true" />
                {:else}
                  <Eye size={18} aria-hidden="true" />
                {/if}
              </button>
            </div>
          </div>

          <div>
            <label for="reset-confirm-pwd" class="block text-xs font-semibold text-slate-300 mb-1.5">
              {$t("auth.reset.confirmPasswordLabel")}
            </label>
            <div class="relative">
              {#if showConfirmPwd}
                <input
                  id="reset-confirm-pwd"
                  type="text"
                  autocomplete="new-password"
                  bind:value={confirmPassword}
                  required
                  minlength={8}
                  class="w-full min-h-[44px] pl-4 pr-12 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white focus:outline-none focus:border-[#E1242E] transition-colors"
                />
              {:else}
                <input
                  id="reset-confirm-pwd"
                  type="password"
                  autocomplete="new-password"
                  bind:value={confirmPassword}
                  required
                  minlength={8}
                  class="w-full min-h-[44px] pl-4 pr-12 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white focus:outline-none focus:border-[#E1242E] transition-colors"
                />
              {/if}
              <button
                type="button"
                on:click={() => (showConfirmPwd = !showConfirmPwd)}
                class="absolute right-0 top-0 h-full min-w-[44px] flex items-center justify-center text-slate-400 hover:text-white cursor-pointer"
                aria-label={showConfirmPwd ? $t("auth.login.hidePassword") : $t("auth.login.showPassword")}
              >
                {#if showConfirmPwd}
                  <EyeSlash size={18} aria-hidden="true" />
                {:else}
                  <Eye size={18} aria-hidden="true" />
                {/if}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={!canSubmit}
            class="w-full min-h-[44px] py-2.5 px-4 rounded-xl bg-[#E1242E] hover:bg-[#c81e27] disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold text-sm transition-all flex items-center justify-center gap-2 cursor-pointer shadow-sm"
          >
            {#if isSubmitting}
              <CircleNotch size={16} class="animate-spin" aria-hidden="true" />
              <span>{$t("auth.reset.loading")}</span>
            {:else}
              <span>{$t("auth.reset.submit")}</span>
            {/if}
          </button>
        </form>
      {/if}
    </div>

    <div class="mt-6 flex items-center justify-center gap-1.5 text-xs text-slate-500">
      <ShieldCheck size={14} class="text-slate-400" aria-hidden="true" />
      <span>{$t("auth.login.securityFooter")}</span>
    </div>
  </div>
</div>
