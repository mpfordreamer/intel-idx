<script lang="ts">
  import { t, language } from '../../lib/i18n';
</script>

<div class="bg-[#0A0E17] rounded-2xl p-5 md:p-6 transition-all shadow-xl flex flex-col md:flex-row md:items-center justify-between gap-5">
  <div class="flex-1">
    <div class="flex items-center gap-2.5 mb-2 flex-wrap">
      <img
        src="/assets/logos/xau.webp"
        alt="Gold (XAU)"
        class="w-6 h-6 rounded-full object-contain shrink-0"
      />
      <h3 class="section-title-dashboard">
        {$t('macro.xau_analysis.title')}
      </h3>
      <span class="px-2.5 py-0.5 text-[10px] md:text-[11px] font-extrabold rounded-md bg-amber-500/15 text-amber-300 font-mono tracking-wider shadow-sm">
        {$language === 'en' ? 'DATA ARBITRAGE ENGINE' : 'MESIN ARBITRASE DATA'}
      </span>
    </div>
  </div>

  <div class="shrink-0 flex items-center">
    <a
      href="/gold-analysis"
      class="inline-flex items-center justify-center px-5 py-2.5 rounded-xl text-xs font-bold transition-all cursor-pointer shadow-lg bg-amber-500 hover:bg-amber-400 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-300 text-slate-950 font-extrabold shadow-amber-500/20 no-underline"
    >
      <span>{$language === 'en' ? 'Open Gold Analysis Suite' : 'Buka Gold Analysis Suite'}</span>
    </a>
  </div>
</div>
