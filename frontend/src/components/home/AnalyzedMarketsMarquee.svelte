<script lang="ts">
  import { t, language } from "../../lib/i18n";

  // 5 core market instruments analyzed by Index Intelligence
  const marketLogos = [
    {
      name: "IDX / BEI",
      symbol: "IHSG",
      category: "Domestic Equities",
      categoryId: "Saham Domestik (BEI)",
      src: "/assets/logos/idx-logo.webp",
      descId: "Pemantauan emiten, pengumuman bursa, dan deteksi crossing negosiasi konglomerat 24/7.",
      descEn: "Continuous monitoring of Indonesia Stock Exchange corporate actions & Smart Money moves.",
    },
    {
      name: "S&P 500",
      symbol: "Wall Street",
      category: "US Equities & Tech",
      categoryId: "Bursa Saham AS (Wall Street)",
      src: "/assets/logos/snp500-logo.webp",
      descId: "Analisis rotasi sektor S&P 500, NASDAQ-100, dan insider trade anggota Kongres AS.",
      descEn: "Tracking S&P 500 tech benchmarks and US Congressional STOCK Act trade disclosures.",
    },
    {
      name: "Spot Gold",
      symbol: "XAU/USD",
      category: "Precious Metals",
      categoryId: "Logam Mulia (Emas Dunia)",
      src: "/assets/logos/xau.webp",
      descId: "Harga spot emas dunia real-time, rasio emas-terhadap-perak, dan hedging makro.",
      descEn: "Real-time spot gold pricing, gold-to-silver ratios, and global macro safe-haven flows.",
    },
    {
      name: "Bitcoin",
      symbol: "BTC",
      category: "Digital Assets",
      categoryId: "Aset Kripto (Bitcoin)",
      src: "/assets/logos/btc.webp",
      descId: "Metrik likuiditas M2 global, on-chain cycle, dan aliran modal institusional ETF.",
      descEn: "Global M2 liquidity metrics, halving on-chain cycles, and spot ETF institutional flows.",
    },
    {
      name: "CME Group",
      symbol: "Commodities",
      category: "Macro Energies",
      categoryId: "Komoditas Makro & Energi",
      src: "/assets/logos/cme-group.webp",
      descId: "Benchmark energi fisik: Minyak Mentah WTI/Brent, Gas Alam, Batubara, dan Tembaga.",
      descEn: "Physical energy benchmarks: WTI/Brent crude, natural gas, coal, and industrial copper.",
    },
  ];

  // Tripled array for seamless infinite marquee loop
  const marqueeItems = [...marketLogos, ...marketLogos, ...marketLogos];
</script>

<section class="py-12 md:py-16 bg-[#090D16] relative overflow-hidden select-none">
  <!-- Subtle Gradient Lighting Accent -->
  <div class="max-w-7xl mx-auto px-4 sm:px-6 md:px-8 text-center mb-8 md:mb-10">
    <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-slate-900/80 text-[11px] font-mono font-semibold tracking-wider text-slate-400 uppercase mb-3 border border-white/5">
      <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
      {$language === "en" ? "Real-Time Multi-Asset Coverage" : "Cakupan Multi-Aset Real-Time"}
    </div>
    
    <h2 class="text-xl sm:text-2xl md:text-3xl font-extrabold text-white tracking-tight font-outfit mb-2">
      {$language === "en" ? "What Does Index Intelligence Analyze?" : "Apa yang Dianalisis Index Intelligence?"}
    </h2>
    
    <p class="text-xs sm:text-sm text-slate-400 max-w-2xl mx-auto font-inter">
      {$language === "en" 
        ? "Continuous autonomous intelligence across domestic equities, Wall Street benchmarks, precious metals, and macro commodities."
        : "Intelijen otonom terintegrasi 24/7 di bursa saham domestik, benchmark Wall Street, logam mulia, dan komoditas energi dunia."}
    </p>
  </div>

  <!-- Infinite Marquee Track (Smooth Continuous Left Scroll, Hover Pause) -->
  <div class="relative w-full overflow-hidden mask-gradient-x">
    <!-- Gradient Fade Edges -->
    <div class="pointer-events-none absolute left-0 top-0 bottom-0 w-16 sm:w-28 bg-gradient-to-r from-[#090D16] to-transparent z-10"></div>
    <div class="pointer-events-none absolute right-0 top-0 bottom-0 w-16 sm:w-28 bg-gradient-to-l from-[#090D16] to-transparent z-10"></div>

    <div class="marquee-track flex items-center gap-16 sm:gap-24 md:gap-36 lg:gap-44 py-4">
      {#each marqueeItems as item}
        <div
          class="flex-shrink-0 w-16 h-16 sm:w-20 sm:h-20 rounded-full transition-all duration-300 group overflow-hidden flex items-center justify-center p-3 sm:p-3.5 bg-slate-900/70 hover:bg-slate-900 border border-white/10 hover:border-emerald-500/50 hover:shadow-[0_0_20px_rgba(16,185,129,0.4)] hover:scale-110 shadow-lg shadow-black/30"
          title={`${item.name} (${item.symbol})`}
        >
          <!-- Logo Image (Crisp, zero white background, 30% larger for IDX) -->
          <img
            src={item.src}
            alt={item.name}
            class={`max-w-full max-h-full object-contain filter brightness-95 group-hover:brightness-110 transition-transform duration-300 ${
              item.symbol === "IHSG" ? "scale-[1.30]" : ""
            }`}
            loading="lazy"
          />
        </div>
      {/each}
    </div>
  </div>
</section>

<style>
  @keyframes marquee-scroll {
    0% {
      transform: translateX(0%);
    }
    100% {
      transform: translateX(-33.333333%);
    }
  }

  .marquee-track {
    width: max-content;
    animation: marquee-scroll 21.6s linear infinite;
  }

  .marquee-track:hover {
    animation-play-state: paused;
  }

  /* Feathered mask on ends for modern anti-slop aesthetic */
  .mask-gradient-x {
    mask-image: linear-gradient(to right, transparent, black 8%, black 92%, transparent);
    -webkit-mask-image: linear-gradient(to right, transparent, black 8%, black 92%, transparent);
  }
</style>
