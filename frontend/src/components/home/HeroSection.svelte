<script lang="ts">
  import { t } from "../../lib/i18n";
  import { Sparkle, Users } from "phosphor-svelte";
</script>

<section
  class="relative w-full isolate pt-10 md:pt-14 pb-16 px-4 md:px-8 text-center overflow-hidden"
>
  <!-- Atmospheric Hero Backdrop Layer (Desktop Only: Single Crisp Image, Zero Ghosting) -->
  <div
    class="pointer-events-none absolute inset-0 z-0 overflow-hidden select-none hidden md:block"
  >
    <img
      src="/assets/landingpage-hero.webp"
      alt="Index Intelligence Platform Preview"
      class="w-full h-full object-cover object-right"
      loading="eager"
      decoding="async"
    />
    <!-- Transparent Top, Subtle Bottom Blend into Canvas (#090D16) -->
    <div
      class="absolute inset-0 bg-gradient-to-b from-transparent via-[#090D16]/20 to-[#090D16]"
    ></div>
    <!-- Ambient Red-Amber Glow Halo behind Headline -->
    <div
      class="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[540px] h-[340px] bg-gradient-to-r from-[#E1242E]/20 via-purple-600/15 to-amber-500/20 rounded-full blur-3xl animate-pulse-slow pointer-events-none"
    ></div>
  </div>

  <div class="max-w-5xl mx-auto relative z-10">
    <!-- Patriot Ribbon -->
    <div
      class="inline-flex items-center gap-2 px-4 py-1.5 rounded-full border border-[#E1242E]/40 bg-[#E1242E]/10 text-xs md:text-sm font-semibold text-white mb-5 backdrop-blur-sm animate-fly-in-up delay-100"
    >
      <Sparkle size={16} class="text-[#E1242E] animate-pulse" />
      <span>{$t("hero.badge")}</span>
    </div>

    <!-- Main Title -->
    <h1
      class="font-outfit font-extrabold text-3xl sm:text-4xl md:text-5xl lg:text-6xl text-white tracking-tight leading-[1.15] mb-5 sm:mb-6 animate-fly-in-up delay-200"
    >
      {$t("hero.title")}
    </h1>

    <!-- Subtitle -->
    <p
      class="font-inter text-slate-300 text-sm md:text-lg max-w-3xl mx-auto leading-relaxed mb-6 sm:mb-7 animate-fly-in-up delay-300"
    >
      {$t("hero.subtitle")}
    </p>

    <!-- Hero CTA Actions -->
    <div
      class="flex flex-col sm:flex-row items-center justify-center gap-4 animate-fly-in-up delay-400"
    >
      <a
        href="/market-system?market=idx"
        class="btn-patriot text-sm md:text-base py-3 px-8 w-full sm:w-auto"
      >
        {$t("hero.btn.primary")}
      </a>
      <a
        href="/connect"
        class="btn-secondary text-sm md:text-base py-3 px-8 w-full sm:w-auto flex items-center justify-center gap-2"
      >
        <Users size={20} />
        {$t("hero.btn.secondary")}
      </a>
    </div>

    <!-- Mobile Hero Showcase Image (Full Bleed Edge-to-Edge Like mindrisk.id) -->
    <div class="mt-8 md:hidden -mx-4 relative z-10 animate-fly-in-up delay-500 overflow-hidden border-y border-white/10 bg-slate-950/90 shadow-2xl">
      <img
        src="/assets/landingpage-hero.webp"
        alt="Index Intelligence Platform Preview"
        class="w-full h-auto object-cover object-top"
        loading="eager"
        decoding="async"
      />
      <!-- Top Black Transparent Shadow (Narrower vertically than bottom) -->
      <div class="absolute inset-x-0 top-0 h-10 sm:h-12 pointer-events-none bg-gradient-to-b from-black/80 via-[#090D16]/40 to-transparent"></div>
      <!-- Bottom Black Transparent Shadow -->
      <div class="absolute inset-0 pointer-events-none bg-gradient-to-t from-[#090D16] via-transparent to-transparent"></div>
    </div>
  </div>
</section>
