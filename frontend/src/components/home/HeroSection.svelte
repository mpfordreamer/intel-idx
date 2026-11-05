<script lang="ts">
  import { t } from '../../lib/i18n';
  import { Sparkle, Users } from 'phosphor-svelte';
</script>

<section class="relative pt-16 md:pt-24 pb-16 px-4 md:px-8 text-center max-w-5xl mx-auto overflow-hidden">
  <!-- Patriot Ribbon -->
  <div class="inline-flex items-center gap-2 px-4 py-1.5 rounded-full border border-[#E1242E]/40 bg-[#E1242E]/10 text-xs md:text-sm font-semibold text-white mb-6 backdrop-blur-sm animate-fly-in-up delay-100">
    <Sparkle size={16} class="text-[#E1242E] animate-pulse" />
    <span>{$t("hero.badge")}</span>
  </div>

  <!-- Main Title -->
  <h1 class="font-outfit font-extrabold text-3xl sm:text-4xl md:text-5xl lg:text-6xl text-white tracking-tight leading-[1.15] mb-6 animate-fly-in-up delay-200">
    {$t("hero.title")}
  </h1>

  <!-- Subtitle -->
  <p class="font-inter text-slate-300 text-sm md:text-lg max-w-3xl mx-auto leading-relaxed mb-8 animate-fly-in-up delay-300">
    {$t("hero.subtitle")}
  </p>

  <!-- Hero CTA Actions -->
  <div class="flex flex-col sm:flex-row items-center justify-center gap-4 animate-fly-in-up delay-400">
    <a href="/market-system?market=idx" class="btn-patriot text-sm md:text-base py-3 px-8 w-full sm:w-auto">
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
</section>

