<script lang="ts">
  import { t } from '../../lib/i18n';
  import { WhatsappLogo, FileText } from 'phosphor-svelte';
  import { reveal } from '../../lib/actions/reveal';
</script>

<section id="deliverables" class="py-20 md:py-28 px-6 relative z-10 border-t border-white/5 bg-[#090D16]">
  <div class="container mx-auto px-6 relative z-10">
    <div class="text-center max-w-3xl mx-auto mb-12 md:mb-16" use:reveal={{ delay: 100 }}>
      <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 text-emerald-400 text-xs font-semibold tracking-widest uppercase mb-4">
        {$t("deliv.badge")}
      </div>
      <h2 class="text-3xl md:text-5xl font-extrabold tracking-tight text-white mb-4 font-outfit">
        {$t("deliv.title")}
      </h2>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 gap-6 lg:gap-8 max-w-5xl mx-auto">
      <div
        class="group bg-[#0A0A0A] border border-white/10 rounded-2xl p-8 hover:border-emerald-500/50 transition-all duration-300 hover:-translate-y-2 hover:shadow-[0_12px_40px_rgba(16,185,129,0.2)] flex flex-col justify-between"
        use:reveal={{ delay: 200 }}
      >
        <div>
          <div class="w-14 h-14 rounded-2xl bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 flex items-center justify-center mb-6 group-hover:scale-105 transition-transform">
            <WhatsappLogo size={32} weight="fill" />
          </div>
          <h3 class="font-outfit font-bold text-xl text-white group-hover:text-emerald-400 transition-colors mb-3">
            {$t("deliv.1.title")}
          </h3>
          <p class="text-slate-400 text-sm md:text-base leading-relaxed">
            {$t("deliv.1.desc")}
          </p>
        </div>
      </div>

      <div
        class="group bg-[#0A0A0A] border border-white/10 rounded-2xl p-8 hover:border-emerald-500/50 transition-all duration-300 hover:-translate-y-2 hover:shadow-[0_12px_40px_rgba(16,185,129,0.2)] flex flex-col justify-between"
        use:reveal={{ delay: 350 }}
      >
        <div>
          <div class="w-14 h-14 rounded-2xl bg-[#E1242E]/15 border border-[#E1242E]/30 text-[#E1242E] flex items-center justify-center mb-6 group-hover:scale-105 transition-transform">
            <FileText size={32} weight="fill" />
          </div>
          <h3 class="font-outfit font-bold text-xl text-white group-hover:text-emerald-400 transition-colors mb-3">
            {$t("deliv.2.title")}
          </h3>
          <p class="text-slate-400 text-sm md:text-base leading-relaxed">
            {$t("deliv.2.desc")}
          </p>
        </div>
      </div>
    </div>
  </div>
</section>
