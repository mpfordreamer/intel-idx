<script lang="ts">
  import { t } from '../../lib/i18n';
</script>

<footer class="border-t border-slate-800 bg-[#090D16] py-12 px-4 md:px-8 mt-24">
  <div class="max-w-7xl mx-auto flex flex-col md:flex-row items-center justify-between gap-6">
    <!-- Left: Pure Brand Identity -->
    <div class="flex flex-col items-center md:items-start text-center md:text-left">
      <div class="flex items-center gap-2">
        <span class="font-outfit font-extrabold text-lg text-white tracking-tight">
          Index Intelligence
        </span>
        <span class="px-2 py-0.5 rounded-full text-[10px] font-mono font-semibold bg-white/10 text-slate-300 border border-white/10 tracking-wider">
          v1.1
        </span>
      </div>
      <p class="text-xs text-slate-400 mt-1 max-w-md">
        {$t("footer.tagline")}
      </p>
    </div>

    <!-- Center: Collaboration Logos (Mindrisk x Ternak Automation) -->
    <div class="flex items-center gap-3.5">
      <div class="w-10 h-10 sm:w-11 sm:h-11 rounded-full overflow-hidden flex items-center justify-center p-1 sm:p-1.5 transition-all" title="Mindrisk Intelligence">
        <img
          src="/assets/logos/mindrisklogo.svg"
          alt="Mindrisk"
          class="w-full h-full object-contain brightness-95 hover:brightness-110 transition-all"
          loading="lazy"
        />
      </div>
      <span class="text-xs text-slate-500 font-mono font-bold">×</span>
      <div class="w-10 h-10 sm:w-11 sm:h-11 rounded-full overflow-hidden flex items-center justify-center p-1 sm:p-1.5 transition-all" title="Ternak Automation">
        <img
          src="/assets/logos/ternak-automation-logo.webp"
          alt="Ternak Automation"
          class="w-full h-full object-contain brightness-95 hover:brightness-110 transition-all"
          loading="lazy"
        />
      </div>
    </div>

    <!-- Right: Copyright & Disclaimer -->
    <div class="text-xs text-slate-500 text-center md:text-right">
      <p>{$t("footer.copy")}</p>
      <p class="text-[11px] text-slate-600 mt-1">
        Built for autonomous capital market research. DYOR (Do Your Own Research).
      </p>
    </div>
  </div>
</footer>

