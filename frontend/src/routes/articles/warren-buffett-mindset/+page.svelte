<script lang="ts">
  import Navbar from '../../../components/layout/Navbar.svelte';
  import Footer from '../../../components/layout/Footer.svelte';
  import { t } from '../../../lib/i18n';
  import {
    CaretLeft,
    CheckCircle,
    ArrowUpRight,
    Sparkle,
    WhatsappLogo,
    BookOpen,
    TrendUp,
  } from 'phosphor-svelte';
</script>

<svelte:head>
  <title>Warren Buffett Mindset | IDX-Intel AI</title>
  <meta
    name="description"
    content="Prinsip dasar investasi ala Warren Buffett: Circle of Competence, analogi kartu 20 pukulan, dan cara menyikapi volatilitas Mr. Market."
  />
</svelte:head>

<div class="min-h-screen flex flex-col bg-[#090D16] text-white font-inter">
  <Navbar />

  <main class="flex-1 max-w-4xl w-full mx-auto px-4 py-8 md:py-14">
    <!-- Breadcrumb -->
    <div class="w-full flex items-center justify-between mb-8">
      <a
        href="/"
        class="inline-flex items-center gap-2 text-sm text-slate-400 hover:text-white transition-colors cursor-pointer"
      >
        <CaretLeft size={18} />
        <span>{$t("articles.back_home")}</span>
      </a>
      <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-xs font-semibold text-emerald-400">
        <Sparkle size={13} />
        <span>{$t("articles.1.badge")}</span>
      </div>
    </div>

    <!-- Article Header & Hero Image -->
    <header class="mb-10">
      <h1 class="font-outfit font-extrabold text-3xl sm:text-4xl md:text-5xl text-white mb-4 tracking-tight leading-tight">
        Warren Buffett Mindset
      </h1>
      <p class="text-slate-400 text-base md:text-lg leading-relaxed mb-8">
        {$t("articles.1.desc")}
      </p>

      <div class="relative aspect-[16/10] w-full rounded-2xl overflow-hidden border border-white/10 shadow-2xl bg-[#111111]">
        <img
          src="/assets/article-1.webp"
          alt="Warren Buffett Mindset"
          class="w-full h-full object-cover"
        />
        <div class="absolute inset-0 bg-gradient-to-t from-[#090D16] via-transparent to-transparent opacity-60"></div>
      </div>
    </header>

    <!-- Article Content (Anti-Slop Human Writing) -->
    <article class="space-y-8 text-slate-300 text-base sm:text-lg leading-relaxed">
      <!-- Quote Callout (Clean Symmetric Container, Anti-AI Slop) -->
      <div class="bg-[#0A0E17] border border-white/5 p-6 rounded-2xl">
        <p class="text-lg sm:text-xl font-medium text-white italic">
          "{$t("quote.warren.quote_pre")} {$t("quote.warren.quote_highlight")}"
        </p>
        <p class="text-sm text-slate-400 mt-2">{$t("quote.warren.author")}</p>
      </div>

      <section class="space-y-4">
        <h2 class="font-outfit font-bold text-2xl text-white">
          Lingkaran Kompetensi (Circle of Competence)
        </h2>
        <p>
          Di pasar modal Indonesia terdapat lebih dari 900 saham tercatat. Sebagian besar investor pemula terjebak mencoba menganalisis semuanya: hari ini membaca saham perbankan, besok mengejar emiten teknologi yang sedang reli, lusa membeli saham tambang mineral yang sedang viral di media sosial.
        </p>
        <p>
          Warren Buffett dan mitranya Charlie Munger mengajarkan pendekatan sebaliknya. Ukuran lingkaran pengetahuan Anda tidak menjadi penentu hasil investasi; yang menentukan adalah kejujuran Anda dalam mengenali batas lingkaran tersebut. Mengetahui apa yang tidak Anda pahami sama berharganya dengan apa yang Anda kuasai.
        </p>
        <p>
          Bila pekerjaan harian Anda di sektor ritel atau logistik, Anda memiliki pemahaman langsung tentang bagaimana barang bergerak dan merek apa yang selalu dicari konsumen. Jadikan pemahaman nyata tersebut sebagai dasar memilih perusahaan, bukan rumor dari grup obrolan.
        </p>
      </section>

      <section class="space-y-4">
        <h2 class="font-outfit font-bold text-2xl text-white">
          Analogi Kartu 20 Pukulan (The 20-Slot Punch Card)
        </h2>
        <p>
          Buffett sering memberikan ilustrasi sederhana kepada mahasiswa bisnis: bayangkan jika Anda hanya diberi satu kartu tiket dengan 20 lubang untuk seumur hidup. Setiap kali Anda membeli satu saham, satu lubang dicoblos. Setelah 20 lubang habis, Anda tidak boleh lagi membeli saham lain selamanya.
        </p>
        <p>
          Aturan mental ini secara instan mengubah cara pandang investor. Anda tidak akan lagi mempertaruhkan modal pada saham gorengan berisiko tinggi demi keuntungan cepat beberapa persen. Anda akan menunggu dengan sabar sampai menemukan bisnis berkualitas tinggi yang dijual pada harga wajar.
        </p>
      </section>

      <section class="space-y-4">
        <h2 class="font-outfit font-bold text-2xl text-white">
          Menyikapi Emosi Pasar (Mr. Market)
        </h2>
        <p>
          Pasar saham adalah mekanisme lelang harian yang digerakkan oleh persepsi manusia. Benjamin Graham mengibaratkannya sebagai seorang rekan bisnis bernama <em>Mr. Market</em> yang setiap hari datang menawarkan harga untuk membeli atau menjual porsi bisnis Anda.
        </p>
        <p>
          Ketika suasana hatinya ceria, dia menawarkan harga beli yang terlampau tinggi. Namun saat panik melanda ekonomi, dia menjual saham emiten hebat dengan diskon besar-besaran. Investor yang memiliki mindset kokoh tidak ikut terombang-ambing kepanikan Mr. Market; mereka memanfaatkannya untuk mengakumulasi saham berkualitas dengan batas aman nilai (<em>Margin of Safety</em>).
        </p>
      </section>

      <!-- Key Takeaways Box -->
      <div class="p-6 sm:p-8 rounded-2xl bg-emerald-950/20 border border-emerald-500/30">
        <h3 class="font-outfit font-bold text-emerald-400 text-lg sm:text-xl flex items-center gap-2 mb-4">
          <CheckCircle size={22} weight="fill" />
          Prinsip Utama:
        </h3>
        <ul class="space-y-2.5 text-sm sm:text-base text-slate-300">
          <li class="flex items-start gap-2">
            <span class="text-emerald-400 font-bold">•</span>
            <span>Batasi investasi hanya pada model bisnis yang alur kas dan penjualannya Anda pahami secara logis.</span>
          </li>
          <li class="flex items-start gap-2">
            <span class="text-emerald-400 font-bold">•</span>
            <span>Fluktuasi harga jangka pendek di layar bursa bukanlah cerminan langsung nilai riil suatu perusahaan.</span>
          </li>
          <li class="flex items-start gap-2">
            <span class="text-emerald-400 font-bold">•</span>
            <span>Kesabaran menunggu momentum harga diskon adalah keunggulan terbesar pemodal individu.</span>
          </li>
        </ul>
      </div>
    </article>

    <!-- Bottom Direct Navigation to Other Articles -->
    <div class="mt-16 pt-8 border-t border-white/10">
      <h3 class="text-sm font-semibold text-slate-400 uppercase tracking-widest mb-6">
        {$t("articles.other_guides")}
      </h3>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
        <a
          href="/articles/stock-fundamental"
          class="group bg-[#0A0A0A] border border-white/10 rounded-2xl overflow-hidden hover:border-emerald-500/50 transition-all duration-300 hover:-translate-y-2 hover:shadow-[0_12px_40px_rgba(16,185,129,0.2)] flex flex-col h-full cursor-pointer"
        >
          <div class="relative aspect-[16/10] overflow-hidden bg-[#111111]">
            <img
              src="/assets/article-2.webp"
              alt={$t("articles.2.title")}
              class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"
              loading="lazy"
            />
            <div class="absolute inset-0 bg-gradient-to-t from-[#0A0A0A] via-transparent to-transparent opacity-80 pointer-events-none"></div>
            <div class="absolute top-4 left-4 z-10">
              <span class="bg-black/70 backdrop-blur-md border border-white/10 text-xs font-semibold px-3 py-1 rounded-full text-white/90 group-hover:border-emerald-500/40 group-hover:text-emerald-400 transition-colors">
                {$t("articles.2.badge")}
              </span>
            </div>
            <div class="absolute top-4 right-4 z-10 w-8 h-8 rounded-full bg-black/70 backdrop-blur-md border border-white/10 flex items-center justify-center text-white/70 group-hover:bg-emerald-500 group-hover:text-slate-950 group-hover:border-emerald-500 transition-all">
              <ArrowUpRight size={16} />
            </div>
          </div>
          <div class="p-6 flex flex-col flex-grow justify-between">
            <div>
              <h4 class="text-xl font-bold text-white group-hover:text-emerald-400 transition-colors line-clamp-2 leading-snug font-outfit">
                {$t("articles.2.title")}
              </h4>
              <p class="mt-2 text-sm text-white/60 line-clamp-2 leading-relaxed">
                {$t("articles.2.desc")}
              </p>
            </div>
            <div class="mt-6 pt-4 border-t border-white/5 flex items-center justify-between">
              <span class="text-sm font-semibold text-emerald-400 flex items-center gap-1 group-hover:translate-x-1 transition-transform">
                {$t("articles.read_more")}
                <ArrowUpRight size={14} />
              </span>
            </div>
          </div>
        </a>

        <a
          href="/articles/idx-intel-ai"
          class="group bg-[#0A0A0A] border border-white/10 rounded-2xl overflow-hidden hover:border-emerald-500/50 transition-all duration-300 hover:-translate-y-2 hover:shadow-[0_12px_40px_rgba(16,185,129,0.2)] flex flex-col h-full cursor-pointer"
        >
          <div class="relative aspect-[16/10] overflow-hidden bg-[#111111]">
            <img
              src="/assets/article-3.webp"
              alt={$t("articles.3.title")}
              class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"
              loading="lazy"
            />
            <div class="absolute inset-0 bg-gradient-to-t from-[#0A0A0A] via-transparent to-transparent opacity-80 pointer-events-none"></div>
            <div class="absolute top-4 left-4 z-10">
              <span class="bg-black/70 backdrop-blur-md border border-white/10 text-xs font-semibold px-3 py-1 rounded-full text-white/90 group-hover:border-emerald-500/40 group-hover:text-emerald-400 transition-colors">
                {$t("articles.3.badge")}
              </span>
            </div>
            <div class="absolute top-4 right-4 z-10 w-8 h-8 rounded-full bg-black/70 backdrop-blur-md border border-white/10 flex items-center justify-center text-white/70 group-hover:bg-emerald-500 group-hover:text-slate-950 group-hover:border-emerald-500 transition-all">
              <ArrowUpRight size={16} />
            </div>
          </div>
          <div class="p-6 flex flex-col flex-grow justify-between">
            <div>
              <h4 class="text-xl font-bold text-white group-hover:text-emerald-400 transition-colors line-clamp-2 leading-snug font-outfit">
                {$t("articles.3.title")}
              </h4>
              <p class="mt-2 text-sm text-white/60 line-clamp-2 leading-relaxed">
                {$t("articles.3.desc")}
              </p>
            </div>
            <div class="mt-6 pt-4 border-t border-white/5 flex items-center justify-between">
              <span class="text-sm font-semibold text-emerald-400 flex items-center gap-1 group-hover:translate-x-1 transition-transform">
                {$t("articles.read_more")}
                <ArrowUpRight size={14} />
              </span>
            </div>
          </div>
        </a>
      </div>
    </div>

    <div class="mt-12 glass-card p-8 text-center border-emerald-500/30">
      <h3 class="font-outfit font-bold text-xl sm:text-2xl text-white mb-2">
        {$t("articles.cta.community_title")}
      </h3>
      <p class="text-slate-300 text-sm max-w-lg mx-auto mb-6">
        {$t("articles.cta.community_desc")}
      </p>
      <a href="/connect" class="btn-patriot inline-flex items-center gap-2">
        <WhatsappLogo size={20} weight="fill" />
        <span>{$t("articles.cta.community_btn")}</span>
      </a>
    </div>
  </main>

  <Footer />
</div>
