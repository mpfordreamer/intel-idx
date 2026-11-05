<script lang="ts">
  import { t } from '../../lib/i18n';
  import { XCircle, CheckCircle } from 'phosphor-svelte';
  import { reveal } from '../../lib/actions/reveal';
</script>

<section id="filter" class="py-20 px-4 md:px-8 max-w-6xl mx-auto">
  <h2 class="font-outfit font-extrabold text-2xl md:text-4xl text-white text-center mb-12" use:reveal={{ delay: 100 }}>
    {$t("filter.title")}
  </h2>

  <div class="grid grid-cols-1 md:grid-cols-2 gap-8">
    <!-- Not for you card -->
    <div class="glass-card p-6 md:p-8 border-red-500/30 bg-red-950/10" use:reveal={{ delay: 200 }}>
      <h3 class="font-outfit font-bold text-lg md:text-xl text-red-400 mb-6 flex items-center gap-2">
        <XCircle size={24} class="text-red-500 flex-shrink-0" />
        {$t("filter.not.title")}
      </h3>
      <ul class="space-y-4">
        <li class="flex items-start gap-3 text-slate-300 text-sm md:text-base">
          <span class="text-red-500 font-bold mt-0.5">✕</span>
          <span>{$t("filter.not.1")}</span>
        </li>
        <li class="flex items-start gap-3 text-slate-300 text-sm md:text-base">
          <span class="text-red-500 font-bold mt-0.5">✕</span>
          <span>{$t("filter.not.2")}</span>
        </li>
        <li class="flex items-start gap-3 text-slate-300 text-sm md:text-base">
          <span class="text-red-500 font-bold mt-0.5">✕</span>
          <span>{$t("filter.not.3")}</span>
        </li>
      </ul>
    </div>

    <!-- For you card -->
    <div class="glass-card p-6 md:p-8 border-emerald-500/30 bg-emerald-950/10" use:reveal={{ delay: 350 }}>
      <h3 class="font-outfit font-bold text-lg md:text-xl text-emerald-400 mb-6 flex items-center gap-2">
        <CheckCircle size={24} class="text-emerald-500 flex-shrink-0" />
        {$t("filter.yes.title")}
      </h3>
      <ul class="space-y-4">
        <li class="flex items-start gap-3 text-slate-300 text-sm md:text-base">
          <span class="text-emerald-500 font-bold mt-0.5">✓</span>
          <span>{$t("filter.yes.1")}</span>
        </li>
        <li class="flex items-start gap-3 text-slate-300 text-sm md:text-base">
          <span class="text-emerald-500 font-bold mt-0.5">✓</span>
          <span>{$t("filter.yes.2")}</span>
        </li>
        <li class="flex items-start gap-3 text-slate-300 text-sm md:text-base">
          <span class="text-emerald-500 font-bold mt-0.5">✓</span>
          <span>{$t("filter.yes.3")}</span>
        </li>
      </ul>
    </div>
  </div>

  <div class="text-center mt-12" use:reveal={{ delay: 450 }}>
    <a href="/connect" class="btn-patriot text-sm md:text-base py-3 px-8">
      {$t("filter.btn")}
    </a>
  </div>
</section>

