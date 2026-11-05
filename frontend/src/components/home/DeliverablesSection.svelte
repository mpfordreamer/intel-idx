<script lang="ts">
  import { t } from '../../lib/i18n';
  import { WhatsappLogo, FileText } from 'phosphor-svelte';
  import { reveal } from '../../lib/actions/reveal';
</script>

<section id="deliverables" class="py-20 px-4 md:px-8 max-w-6xl mx-auto">
  <div class="text-center mb-16" use:reveal={{ delay: 100 }}>
    <span class="text-xs font-bold text-[#E1242E] uppercase tracking-widest bg-[#E1242E]/10 px-3 py-1 rounded-full border border-[#E1242E]/30">
      {$t("deliv.badge")}
    </span>
    <h2 class="font-outfit font-extrabold text-2xl md:text-4xl text-white mt-4">
      {$t("deliv.title")}
    </h2>
  </div>

  <div class="grid grid-cols-1 md:grid-cols-2 gap-8">
    <div class="glass-card p-8 hover:border-[#22c55e]/50 transition-all duration-300" use:reveal={{ delay: 200 }}>
      <div class="w-14 h-14 rounded-2xl bg-[#22c55e]/15 border border-[#22c55e]/30 text-[#22c55e] flex items-center justify-center mb-6">
        <WhatsappLogo size={32} weight="fill" />
      </div>
      <h3 class="font-outfit font-bold text-xl text-white mb-3">
        {$t("deliv.1.title")}
      </h3>
      <p class="text-slate-300 text-sm md:text-base leading-relaxed">
        {$t("deliv.1.desc")}
      </p>
    </div>

    <div class="glass-card p-8 hover:border-[#2563EB]/50 transition-all duration-300" use:reveal={{ delay: 350 }}>
      <div class="w-14 h-14 rounded-2xl bg-[#2563EB]/15 border border-[#2563EB]/30 text-[#2563EB] flex items-center justify-center mb-6">
        <FileText size={32} weight="fill" />
      </div>
      <h3 class="font-outfit font-bold text-xl text-white mb-3">
        {$t("deliv.2.title")}
      </h3>
      <p class="text-slate-300 text-sm md:text-base leading-relaxed">
        {$t("deliv.2.desc")}
      </p>
    </div>
  </div>
</section>

