<script lang="ts">
  import { onDestroy, onMount } from "svelte";
  import { goto } from "$app/navigation";
  import { page } from "$app/stores";
  import { t, language, toggleLanguage } from "../../lib/i18n";
  import { isDesktopAppMode } from "../../utils/marketRoutes";
  import {
    loginAccount,
    registerAccount,
    resendVerificationEmail,
  } from "../../services/authService";
  import { applySession, authState } from "../../controllers/authController";
  import TurnstileWidget from "./TurnstileWidget.svelte";
  import {
    CheckCircle,
    CircleNotch,
    EnvelopeSimple,
    Eye,
    EyeSlash,
    ShieldCheck,
    Translate,
    WarningCircle,
  } from "phosphor-svelte";

  export let mode: "login" | "register" = "login";

  let identifier = "";
  let fullName = "";
  let username = "";
  let email = "";
  let phoneNumber = "";
  let password = "";
  let confirmPassword = "";

  let showPassword = false;
  let showConfirmPassword = false;
  let isSubmitting = false;
  let errorMsg: string | null = null;
  let statusMsg: string | null = null;

  let turnstileEnabled = false;
  let turnstileToken: string | null = null;
  let turnstileWidget: TurnstileWidget | null = null;

  let pendingVerificationEmail: string | null = null;
  let showResendFromLogin = false;
  let resendingEmail = false;
  let resendCooldown = 0;
  let cooldownTimer: ReturnType<typeof setInterval> | null = null;
  let desktopApp = false;

  onMount(() => {
    desktopApp = isDesktopAppMode();
  });

  const nextTarget = "/terminal";

  $: resetBanner = mode === "login" && $page.url.searchParams.get("reset") === "1";

  $: if ($authState.initialized && $authState.authenticated) {
    goto(nextTarget, { replaceState: true });
  }

  $: canSubmit =
    mode === "login"
      ? identifier.trim().length >= 2 && password.length >= 6 && !isSubmitting && (!turnstileEnabled || Boolean(turnstileToken))
      : fullName.trim().length >= 2 &&
        username.trim().length >= 3 &&
        email.trim().length >= 5 &&
        phoneNumber.trim().length >= 8 &&
        password.length >= 8 &&
        confirmPassword === password &&
        !isSubmitting &&
        (!turnstileEnabled || Boolean(turnstileToken));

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

  async function handleResendActivation(targetIdentifier: string): Promise<void> {
    if (!targetIdentifier.trim() || resendingEmail || resendCooldown > 0) return;
    resendingEmail = true;
    errorMsg = null;
    statusMsg = null;
    try {
      const res = await resendVerificationEmail({
        identifier: targetIdentifier.trim(),
        locale: $language,
      });
      statusMsg = res.message || $t("auth.verify.resendSuccess");
      startCooldown(res.cooldown_seconds ?? 60);
    } catch (err: any) {
      errorMsg = err?.message || "Failed to resend verification email";
    } finally {
      resendingEmail = false;
    }
  }

  async function handleSubmit(): Promise<void> {
    errorMsg = null;
    statusMsg = null;
    showResendFromLogin = false;

    if (mode === "register" && password !== confirmPassword) {
      errorMsg = $t("auth.register.passwordMismatch");
      return;
    }
    if (turnstileEnabled && !turnstileToken) {
      errorMsg = $t("auth.register.turnstileRequired");
      return;
    }

    isSubmitting = true;
    try {
      if (mode === "login") {
        const session = await loginAccount({
          identifier: identifier.trim(),
          password,
          turnstile_token: turnstileToken,
        });
        applySession(session);
        await goto(nextTarget, { replaceState: true });
      } else {
        const res = await registerAccount({
          full_name: fullName.trim(),
          username: username.trim().toLowerCase(),
          email: email.trim().toLowerCase(),
          phone_number: phoneNumber.trim(),
          password,
          turnstile_token: turnstileToken,
          locale: $language,
        });
        if (res.requires_email_verification || !res.access_token || !res.account) {
          pendingVerificationEmail = res.email || email.trim().toLowerCase();
          statusMsg = res.message;
          startCooldown(60);
        } else {
          applySession({
            status: res.status,
            token_type: res.token_type,
            access_token: res.access_token,
            expires_in: res.expires_in,
            account: res.account,
          });
          await goto(nextTarget, { replaceState: true });
        }
      }
    } catch (err: any) {
      errorMsg = err?.message || "Authentication failed";
      if (
        mode === "login" &&
        err?.status === 403 &&
        /aktivasi|verifikasi|verified/i.test(String(errorMsg))
      ) {
        showResendFromLogin = true;
      }
      turnstileWidget?.reset();
    } finally {
      isSubmitting = false;
    }
  }
