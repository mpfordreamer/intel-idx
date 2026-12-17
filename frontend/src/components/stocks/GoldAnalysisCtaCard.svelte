<script lang="ts">
  import { t, language } from '../../lib/i18n';
</script>

<div class="bg-[#0A0E17] rounded p-4 md:p-6 transition-all shadow-xl flex flex-col md:flex-row md:items-center justify-between gap-3.5 md:gap-5">
  <div class="flex-1 min-w-0">
    <div class="flex items-center gap-2 flex-wrap">
      <img
        src="/assets/logos/xau.webp"
        alt="Gold News Trade"
        class="w-6 h-6 rounded-full object-contain shrink-0"
      />
      <h3 class="section-title-dashboard">
        {$t('macro.xau_analysis.title')}
      </h3>
    </div>
  </div>

  <div class="w-full md:w-auto shrink-0 flex items-center">
    <a
      href="/gold-analysis"
      class="terminal-lamp-border inline-flex w-full md:w-auto rounded-lg transition-transform hover:-translate-y-0.5 cursor-pointer no-underline group focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-300"
    >
      <span class="terminal-lamp-inner inline-flex w-full md:w-auto items-center justify-center px-5 py-2.5 min-h-[44px] rounded-[6.5px] bg-[#09090B] group-hover:bg-[#141418] text-xs font-extrabold text-amber-300 group-hover:text-amber-200 transition-colors">
        {$language === 'en' ? 'Open Gold News Trade' : 'Buka Gold News Trade'}
      </span>
    </a>
  </div>
</div>
