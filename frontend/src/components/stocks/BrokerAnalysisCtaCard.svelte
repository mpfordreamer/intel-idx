<script lang="ts">
  import { language } from '../../lib/i18n';
</script>

<div class="bg-[#0A0E17] rounded p-5 md:p-6 transition-colors flex flex-col md:flex-row md:items-center justify-between gap-5 mb-6 border border-white/10">
  <div class="flex-1 min-w-0">
    <div class="flex items-center gap-2.5 mb-2 flex-wrap">
      <img
        src="/assets/logos/idx-logo.webp"
        alt="IDX (BEI)"
        width="24"
        height="24"
        class="w-6 h-6 rounded-full object-contain shrink-0 bg-white/95 p-0.5"
      />
      <h3 class="section-title-dashboard">
        IDX Broker Analysis
      </h3>
      <span class="px-2.5 py-0.5 text-[11px] font-bold rounded bg-amber-500/15 text-amber-300 tracking-wide">
        {$language === 'en' ? 'SMART MONEY FLOW ENGINE' : 'MESIN ARUS BANDAR & BROKER'}
      </span>
    </div>
    <p class="text-xs text-slate-400 leading-relaxed m-0">
      {$language === 'en'
        ? 'Inspect broker accumulation/distribution, 4-quadrant average price positioning, Bandar Detector, and persistent snapshot archives.'
        : 'Pantau peta akumulasi/distribusi sekuritas, posisi harga 4-kuadran, Bandar Detector, serta simpan snapshot analisis historis BEI.'}
    </p>
  </div>

  <div class="shrink-0 flex items-center">
    <a
      href="/broker-analysis"
      target="_blank"
      rel="noopener noreferrer"
      class="inline-flex items-center justify-center min-h-[44px] px-5 py-2.5 rounded text-xs transition-all cursor-pointer bg-amber-500 hover:bg-amber-400 active:translate-y-px focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-300 text-slate-950 font-extrabold no-underline"
    >
      <span>{$language === 'en' ? 'Open Broker Analysis Suite' : 'Buka Broker Analysis Suite'}</span>
    </a>
  </div>
</div>
