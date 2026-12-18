<script lang="ts">
  import { onMount, onDestroy } from "svelte";
  import Navbar from "../../components/layout/Navbar.svelte";
  import Footer from "../../components/layout/Footer.svelte";
  import { t } from "../../lib/i18n";
  import { authState } from "../../controllers/authController";
  import {
    getVerifiedDonationUrl,
    isDesktopAppMode,
    MARKET_ROUTE_BY_TYPE,
  } from "../../utils/marketRoutes";
  import {
    Heart,
    CaretLeft,
    ArrowSquareOut,
    QrCode,
    Users,
    Copy,
    Check,
    Bank,
    WhatsappLogo,
  } from "phosphor-svelte";

  const QRIS_IMAGE_PATH = "/assets/qris-ternakautomation.jpeg";
  const BANK_NAME = "BLU ( BCA Digital )";
  const BANK_ACCOUNT_NUMBER = "005449034471";
  const BANK_ACCOUNT_HOLDER = "I Dewa Gede Mahesta Parawangsa";
  const SUPPORT_WHATSAPP_DISPLAY = "085128071646";
  const SUPPORT_WHATSAPP_URL = "https://wa.me/6285128071646";
  const donationUrl = getVerifiedDonationUrl(import.meta.env.VITE_DONATION_URL);

  let desktopApp = false;
  let copiedAccount = false;
  let copyTimer: ReturnType<typeof setTimeout> | null = null;

  onMount(() => {
    desktopApp = isDesktopAppMode();
  });

  onDestroy(() => {
    if (copyTimer) {
      clearTimeout(copyTimer);
      copyTimer = null;
    }
  });

  async function handleCopyAccountNumber(): Promise<void> {
    if (typeof navigator === "undefined" || !navigator.clipboard) return;
    try {
      await navigator.clipboard.writeText(BANK_ACCOUNT_NUMBER);
      copiedAccount = true;
      if (copyTimer) clearTimeout(copyTimer);
      copyTimer = setTimeout(() => {
        copiedAccount = false;
      }, 2000);
    } catch {
      copiedAccount = false;
    }
  }

  $: backHref =
    desktopApp || $authState.authenticated ? MARKET_ROUTE_BY_TYPE.home : "/";
  $: backLabel =
    desktopApp || $authState.authenticated
      ? $t("terminal.backToTerminal")
      : $t("donate.back");
</script>

<svelte:head>
  <title>{$t("donate.title")} - AlterAI Market ID</title>
</svelte:head>