</script>

<div class="min-h-[100dvh] bg-[#090D16] text-white flex flex-col items-center justify-center p-4 relative">
  <!-- Top-Right Language Switcher -->
  <div class="fixed top-4 right-4 z-20 flex items-center gap-2">
    <button
      type="button"
      on:click={toggleLanguage}
      class="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 border border-white/10 text-white transition-all shadow-sm cursor-pointer min-h-[44px]"
      title="Ganti Bahasa / Switch Language"
    >
      <Translate size={14} class="text-[#E1242E]" />
      <span>{$language === "id" ? "🇮🇩 ID" : "🇺🇸 EN"}</span>
    </button>
  </div>

  <div class="w-full max-w-md py-8">
    <!-- Centered Header with Tab Logo -->
    <div class="text-center mb-8">
      {#if desktopApp}
        <div
          class="inline-flex items-center justify-center w-14 h-14 rounded-full overflow-hidden border border-amber-500/40 mb-4"
          aria-label="AlterAI Market ID"
        >
          <img src="/assets/logos/aimarket-logo.webp" alt="AlterAI Market ID" width="56" height="56" class="w-full h-full object-cover rounded-full" />
        </div>
      {:else}
        <a
          href="/"
          class="inline-flex items-center justify-center w-14 h-14 rounded-full overflow-hidden border border-amber-500/40 hover:border-[#E1242E]/60 mb-4 transition-all hover:scale-105"
          aria-label="AlterAI Market ID Home"
        >
          <img src="/assets/logos/aimarket-logo.webp" alt="AlterAI Market ID" width="56" height="56" class="w-full h-full object-cover rounded-full" />
        </a>
      {/if}
      <h1 class="text-2xl font-semibold text-white mb-2 font-outfit tracking-tight">
        {mode === "login" ? $t("auth.login.title") : $t("auth.register.title")}
      </h1>
      <p class="text-sm text-slate-400">
        {mode === "login" ? $t("auth.login.subtitle") : $t("auth.register.subtitle")}
      </p>
    </div>

    <!-- Centered Card Surface (Akademi Crypto Auth Geometry, Tonal Obsidian) -->
    <div class="p-6 sm:p-8 rounded-lg border border-white/10 bg-[#0A0E17] shadow-sm space-y-6">
      {#if pendingVerificationEmail}
        <div class="text-center space-y-4 py-2">
          <div class="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400">
            <EnvelopeSimple size={24} aria-hidden="true" />
          </div>
          <div class="space-y-2">
            <h2 class="text-lg font-semibold text-white font-outfit">
              {$t("auth.verify.checkEmailTitle")}
            </h2>
            <p class="text-sm text-slate-300 leading-relaxed">
              {$t("auth.verify.checkEmailSubtitle").replace("{email}", pendingVerificationEmail)}
            </p>
          </div>

          {#if statusMsg}
            <div role="status" class="rounded-lg p-3 text-xs text-emerald-300 bg-emerald-950/30 border border-emerald-500/30">
              {statusMsg}
            </div>
          {/if}
          {#if errorMsg}
            <div role="alert" class="rounded-lg p-3 text-xs text-red-300 bg-red-900/20 border border-red-500/30">
              {errorMsg}
            </div>
          {/if}

          <div class="space-y-3 pt-2">
            <button
              type="button"
              disabled={resendingEmail || resendCooldown > 0}
              on:click={() => handleResendActivation(pendingVerificationEmail || "")}
              class="w-full min-h-[44px] py-2.5 px-4 rounded-xl bg-slate-800 hover:bg-slate-700 disabled:opacity-50 disabled:cursor-not-allowed border border-white/10 text-white font-semibold text-sm transition-colors flex items-center justify-center gap-2 cursor-pointer"
            >
              {#if resendingEmail}
                <CircleNotch size={16} class="animate-spin" aria-hidden="true" />
                <span>{$t("auth.verify.resending")}</span>
              {:else if resendCooldown > 0}
                <span>{$t("auth.verify.resendCooldown").replace("{sec}", String(resendCooldown))}</span>
              {:else}
                <span>{$t("auth.verify.resendButton")}</span>
              {/if}
            </button>

            <a
              href="/login"
              class="w-full min-h-[44px] py-2.5 px-4 rounded-xl bg-[#E1242E] hover:bg-[#c81e27] text-white font-semibold text-sm transition-colors flex items-center justify-center"
            >
              {$t("auth.verify.backToLogin")}
            </a>
          </div>
        </div>
      {:else}
      {#if resetBanner}
        <div
          role="status"
          class="bg-emerald-950/30 border border-emerald-500/30 rounded-lg p-3 text-sm text-emerald-300 flex items-start gap-2.5"
        >
          <CheckCircle size={18} class="shrink-0 mt-0.5 text-emerald-400" aria-hidden="true" />
          <span>{$t("auth.reset.successTitle")}</span>
        </div>
      {/if}

      {#if statusMsg}
        <div
          role="status"
          class="bg-emerald-950/30 border border-emerald-500/30 rounded-lg p-3 text-sm text-emerald-300 flex items-start gap-2.5"
        >
          <CheckCircle size={18} class="shrink-0 mt-0.5 text-emerald-400" aria-hidden="true" />
          <span>{statusMsg}</span>
        </div>
      {/if}

      {#if errorMsg}
        <div
          role="alert"
          class="bg-red-900/20 border border-red-500/30 rounded-lg p-3 text-sm text-red-300 space-y-2.5"
        >
          <div class="flex items-start gap-2.5">
            <WarningCircle size={18} class="shrink-0 mt-0.5 text-red-400" aria-hidden="true" />
            <span>{errorMsg}</span>
          </div>
          {#if showResendFromLogin}
            <button
              type="button"
              disabled={resendingEmail || resendCooldown > 0}
              on:click={() => handleResendActivation(identifier)}
              class="w-full min-h-[44px] px-3 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 disabled:opacity-50 border border-white/10 text-xs font-semibold text-white transition-colors cursor-pointer"
            >
              {#if resendingEmail}
                {$t("auth.verify.resending")}
              {:else if resendCooldown > 0}
                {$t("auth.verify.resendCooldown").replace("{sec}", String(resendCooldown))}
              {:else}
                {$t("auth.verify.resendButton")}
              {/if}
            </button>
          {/if}
        </div>
      {/if}

      <form on:submit|preventDefault={handleSubmit} class="space-y-4">
        {#if mode === "login"}
          <div>
            <label for="auth-identifier" class="block text-xs font-semibold text-slate-300 mb-1.5">
              {$t("auth.login.identifierLabel")}
            </label>
            <input
              id="auth-identifier"
              type="text"
              autocomplete="username"
              bind:value={identifier}
              placeholder={$t("auth.login.identifierPlaceholder")}
              required
              class="w-full min-h-[44px] px-4 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-[#E1242E] transition-colors"
            />
          </div>
        {:else}
          <div>
            <label for="auth-fullname" class="block text-xs font-semibold text-slate-300 mb-1.5">
              {$t("auth.register.fullNameLabel")}
            </label>
            <input
              id="auth-fullname"
              type="text"
              autocomplete="name"
              bind:value={fullName}
              placeholder={$t("auth.register.fullNamePlaceholder")}
              required
              class="w-full min-h-[44px] px-4 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-[#E1242E] transition-colors"
            />
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label for="auth-username" class="block text-xs font-semibold text-slate-300 mb-1.5">
                {$t("auth.register.usernameLabel")}
              </label>
              <input
                id="auth-username"
                type="text"
                autocomplete="username"
                bind:value={username}
                placeholder={$t("auth.register.usernamePlaceholder")}
                required
                class="w-full min-h-[44px] px-4 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-[#E1242E] transition-colors"
              />
            </div>

            <div>
              <label for="auth-phone" class="block text-xs font-semibold text-slate-300 mb-1.5">
                {$t("auth.register.phoneLabel")}
              </label>
              <input
                id="auth-phone"
                type="tel"
                autocomplete="tel"
                bind:value={phoneNumber}
                placeholder={$t("auth.register.phonePlaceholder")}
                required
                class="w-full min-h-[44px] px-4 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-[#E1242E] transition-colors"
              />
            </div>
          </div>

          <div>
            <label for="auth-email" class="block text-xs font-semibold text-slate-300 mb-1.5">
              {$t("auth.register.emailLabel")}
            </label>
            <input
              id="auth-email"
              type="email"
              autocomplete="email"
              bind:value={email}
              placeholder={$t("auth.register.emailPlaceholder")}
              required
              class="w-full min-h-[44px] px-4 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-[#E1242E] transition-colors"
            />
          </div>
        {/if}

        <div>
          <div class="flex items-center justify-between gap-2 mb-1.5">
            <label for="auth-password" class="block text-xs font-semibold text-slate-300">
              {mode === "login" ? $t("auth.login.passwordLabel") : $t("auth.register.passwordLabel")}
            </label>
            {#if mode === "login"}
              <a
                href="/forgot-password"
                class="text-xs font-semibold text-[#E1242E] hover:underline py-1"
              >
                {$t("auth.login.forgotPasswordLink")}
              </a>
            {/if}
          </div>
          <div class="relative">
            {#if showPassword}
              <input
                id="auth-password"
                type="text"
                autocomplete={mode === "login" ? "current-password" : "new-password"}
                bind:value={password}
                placeholder={$t("auth.login.passwordPlaceholder")}
                required
                class="w-full min-h-[44px] pl-4 pr-12 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-[#E1242E] transition-colors"
              />
            {:else}
              <input
                id="auth-password"
                type="password"
                autocomplete={mode === "login" ? "current-password" : "new-password"}
                bind:value={password}
                placeholder={$t("auth.login.passwordPlaceholder")}
                required
                class="w-full min-h-[44px] pl-4 pr-12 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-[#E1242E] transition-colors"
              />
            {/if}
            <button
              type="button"
              on:click={() => (showPassword = !showPassword)}
              class="absolute right-0 top-0 h-full min-w-[44px] flex items-center justify-center text-slate-400 hover:text-white cursor-pointer"
              aria-label={showPassword ? $t("auth.login.hidePassword") : $t("auth.login.showPassword")}
            >
              {#if showPassword}
                <EyeSlash size={18} />
              {:else}
                <Eye size={18} />
              {/if}
            </button>
          </div>
        </div>

        {#if mode === "register"}
          <div>
            <label for="auth-confirm-password" class="block text-xs font-semibold text-slate-300 mb-1.5">
              {$t("auth.register.confirmPasswordLabel")}
            </label>
            <div class="relative">
              {#if showConfirmPassword}
                <input
                  id="auth-confirm-password"
                  type="text"
                  autocomplete="new-password"
                  bind:value={confirmPassword}
                  placeholder={$t("auth.register.confirmPasswordPlaceholder")}
                  required
                  class="w-full min-h-[44px] pl-4 pr-12 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-[#E1242E] transition-colors"
                />
              {:else}
                <input
                  id="auth-confirm-password"
                  type="password"
                  autocomplete="new-password"
                  bind:value={confirmPassword}
                  placeholder={$t("auth.register.confirmPasswordPlaceholder")}
                  required
                  class="w-full min-h-[44px] pl-4 pr-12 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-[#E1242E] transition-colors"
                />
              {/if}
              <button
                type="button"
                on:click={() => (showConfirmPassword = !showConfirmPassword)}
                class="absolute right-0 top-0 h-full min-w-[44px] flex items-center justify-center text-slate-400 hover:text-white cursor-pointer"
                aria-label={showConfirmPassword ? $t("auth.login.hidePassword") : $t("auth.login.showPassword")}
              >
                {#if showConfirmPassword}
                  <EyeSlash size={18} />
                {:else}
                  <Eye size={18} />
                {/if}
              </button>
            </div>
          </div>
        {/if}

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
            <CircleNotch size={16} class="animate-spin" />
            <span>{mode === "login" ? $t("auth.login.loading") : $t("auth.register.loading")}</span>
          {:else}
            <span>{mode === "login" ? $t("auth.login.submit") : $t("auth.register.submit")}</span>
          {/if}
        </button>
      </form>

      <div class="pt-2 border-t border-white/5 text-center text-xs text-slate-400">
        {#if mode === "login"}
          <span>{$t("auth.login.noAccount")}</span>
          <a
            href="/register"
            class="ml-1 text-[#E1242E] hover:underline font-semibold"
          >
            {$t("auth.login.registerLink")}
          </a>
        {:else}
          <span>{$t("auth.register.hasAccount")}</span>
          <a
            href="/login"
            class="ml-1 text-[#E1242E] hover:underline font-semibold"
          >
            {$t("auth.register.loginLink")}
          </a>
        {/if}
      </div>
      {/if}
    </div>

    <div class="mt-6 flex items-center justify-center gap-1.5 text-xs text-slate-500">
      <ShieldCheck size={14} class="text-slate-400" />
      <span>{$t("auth.login.securityFooter")}</span>
    </div>
  </div>
</div>
