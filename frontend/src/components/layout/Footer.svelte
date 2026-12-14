<script lang="ts">
  import { t } from '../../lib/i18n';
</script>

<footer class="border-t border-slate-800 bg-[#090D16] pt-8 pb-24 sm:pb-20 px-4 md:px-8 mt-14">
  <div class="max-w-7xl mx-auto grid grid-cols-1 md:grid-cols-3 items-center gap-6">
    <div class="flex flex-col items-center md:items-start text-center md:text-left md:justify-self-start">
      <div class="flex items-center gap-2">
        <span class="font-outfit font-extrabold text-lg text-white tracking-tight">
          AI Market Terminal
        </span>
        <span class="px-2 py-0.5 rounded-full text-[10px] font-mono font-semibold bg-white/10 text-slate-300 border border-white/10 tracking-wider">
          V1.0
        </span>
      </div>
      <p class="text-xs text-slate-400 mt-1 max-w-md">
        {$t("footer.tagline")}
      </p>
    </div>

    <div class="flex items-center justify-center gap-3.5 justify-self-center">
      <a
        href="https://www.mindrisk.id/"
        target="_blank"
        rel="noopener noreferrer"
        aria-label="Mindrisk Trading Community"
        class="w-11 h-11 rounded-full overflow-hidden flex items-center justify-center bg-black transition-transform hover:scale-105 cursor-pointer"
        title="Mindrisk Trading Community"
      >
        <img
          src="/assets/logos/mindrisklogo.svg"
          alt="Mindrisk Trading Community"
          width="44"
          height="44"
          class="w-full h-full object-cover object-center rounded-full brightness-95 hover:brightness-110 transition-all"
          loading="lazy"
        />
      </a>
      <span class="text-xs text-slate-500 font-mono font-bold">×</span>
      <div class="w-11 h-11 rounded-full overflow-hidden flex items-center justify-center bg-black transition-transform hover:scale-105" title="Ternak Automation">
        <img
          src="/assets/logos/ternak-automation-logo.webp"
          alt="Ternak Automation"
          width="44"
          height="44"
          class="w-full h-full object-cover object-center rounded-full brightness-95 hover:brightness-110 transition-all"
          loading="lazy"
        />
      </div>
    </div>

    <div class="text-xs text-slate-500 text-center md:text-right md:justify-self-end">
      <span>{$t("footer.copy")} · DYOR</span>
    </div>
  </div>
</footer>
