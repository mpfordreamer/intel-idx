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
    ChartLineUp,
  } from 'phosphor-svelte';
</script>

<svelte:head>
  <title>Stock Fundamental | IDX-Intel AI</title>
  <meta
    name="description"
    content="Panduan praktis membaca laporan keuangan saham: Free Cash Flow riil, Economic Moat, rasio utang aman, dan seleksi emiten sehat."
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
      <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/30 text-xs font-semibold text-blue-400">
        <Sparkle size={13} />
        <span>{$t("articles.2.badge")}</span>
      </div>
    </div>

    <!-- Article Header & Hero Image -->
    <header class="mb-10">
      <h1 class="font-outfit font-extrabold text-3xl sm:text-4xl md:text-5xl text-white mb-4 tracking-tight leading-tight">
        Stock Fundamental
      </h1>
      <p class="text-slate-400 text-base md:text-lg leading-relaxed mb-8">
        {$t("articles.2.desc")}
      </p>

      <div class="relative aspect-[16/10] w-full rounded-2xl overflow-hidden border border-white/10 shadow-2xl bg-[#111111]">
        <img
          src="/assets/article-2.webp"
          alt="Stock Fundamental"
          class="w-full h-full object-cover"
        />
        <div class="absolute inset-0 bg-gradient-to-t from-[#090D16] via-transparent to-transparent opacity-60"></div>
      </div>
    </header>

    <!-- Article Content (Anti-Slop Human Writing) -->
    <article class="space-y-8 text-slate-300 text-base sm:text-lg leading-relaxed">
      <!-- Quote Callout -->
      <div class="bg-black/50 border-l-4 border-blue-400 p-6 rounded-r-xl">
        <p class="text-lg sm:text-xl font-medium text-white italic">
          "Revenue is vanity, profit is sanity, but cash is king."
        </p>
        <p class="text-sm text-slate-400 mt-2">— Prinsip Analisis Keuangan</p>
      </div>

      <section class="space-y-4">
        <h2 class="font-outfit font-bold text-2xl text-white">
          Laba Bersih vs Arus Kas Dingin (Free Cash Flow)
        </h2>
        <p>
          Banyak investor terkecoh saat membaca rilis laporan keuangan kuartalan: emiten mencatatkan kenaikan laba bersih 50%, namun beberapa bulan kemudian emiten tersebut kesulitan membayar dividen atau menerbitkan surat utang berbunga tinggi. Mengapa ini bisa terjadi?
        </p>
        <p>
          Jawabannya terletak pada metode pencatatan akrual. Emiten dapat mengakui penjualan saat barang dikirim, meskipun pembeli baru akan membayar 6 bulan ke depan. Penjualan tersebut masuk ke pos Laba Bersih, namun kas riil belum masuk ke rekening bank perusahaan (masih berupa pos Piutang Usaha).
        </p>
        <p>
          Untuk memastikan kesehatan bisnis, perhatikan <strong>Free Cash Flow (FCF)</strong> — yaitu kas masuk bersih dari aktivitas operasi dikurangi belanja modal (Capex) untuk perawatan aset. Emiten yang sehat secara konsisten menghasilkan kas dingin positif yang selaras dengan laba bersihnya.
        </p>
      </section>

      <section class="space-y-4">
        <h2 class="font-outfit font-bold text-2xl text-white">
          Mengenali 'Economic Moat' (Parit Perlindungan Bisnis)
        </h2>
        <p>
          Dalam persaingan bisnis yang bebas, laba yang tinggi akan selalu memancing kompetitor baru untuk masuk dan menurunkan harga. Perusahaan yang mampu bertahan puluhan tahun adalah perusahaan yang memiliki <em>Economic Moat</em> — keunggulan proteksi yang membuat pesaing kesulitan merebut pasar.
        </p>
        <p>
          Bentuk parit ekonomi yang umum ditemui di bursa:
        </p>
        <ul class="list-disc list-inside space-y-2 text-slate-300 pl-2">
          <li><strong>Pricing Power:</strong> Kemampuan menaikkan harga jual tanpa kehilangan volume penjualan karena konsumen sangat loyal terhadap merek produk tersebut.</li>
          <li><strong>High Switching Cost:</strong> Beban biaya dan kerumitan yang tinggi bila konsumen berpindah ke penyedia lain, misalnya ekosistem perbankan transaksional utama.</li>
          <li><strong>Low-Cost Advantage:</strong> Keunggulan struktur biaya operasional yang jauh lebih murah dibanding rata-rata industri berkat aset tambang terintegrasi atau skala rantai pasok masif.</li>
        </ul>
      </section>

      <section class="space-y-4">
        <h2 class="font-outfit font-bold text-2xl text-white">
          Menguji Batas Beban Utang (DER)
        </h2>
        <p>
          Perusahaan hebat sekalipun dapat terancam gagal bayar bila membiayai ekspansi dengan utang berbunga tinggi di saat siklus suku bunga naik. Periksa rasio utang terhadap ekuitas (<strong>Debt to Equity Ratio / DER</strong>).
        </p>
        <p>
          Untuk perusahaan non-keuangan, rasio DER di bawah 1,0x menunjukkan bahwa total utang berbunga masih dapat ditutup oleh ekuitas pemegang saham. Didukung dengan tingkat pengembalian ekuitas (<strong>Return on Equity / ROE</strong>) konsisten di atas 15%, ini menjadi indikator efisiensi manajemen modal yang teruji.
        </p>
      </section>

      <!-- Key Takeaways Box -->
      <div class="p-6 sm:p-8 rounded-2xl bg-blue-950/20 border border-blue-500/30">
        <h3 class="font-outfit font-bold text-blue-400 text-lg sm:text-xl flex items-center gap-2 mb-4">
          <CheckCircle size={22} weight="fill" />
          Indikator Seleksi Fundamental:
        </h3>
        <ul class="space-y-2.5 text-sm sm:text-base text-slate-300">
          <li class="flex items-start gap-2">
            <span class="text-blue-400 font-bold">•</span>
            <span>Arus kas operasional positif dan Free Cash Flow selalu mengiringi pertumbuhan laba bersih.</span>
          </li>
          <li class="flex items-start gap-2">
            <span class="text-blue-400 font-bold">•</span>
            <span>Rasio ROE konsisten di atas 15% selama minimal 3–5 tahun berturut-turut.</span>
          </li>
          <li class="flex items-start gap-2">
            <span class="text-blue-400 font-bold">•</span>
            <span>Struktur utang terkendali (DER &lt; 1,0x untuk sektor non-finansial).</span>
          </li>
          <li class="flex items-start gap-2">
            <span class="text-blue-400 font-bold">•</span>
            <span>Memiliki parit keunggulan bisnis yang sulit ditiru oleh pendatang baru.</span>
          </li>
        </ul>
      </div>
    </article>

    <!-- Bottom Direct Navigation to Other Articles -->
    <div class="mt-16 pt-8 border-t border-white/10">
      <h3 class="text-sm font-semibold text-slate-400 uppercase tracking-widest mb-6">
        {$t("articles.other_guides")}
      </h3>
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <a
          href="/articles/warren-buffett-mindset"
          class="p-5 rounded-xl border border-white/10 bg-[#0A0A0A] hover:border-emerald-500/50 hover:bg-slate-900/60 transition-all group flex flex-col justify-between"
        >
          <div>
            <span class="text-xs text-emerald-400 font-semibold">Mindset Investor</span>
            <h4 class="font-outfit font-bold text-white text-lg group-hover:text-emerald-400 transition-colors mt-1">
              {$t("articles.1.title")}
            </h4>
            <p class="text-slate-400 text-xs sm:text-sm mt-1 line-clamp-2">
              {$t("articles.1.desc")}
            </p>
          </div>
          <span class="text-xs font-semibold text-emerald-400 flex items-center gap-1 mt-4">
            Baca Panduan <ArrowUpRight size={14} />
          </span>
        </a>

        <a
          href="/articles/idx-intel-ai"
          class="p-5 rounded-xl border border-white/10 bg-[#0A0A0A] hover:border-emerald-500/50 hover:bg-slate-900/60 transition-all group flex flex-col justify-between"
        >
          <div>
            <span class="text-xs text-emerald-400 font-semibold">Sistem Intelijen</span>
            <h4 class="font-outfit font-bold text-white text-lg group-hover:text-emerald-400 transition-colors mt-1">
              {$t("articles.3.title")}
            </h4>
            <p class="text-slate-400 text-xs sm:text-sm mt-1 line-clamp-2">
              {$t("articles.3.desc")}
            </p>
          </div>
          <span class="text-xs font-semibold text-emerald-400 flex items-center gap-1 mt-4">
            Baca Panduan <ArrowUpRight size={14} />
          </span>
        </a>
      </div>
    </div>

    <!-- CTA Card -->
    <div class="mt-12 glass-card p-8 text-center border-blue-500/30">
      <h3 class="font-outfit font-bold text-xl sm:text-2xl text-white mb-2">
        Pantau Kinerja Saham Pilihan Anda
      </h3>
      <p class="text-slate-300 text-sm max-w-lg mx-auto mb-6">
        Gunakan Market Intelligence Grid untuk memantau data valuasi, P/E, PBV, ROE, dan pergerakan harga real-time.
      </p>
      <a href="/market-system?market=idx" class="btn-patriot inline-flex items-center gap-2">
        <ChartLineUp size={20} weight="bold" />
        <span>Buka Market Intelligence Grid</span>
      </a>
    </div>
  </main>

  <Footer />
</div>
