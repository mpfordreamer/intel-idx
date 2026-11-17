<script lang="ts">
  import { t } from "../../lib/i18n";
  import { reveal } from "../../lib/actions/reveal";
</script>

<section
  id="articles"
  class="py-20 md:py-28 px-6 relative z-10 border-t border-white/5 bg-[#090D16]"
>
  <div class="container mx-auto px-6 relative z-10">
    <!-- Header Section (MindRisk Pattern) -->
    <div
      class="text-center max-w-3xl mx-auto mb-12 md:mb-16"
      use:reveal={{ delay: 100 }}
    >
      <div
        class="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 text-emerald-400 text-xs font-semibold tracking-widest uppercase mb-4"
      >
        {$t("articles.badge")}
      </div>
      <h2
        class="text-3xl md:text-5xl font-extrabold tracking-tight text-white mb-4 font-outfit"
      >
        {$t("articles.title")}
        <span class="text-emerald-400">{$t("articles.brand_title")}</span>
      </h2>
      <p class="text-slate-400 text-base md:text-lg">
        {$t("articles.subtitle")}
      </p>
    </div>

    <!-- Grid 3 Kolom Card (MindRisk Pattern) -->
    <div
      class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 lg:gap-8 max-w-7xl mx-auto"
    >
      <!-- Card 1: Warren Buffett Mindset -->
      <a
        href="/articles/warren-buffett-mindset"
        class="group bg-[#0A0A0A] border border-white/10 rounded-2xl overflow-hidden hover:border-emerald-500/50 transition-all duration-300 hover:-translate-y-2 hover:shadow-[0_12px_40px_rgba(16,185,129,0.2)] flex flex-col h-full cursor-pointer"
        use:reveal={{ delay: 200 }}
      >
        <div class="relative aspect-[16/10] overflow-hidden bg-[#111111]">
          <img
            src="/assets/article-1.webp"
            alt={$t("articles.1.title")}
            class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"
            loading="lazy"
          />
          <div
            class="absolute inset-0 bg-gradient-to-t from-[#0A0A0A] via-transparent to-transparent opacity-80 pointer-events-none"
          ></div>
          <div class="absolute top-4 left-4 z-10">
            <span
              class="bg-black/70 backdrop-blur-md border border-white/10 text-xs font-semibold px-3 py-1 rounded-full text-white/90 group-hover:border-emerald-500/40 group-hover:text-emerald-400 transition-colors"
            >
              {$t("articles.1.badge")}
            </span>
          </div>
          <div
            class="absolute top-4 right-4 z-10 w-8 h-8 rounded-full bg-black/70 backdrop-blur-md border border-white/10 flex items-center justify-center text-white/70 group-hover:bg-emerald-500 group-hover:text-slate-950 group-hover:border-emerald-500 transition-all"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
              class="lucide lucide-arrow-up-right w-4 h-4"
              aria-hidden="true"
            >
              <path d="M7 7h10v10"></path>
              <path d="M7 17 17 7"></path>
            </svg>
          </div>
        </div>
        <div class="p-6 flex flex-col flex-grow justify-between">
          <div>
            <h3
              class="text-xl font-bold text-white group-hover:text-emerald-400 transition-colors line-clamp-2 leading-snug font-outfit"
            >
              {$t("articles.1.title")}
            </h3>
            <p class="mt-2 text-sm text-white/60 line-clamp-2 leading-relaxed">
              {$t("articles.1.desc")}
            </p>
          </div>
          <div
            class="mt-6 pt-4 border-t border-white/5 flex items-center justify-between"
          >
            <span
              class="text-sm font-semibold text-emerald-400 flex items-center gap-1 group-hover:translate-x-1 transition-transform"
            >
              {$t("articles.read_more")}
              <svg
                xmlns="http://www.w3.org/2000/svg"
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
                class="lucide lucide-arrow-up-right w-4 h-4"
                aria-hidden="true"
              >
                <path d="M7 7h10v10"></path>
                <path d="M7 17 17 7"></path>
              </svg>
            </span>
          </div>
        </div>
      </a>

      <!-- Card 2: Stock Fundamental -->
      <a
        href="/articles/stock-fundamental"
        class="group bg-[#0A0A0A] border border-white/10 rounded-2xl overflow-hidden hover:border-emerald-500/50 transition-all duration-300 hover:-translate-y-2 hover:shadow-[0_12px_40px_rgba(16,185,129,0.2)] flex flex-col h-full cursor-pointer"
        use:reveal={{ delay: 300 }}
      >
        <div class="relative aspect-[16/10] overflow-hidden bg-[#111111]">
          <img
            src="/assets/article-2.webp"
            alt={$t("articles.2.title")}
            class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"
            loading="lazy"
          />
          <div
            class="absolute inset-0 bg-gradient-to-t from-[#0A0A0A] via-transparent to-transparent opacity-80 pointer-events-none"
          ></div>
          <div class="absolute top-4 left-4 z-10">
            <span
              class="bg-black/70 backdrop-blur-md border border-white/10 text-xs font-semibold px-3 py-1 rounded-full text-white/90 group-hover:border-emerald-500/40 group-hover:text-emerald-400 transition-colors"
            >
              {$t("articles.2.badge")}
            </span>
          </div>
          <div
            class="absolute top-4 right-4 z-10 w-8 h-8 rounded-full bg-black/70 backdrop-blur-md border border-white/10 flex items-center justify-center text-white/70 group-hover:bg-emerald-500 group-hover:text-slate-950 group-hover:border-emerald-500 transition-all"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
              class="lucide lucide-arrow-up-right w-4 h-4"
              aria-hidden="true"
            >
              <path d="M7 7h10v10"></path>
              <path d="M7 17 17 7"></path>
            </svg>
          </div>
        </div>
        <div class="p-6 flex flex-col flex-grow justify-between">
          <div>
            <h3
              class="text-xl font-bold text-white group-hover:text-emerald-400 transition-colors line-clamp-2 leading-snug font-outfit"
            >
              {$t("articles.2.title")}
            </h3>
            <p class="mt-2 text-sm text-white/60 line-clamp-2 leading-relaxed">
              {$t("articles.2.desc")}
            </p>
          </div>
          <div
            class="mt-6 pt-4 border-t border-white/5 flex items-center justify-between"
          >
            <span
              class="text-sm font-semibold text-emerald-400 flex items-center gap-1 group-hover:translate-x-1 transition-transform"
            >
              {$t("articles.read_more")}
              <svg
                xmlns="http://www.w3.org/2000/svg"
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
                class="lucide lucide-arrow-up-right w-4 h-4"
                aria-hidden="true"
              >
                <path d="M7 7h10v10"></path>
                <path d="M7 17 17 7"></path>
              </svg>
            </span>
          </div>
        </div>
      </a>

      <!-- Card 3: IDX-Intel AI -->
      <a
        href="/articles/idx-intel-ai"
        class="group bg-[#0A0A0A] border border-white/10 rounded-2xl overflow-hidden hover:border-emerald-500/50 transition-all duration-300 hover:-translate-y-2 hover:shadow-[0_12px_40px_rgba(16,185,129,0.2)] flex flex-col h-full cursor-pointer"
        use:reveal={{ delay: 400 }}
      >
        <div class="relative aspect-[16/10] overflow-hidden bg-[#111111]">
          <img
            src="/assets/article-3.webp"
            alt={$t("articles.3.title")}
            class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"
            loading="lazy"
          />
          <div
            class="absolute inset-0 bg-gradient-to-t from-[#0A0A0A] via-transparent to-transparent opacity-80 pointer-events-none"
          ></div>
          <div class="absolute top-4 left-4 z-10">
            <span
              class="bg-black/70 backdrop-blur-md border border-white/10 text-xs font-semibold px-3 py-1 rounded-full text-white/90 group-hover:border-emerald-500/40 group-hover:text-emerald-400 transition-colors"
            >
              {$t("articles.3.badge")}
            </span>
          </div>
          <div
            class="absolute top-4 right-4 z-10 w-8 h-8 rounded-full bg-black/70 backdrop-blur-md border border-white/10 flex items-center justify-center text-white/70 group-hover:bg-emerald-500 group-hover:text-slate-950 group-hover:border-emerald-500 transition-all"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
              class="lucide lucide-arrow-up-right w-4 h-4"
              aria-hidden="true"
            >
              <path d="M7 7h10v10"></path>
              <path d="M7 17 17 7"></path>
            </svg>
          </div>
        </div>
        <div class="p-6 flex flex-col flex-grow justify-between">
          <div>
            <h3
              class="text-xl font-bold text-white group-hover:text-emerald-400 transition-colors line-clamp-2 leading-snug font-outfit"
            >
              {$t("articles.3.title")}
            </h3>
            <p class="mt-2 text-sm text-white/60 line-clamp-2 leading-relaxed">
              {$t("articles.3.desc")}
            </p>
          </div>
          <div
            class="mt-6 pt-4 border-t border-white/5 flex items-center justify-between"
          >
            <span
              class="text-sm font-semibold text-emerald-400 flex items-center gap-1 group-hover:translate-x-1 transition-transform"
            >
              {$t("articles.read_more")}
              <svg
                xmlns="http://www.w3.org/2000/svg"
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
                class="lucide lucide-arrow-up-right w-4 h-4"
                aria-hidden="true"
              >
                <path d="M7 7h10v10"></path>
                <path d="M7 17 17 7"></path>
              </svg>
            </span>
          </div>
        </div>
      </a>
    </div>
  </div>
</section>
