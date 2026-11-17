<script lang="ts">
  import { t } from '../../lib/i18n';
  import { reveal } from '../../lib/actions/reveal';
</script>

<section class="py-16 md:py-24 px-6 relative border-t border-white/5 bg-[#090D16]">
  <div class="max-w-6xl mx-auto flex flex-col md:flex-row items-center gap-8 md:gap-16" use:reveal={{ delay: 150 }}>
    <div class="w-48 h-48 md:w-64 md:h-64 flex-shrink-0">
      <img
        alt="Warren Buffett"
        class="w-full h-full object-cover rounded-full filter grayscale border-2 border-white/10 shadow-2xl"
        src="/assets/warren-buffet.webp"
        loading="lazy"
      />
    </div>
    <div class="text-center md:text-left">
      <p class="text-2xl md:text-4xl font-medium leading-normal md:leading-snug text-white font-outfit">
        "{$t("quote.warren.quote_pre")} <span class="text-emerald-400 font-semibold">{$t("quote.warren.quote_highlight")}</span>"
      </p>
      <p class="mt-3 text-sm md:text-base text-slate-400 italic">
        {$t("quote.warren.quote_id")}
      </p>
      <p class="mt-4 text-lg text-white/70 font-semibold tracking-wide">
        {$t("quote.warren.author")}
      </p>
    </div>
  </div>
</section>