<div class="min-h-screen flex flex-col bg-[#090D16] text-white font-inter">
  {#if !desktopApp}
    <Navbar />
  {/if}

  <main
    class="flex-1 max-w-4xl w-full mx-auto px-4 py-8 md:py-12 flex flex-col items-center"
  >
    <!-- Top Back Navigation -->
    <div class="w-full flex items-center justify-between gap-3 mb-6">
      <a
        href={backHref}
        class="inline-flex items-center gap-1.5 min-h-[44px] text-xs text-slate-400 hover:text-white transition-colors cursor-pointer"
      >
        <CaretLeft size={16} />
        <span>{backLabel}</span>
      </a>
      <div class="flex items-center gap-2 text-xs text-slate-400 font-mono">
        <span class="inline-flex rounded-full h-2 w-2 bg-[#E1242E]"></span>
        <span class="text-rose-300 font-semibold">
          {$t("donate.activeBadge")}
        </span>
      </div>
    </div>

    <!-- Support / Donation Card (Aligned cleanly with /connect layout) -->
    <div
      class="glass-card !rounded w-full p-6 sm:p-10 md:p-12 border-white/10 text-center shadow-2xl relative overflow-hidden"
    >
      <div
        class="w-16 h-16 rounded-full bg-[#E1242E]/15 border border-[#E1242E]/35 text-[#E1242E] flex items-center justify-center mx-auto mb-4"
      >
        <Heart size={32} weight="fill" />
      </div>

      <div
        class="inline-flex items-center gap-1.5 px-3 py-1 rounded bg-[#E1242E]/10 border border-[#E1242E]/30 text-xs font-semibold text-rose-300 mb-3"
      >
        <Heart size={13} weight="fill" />
        <span>{$t("donate.badge")}</span>
      </div>

      <h1
        class="font-outfit font-extrabold text-2xl sm:text-3xl text-white mb-4 tracking-tight"
      >
        {$t("donate.title")}
      </h1>

      <p class="max-w-xl mx-auto text-sm text-slate-300 leading-relaxed mb-8">
        {$t("donate.subtitle")}
      </p>

      <!-- Official QRIS Container -->
      <div
        class="max-w-xs sm:max-w-sm w-full bg-white rounded-xl mx-auto p-3.5 flex flex-col items-center justify-center shadow-xl border border-[#E1242E]/40"
      >
        <img
          src={QRIS_IMAGE_PATH}
          alt="QRIS Ternak Automation - I Dewa Gede Mahesta Parawangsa"
          class="w-full h-auto object-contain rounded-lg"
          loading="eager"
        />
      </div>

      <div
        class="flex items-center justify-center gap-1.5 text-xs text-slate-400 mt-3 font-mono"
      >
        <QrCode size={15} class="text-rose-400 shrink-0" />
        <span>{$t("donate.qrHint")}</span>
      </div>

      <!-- Official Bank Transfer Details -->
      <div
        class="mt-6 max-w-md mx-auto rounded-xl bg-slate-950/75 border border-white/10 p-5 text-left space-y-3"
      >
        <div
          class="flex items-center justify-between gap-2 pb-2.5 border-b border-white/10"
        >
          <div
            class="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-200"
          >
            <Bank size={16} weight="fill" class="text-[#E1242E] shrink-0" />
            <span>{$t("donate.bankTitle")}</span>
          </div>
          <span class="text-xs font-mono font-bold text-sky-300">
            {BANK_NAME}
          </span>
        </div>

        <div class="space-y-2 text-xs sm:text-sm">
          <div class="flex items-center justify-between gap-3">
            <span class="text-slate-400">
              {$t("donate.accountHolderLabel")}
            </span>
            <span class="font-semibold text-white text-right">
              {BANK_ACCOUNT_HOLDER}
            </span>
          </div>
          <div class="flex items-center justify-between gap-3">
            <span class="text-slate-400">
              {$t("donate.accountNumberLabel")}
            </span>
            <span
              class="font-mono font-bold text-base tracking-wider text-white"
            >
              {BANK_ACCOUNT_NUMBER}
            </span>
          </div>
        </div>

        <button
          type="button"
          on:click={handleCopyAccountNumber}
          class="w-full min-h-[44px] inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-white/15 text-xs font-semibold text-white transition-colors cursor-pointer"
        >
          {#if copiedAccount}
            <Check size={16} weight="bold" class="text-emerald-400 shrink-0" />
            <span class="text-emerald-300">{$t("donate.copied")}</span>
          {:else}
            <Copy size={16} class="text-slate-300 shrink-0" />
            <span>{$t("donate.copyAccount")}</span>
          {/if}
        </button>

        <div
          class="pt-3 border-t border-white/10 flex flex-wrap items-center justify-between gap-2 text-xs"
        >
          <span class="text-slate-400">{$t("donate.contactPrompt")}</span>
          <a
            href={SUPPORT_WHATSAPP_URL}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={$t("donate.whatsappAriaLabel")}
            title={$t("donate.whatsappAriaLabel")}
            class="min-h-[44px] inline-flex items-center gap-1.5 font-mono font-bold text-emerald-400 hover:text-emerald-300 transition-colors"
          >
            <WhatsappLogo size={16} weight="fill" aria-hidden="true" />
            <!-- <span>{SUPPORT_WHATSAPP_DISPLAY}</span> -->
          </a>
        </div>
      </div>

      <!-- Optional External Support Link & Community CTA
      <div class="mt-6 flex flex-wrap justify-center gap-3">
        {#if donationUrl}
          <a
            href={donationUrl}
            target="_blank"
            rel="noopener noreferrer"
            class="w-full sm:w-auto min-h-[44px] inline-flex items-center justify-center gap-2 px-7 py-3 rounded font-outfit font-bold text-sm text-white bg-[#E1242E] hover:bg-rose-600 transition-colors cursor-pointer"
          >
            <Heart size={18} weight="fill" />
            <span>{$t("donate.btn")}</span>
            <ArrowSquareOut size={16} weight="bold" />
          </a>
        {/if}

        <a
          href="/connect"
          class="w-full sm:w-auto min-h-[44px] inline-flex items-center justify-center gap-2 px-6 py-3 rounded font-outfit font-semibold text-sm text-slate-200 bg-slate-900 hover:bg-slate-800 border border-white/10 transition-colors cursor-pointer"
        >
          <Users size={18} />
          <span>{$t("donate.communityFallback")}</span>
        </a>
      </div> -->
    </div>
  </main>

  {#if !desktopApp}
    <Footer />
  {/if}
</div>
