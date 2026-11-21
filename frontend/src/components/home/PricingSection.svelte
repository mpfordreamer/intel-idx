<script lang="ts">
  import { t, language } from '../../lib/i18n';
  import { CheckCircle } from 'phosphor-svelte';
  import { reveal } from '../../lib/actions/reveal';
</script>

<section id="pricing" class="py-20 md:py-28 px-6 relative z-10 border-t border-white/5 bg-[#090D16]">
  <div class="container mx-auto px-6 relative z-10">
    <div class="text-center max-w-3xl mx-auto mb-12 md:mb-16" use:reveal={{ delay: 100 }}>
      <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 text-emerald-400 text-xs font-semibold tracking-widest uppercase mb-4">
        PRICING &amp; MEMBERSHIP
      </div>
      <h2 class="text-3xl md:text-5xl font-extrabold tracking-tight text-white mb-4 font-outfit">
        {$t("price.title")}
      </h2>
    </div>

    <div
      class="max-w-xl mx-auto bg-[#0A0A0A] border border-white/10 rounded-3xl p-8 sm:p-10 md:p-12 hover:border-emerald-500/50 transition-all duration-300 shadow-2xl relative overflow-hidden"
      use:reveal={{ delay: 200 }}
    >
      <div class="absolute -top-24 -right-24 w-48 h-48 bg-emerald-500/5 rounded-full blur-2xl pointer-events-none"></div>

      <!-- Centered Free Badge & Clean Price Display -->
      <div class="flex flex-col items-center text-center mb-8">
        <div class="inline-block px-3.5 py-1 rounded-full bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 text-xs font-bold font-mono tracking-wider mb-4">
          {$t("price.badge")}
        </div>

        <div class="flex items-center justify-center">
          <span class="text-4xl sm:text-6xl font-black text-emerald-400 font-outfit tracking-tight drop-shadow-[0_0_30px_rgba(16,185,129,0.35)]">
            {$language === 'id' ? 'GRATIS' : 'FREE'}
          </span>
        </div>
      </div>

      <ul class="space-y-4 mb-8">
        <li class="flex items-center gap-3 text-slate-300 text-sm sm:text-base">
          <CheckCircle size={22} weight="fill" class="text-emerald-400 flex-shrink-0" />
          <span>{$t("price.check.1")}</span>
        </li>
        <li class="flex items-center gap-3 text-slate-300 text-sm sm:text-base">
          <CheckCircle size={22} weight="fill" class="text-emerald-400 flex-shrink-0" />
          <span>{$t("price.check.2")}</span>
        </li>
        <li class="flex items-center gap-3 text-slate-300 text-sm sm:text-base">
          <CheckCircle size={22} weight="fill" class="text-emerald-400 flex-shrink-0" />
          <span>{$t("price.check.3")}</span>
        </li>
        <li class="flex items-center gap-3 text-slate-300 text-sm sm:text-base">
          <CheckCircle size={22} weight="fill" class="text-emerald-400 flex-shrink-0" />
          <span>{$t("price.check.4")}</span>
        </li>
      </ul>

      <a href="/connect" class="btn-patriot w-full block text-center py-3.5 text-base font-bold shadow-lg">
        {$t("price.btn")}
      </a>
    </div>
  </div>
</section>
