<script lang="ts">
  import Navbar from '../../components/layout/Navbar.svelte';
  import Footer from '../../components/layout/Footer.svelte';
  import { t } from '../../lib/i18n';
  import {
    WhatsappLogo,
    CaretLeft,
    ArrowSquareOut,
    Sparkle,
    ShieldCheck,
    QrCode,
    Users,
  } from 'phosphor-svelte';

  const COMMUNITY_INVITE_URL = "https://chat.whatsapp.com/LZ2kM8bZDSECbBnO2gZa4H";
  const COMMUNITY_QR_IMAGE = `https://api.qrserver.com/v1/create-qr-code/?size=320x320&data=${encodeURIComponent(COMMUNITY_INVITE_URL)}&margin=12&format=svg`;
</script>

<div class="min-h-screen flex flex-col bg-[#090D16] text-white font-inter">
  <Navbar />

  <main class="flex-1 max-w-4xl w-full mx-auto px-4 py-8 md:py-12 flex flex-col items-center">
    <!-- Top Back Navigation -->
    <div class="w-full flex items-center justify-between mb-6">
      <a
        href="/"
        class="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white transition-colors cursor-pointer"
      >
        <CaretLeft size={16} />
        <span>{$t("connect.back")}</span>
      </a>
      <div class="flex items-center gap-2 text-xs text-slate-400 font-mono">
        <span class="flex h-2 w-2 relative">
          <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
          <span class="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
        </span>
        <span class="text-emerald-400 font-semibold">Komunitas WhatsApp Aktif</span>
      </div>
    </div>

    <!-- Community Invitation Card -->
    <div class="glass-card w-full p-6 sm:p-10 md:p-12 border-[#22c55e]/30 text-center shadow-[0_20px_60px_rgba(0,0,0,0.6)] relative overflow-hidden">
      <!-- Glow background accent -->
      <div class="absolute -top-24 left-1/2 -translate-x-1/2 w-96 h-96 bg-emerald-500/10 rounded-full blur-3xl pointer-events-none"></div>

      <!-- Icon Header -->
      <div class="w-16 h-16 rounded-2xl bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 flex items-center justify-center mx-auto mb-4 shadow-lg shadow-emerald-500/20">
        <WhatsappLogo size={36} weight="fill" />
      </div>

      <!-- Badge -->
      <div class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-xs font-semibold text-emerald-400 mb-3">
        <Sparkle size={13} class="text-emerald-400" />
        <span>{$t("connect.badge")}</span>
      </div>

      <!-- Title & Subtitle -->
      <h1 class="font-outfit font-extrabold text-2xl sm:text-3xl md:text-4xl text-white mb-3 tracking-tight">
        {$t("connect.title")}
      </h1>
      <p class="text-slate-300 text-xs sm:text-sm md:text-base max-w-xl mx-auto mb-8 leading-relaxed">
        {$t("connect.subtitle")}
      </p>

      <!-- Official WhatsApp Community QR Container -->
      <div class="w-64 h-64 sm:w-72 sm:h-72 bg-white rounded-3xl mx-auto p-4 flex flex-col items-center justify-center shadow-2xl relative border-2 border-emerald-500/40 group hover:scale-[1.02] transition-transform duration-300">
        <img
          src={COMMUNITY_QR_IMAGE}
          alt="QR Code Komunitas WhatsApp Ternak Saham"
          class="w-full h-full object-contain rounded-2xl"
          loading="eager"
        />
      </div>

      <!-- Scan Instruction Hint -->
      <div class="flex items-center justify-center gap-1.5 text-xs text-slate-400 mt-3 font-mono">
        <QrCode size={15} class="text-emerald-400" />
        <span>{$t("connect.scan_hint")}</span>
      </div>

      <!-- Direct CTA Button: Join WhatsApp Community Directly -->
      <div class="mt-6 flex flex-col sm:flex-row items-center justify-center gap-3">
        <a
          href={COMMUNITY_INVITE_URL}
          target="_blank"
          rel="noopener noreferrer"
          class="w-full sm:w-auto inline-flex items-center justify-center gap-2.5 px-8 py-3.5 rounded-2xl font-outfit font-bold text-sm md:text-base text-white bg-emerald-600 hover:bg-emerald-500 shadow-xl shadow-emerald-600/30 hover:shadow-emerald-600/50 hover:scale-105 active:scale-95 transition-all duration-300 cursor-pointer"
        >
          <WhatsappLogo size={22} weight="fill" />
          <span>{$t("connect.btn.join")}</span>
          <ArrowSquareOut size={18} weight="bold" />
        </a>
      </div>

      <!-- Verified Community Guarantee -->
      <div class="mt-4 flex items-center justify-center gap-1.5 text-[11px] text-slate-400">
        <ShieldCheck size={15} class="text-emerald-400" />
        <span>Komunitas Resmi Ternak Saham • Bebas Biaya & Terverifikasi</span>
      </div>

      <!-- How to Join Step-by-Step Instructions -->
      <div class="mt-10 bg-slate-900/60 border border-slate-800 rounded-2xl p-6 text-left max-w-xl mx-auto backdrop-blur-sm">
        <div class="flex items-center gap-2 mb-3">
          <Users size={18} class="text-emerald-400" />
          <h2 class="font-outfit font-bold text-sm text-white">
            {$t("connect.steps.title")}
          </h2>
        </div>
        <ol class="list-decimal list-inside text-xs sm:text-sm text-slate-300 space-y-2.5 leading-relaxed">
          <li>{$t("connect.steps.1")}</li>
          <li>{$t("connect.steps.2")}</li>
          <li>{$t("connect.steps.3")}</li>
        </ol>
      </div>
    </div>
  </main>

  <Footer />
</div>
