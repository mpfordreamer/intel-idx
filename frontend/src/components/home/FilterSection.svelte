<script lang="ts">
  import { t } from '../../lib/i18n';
  import { XCircle, CheckCircle } from 'phosphor-svelte';
  import { reveal } from '../../lib/actions/reveal';
</script>

<section id="filter" class="py-20 md:py-28 px-6 relative z-10 border-t border-white/5 bg-[#090D16]">
  <div class="container mx-auto px-6 relative z-10">
    <div class="text-center max-w-3xl mx-auto mb-12 md:mb-16" use:reveal={{ delay: 100 }}>
      <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-[#E1242E]/30 bg-[#E1242E]/10 text-rose-400 text-xs font-semibold tracking-widest uppercase mb-4">
        SELEKSI INVESTOR
      </div>
      <h2 class="text-3xl md:text-5xl font-extrabold tracking-tight text-white mb-4 font-outfit">
        {$t("filter.title")}
      </h2>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 gap-6 lg:gap-8 max-w-5xl mx-auto">
      <!-- Not for you card -->
      <div
        class="group bg-[#0A0A0A] border border-red-500/20 rounded-2xl p-6 sm:p-8 hover:border-red-500/40 hover:-translate-y-2 hover:shadow-[0_12px_40px_rgba(239,68,68,0.12)] transition-all duration-300 flex flex-col justify-between"
        use:reveal={{ delay: 200 }}
      >
        <div>
          <h3 class="font-outfit font-bold text-lg sm:text-xl text-rose-400 mb-6 flex items-center gap-2.5">
            <XCircle size={24} weight="fill" class="text-rose-500 flex-shrink-0" />
            <span>{$t("filter.not.title")}</span>
          </h3>
          <ul class="space-y-4">
            <li class="flex items-start gap-3 text-slate-300 text-sm sm:text-base">
              <span class="text-rose-400 font-bold mt-0.5">✕</span>
              <span>{$t("filter.not.1")}</span>
            </li>
            <li class="flex items-start gap-3 text-slate-300 text-sm sm:text-base">
              <span class="text-rose-400 font-bold mt-0.5">✕</span>
              <span>{$t("filter.not.2")}</span>
            </li>
            <li class="flex items-start gap-3 text-slate-300 text-sm sm:text-base">
              <span class="text-rose-400 font-bold mt-0.5">✕</span>
              <span>{$t("filter.not.3")}</span>
            </li>
          </ul>
        </div>
      </div>

      <!-- For you card -->
      <div
        class="group bg-[#0A0A0A] border border-emerald-500/20 rounded-2xl p-6 sm:p-8 hover:border-emerald-500/40 hover:-translate-y-2 hover:shadow-[0_12px_40px_rgba(16,185,129,0.15)] transition-all duration-300 flex flex-col justify-between"
        use:reveal={{ delay: 350 }}
      >
        <div>
          <h3 class="font-outfit font-bold text-lg sm:text-xl text-emerald-400 mb-6 flex items-center gap-2.5">
            <CheckCircle size={24} weight="fill" class="text-emerald-500 flex-shrink-0" />
            <span>{$t("filter.yes.title")}</span>
          </h3>
          <ul class="space-y-4">
            <li class="flex items-start gap-3 text-slate-300 text-sm sm:text-base">
              <span class="text-emerald-400 font-bold mt-0.5">✓</span>
              <span>{$t("filter.yes.1")}</span>
            </li>
            <li class="flex items-start gap-3 text-slate-300 text-sm sm:text-base">
              <span class="text-emerald-400 font-bold mt-0.5">✓</span>
              <span>{$t("filter.yes.2")}</span>
            </li>
            <li class="flex items-start gap-3 text-slate-300 text-sm sm:text-base">
              <span class="text-emerald-400 font-bold mt-0.5">✓</span>
              <span>{$t("filter.yes.3")}</span>
            </li>
          </ul>
        </div>
      </div>
    </div>

    <div class="text-center mt-12" use:reveal={{ delay: 450 }}>
      <a href="/connect" class="btn-patriot inline-block py-3.5 px-10 text-base font-semibold shadow-lg">
        {$t("filter.btn")}
      </a>
    </div>
  </div>
</section>
