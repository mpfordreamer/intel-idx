<script lang="ts">
  import { onMount } from 'svelte';
  import Navbar from '../../components/layout/Navbar.svelte';
  import Footer from '../../components/layout/Footer.svelte';
  import { t, language } from '../../lib/i18n';
  import { authState } from '../../controllers/authController';
  import { isDesktopAppMode, MARKET_ROUTE_BY_TYPE } from '../../utils/marketRoutes';
  import {
    WhatsappLogo,
    CaretLeft,
    ArrowSquareOut,
    QrCode,
    Users,
  } from 'phosphor-svelte';

  const COMMUNITY_INVITE_URL = "https://chat.whatsapp.com/BxRzYITszirH2hjfERr3qU";
  const COMMUNITY_QR_IMAGE = `https://api.qrserver.com/v1/create-qr-code/?size=320x320&data=${encodeURIComponent(COMMUNITY_INVITE_URL)}&margin=12&format=svg`;
  let desktopApp = false;

  onMount(() => {
    desktopApp = isDesktopAppMode();
  });

  $: backHref = desktopApp || $authState.authenticated ? MARKET_ROUTE_BY_TYPE.home : '/';
  $: backLabel =
    desktopApp || $authState.authenticated
      ? $t("terminal.backToTerminal")
      : $t("connect.back");
</script>

<div class="min-h-screen flex flex-col bg-[#090D16] text-white font-inter">
  <Navbar />

  <main class="flex-1 max-w-4xl w-full mx-auto px-4 py-8 md:py-12 flex flex-col items-center">
    <!-- Top Back Navigation -->
    <div class="w-full flex items-center justify-between mb-6">
      <a
        href={backHref}
        class="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white transition-colors cursor-pointer"
      >
        <CaretLeft size={16} />
        <span>{backLabel}</span>
      </a>
      <div class="flex items-center gap-2 text-xs text-slate-400 font-mono">
        <span class="inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
        <span class="text-emerald-400 font-semibold">{$language === 'en' ? 'Active WhatsApp Community' : 'Komunitas WhatsApp Aktif'}</span>
      </div>
    </div>

    <!-- Community Invitation Card -->
    <div class="glass-card !rounded w-full p-6 sm:p-10 md:p-12 border-[#22c55e]/30 text-center shadow-2xl relative overflow-hidden">
      <!-- Icon Header -->
      <div class="w-16 h-16 rounded bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 flex items-center justify-center mx-auto mb-4">
        <WhatsappLogo size={36} weight="fill" />
      </div>

      <!-- Badge -->
      <div class="inline-flex items-center gap-1.5 px-3 py-1 rounded bg-emerald-500/10 border border-emerald-500/30 text-xs font-semibold text-emerald-400 mb-3">
        <Users size={13} />
        <span>WhatsApp Community</span>
      </div>

      <!-- Title -->
      <h1 class="font-outfit font-extrabold text-2xl sm:text-3xl text-white mb-6 tracking-tight">
        {$language === 'en' ? 'Join WhatsApp Community' : 'Gabung WhatsApp Community'}
      </h1>

      <!-- Official WhatsApp Community QR Container -->
      <div class="w-60 h-60 sm:w-64 sm:h-64 bg-white rounded mx-auto p-3.5 flex flex-col items-center justify-center shadow-xl relative border border-emerald-500/40">
        <img
          src={COMMUNITY_QR_IMAGE}
          alt="WhatsApp Community QR Code"
          width="256"
          height="256"
          class="w-full h-full object-contain rounded"
          loading="eager"
        />
      </div>

      <div class="flex items-center justify-center gap-1.5 text-xs text-slate-400 mt-3 font-mono">
        <QrCode size={15} class="text-emerald-400" />
        <span>{$language === 'en' ? 'Scan QR or tap button below' : 'Pindai QR atau klik tombol'}</span>
      </div>

      <!-- Direct CTA Button -->
      <div class="mt-5 flex justify-center">
        <a
          href={COMMUNITY_INVITE_URL}
          target="_blank"
          rel="noopener noreferrer"
          class="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-7 py-3 rounded font-outfit font-bold text-sm text-white bg-emerald-600 hover:bg-emerald-500 transition-colors cursor-pointer"
        >
          <WhatsappLogo size={20} weight="fill" />
          <span>{$language === 'en' ? 'Join Community' : 'Gabung Community'}</span>
          <ArrowSquareOut size={16} weight="bold" />
        </a>
      </div>
    </div>
  </main>

  <Footer />
</div>
