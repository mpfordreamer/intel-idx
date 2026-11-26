<script lang="ts">
  import Navbar from '../../../components/layout/Navbar.svelte';
  import Footer from '../../../components/layout/Footer.svelte';
  import { t, language } from '../../../lib/i18n';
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
    content={$language === 'en'
      ? 'Practical guide to reading financial statements: real Free Cash Flow, Economic Moat, healthy leverage ratios, and selecting durable issuers.'
      : 'Panduan praktis membaca laporan keuangan saham: Free Cash Flow riil, Economic Moat, rasio utang aman, dan seleksi emiten sehat.'}
  />
</svelte:head>

<div class="min-h-screen flex flex-col bg-[#090D16] text-white font-inter">
  <Navbar />

  <main class="flex-1 max-w-5xl w-full mx-auto px-4 py-8 md:py-14">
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
      <!-- Quote Callout (Clean Symmetric Container, Anti-AI Slop) -->
      <div class="bg-[#0A0E17] border border-white/5 p-6 rounded-2xl">
        <p class="text-lg sm:text-xl font-medium text-white italic">
          "Revenue is vanity, profit is sanity, but cash is king."
        </p>
        <p class="text-sm text-slate-400 mt-2">{$language === 'en' ? 'Core Financial Analysis Principle' : 'Prinsip Analisis Keuangan'}</p>
      </div>

      <section class="space-y-4">
        <h2 class="font-outfit font-bold text-2xl text-white">
          {$language === 'en' ? 'Net Profit vs Real Cold Cash (Free Cash Flow)' : 'Laba Bersih vs Arus Kas Dingin (Free Cash Flow)'}
        </h2>
        {#if $language === 'en'}
          <p>
            Many investors get misled by quarterly earnings headlines: a company reports a 50% jump in net profit, yet months later struggles to pay dividends or issues high-interest debt. How does that happen?
          </p>
          <p>
            The answer lies in accrual accounting. An issuer can book revenue the day goods leave the warehouse even when buyers pay six months later. That revenue enters Net Income while actual cash sits uncollected inside Accounts Receivable.
          </p>
          <p>
            To verify business solvency, examine <strong>Free Cash Flow (FCF)</strong>: net operating cash inflows minus capital expenditures (Capex) required to maintain assets. Financially sound issuers consistently generate positive cold cash aligned with reported earnings.
          </p>
        {:else}
          <p>
            Banyak investor terkecoh saat membaca rilis laporan keuangan kuartalan: emiten mencatatkan kenaikan laba bersih 50%, namun beberapa bulan kemudian emiten tersebut kesulitan membayar dividen atau menerbitkan surat utang berbunga tinggi. Mengapa ini bisa terjadi?
          </p>
          <p>
            Jawabannya terletak pada metode pencatatan akrual. Emiten dapat mengakui penjualan saat barang dikirim, meskipun pembeli baru akan membayar 6 bulan ke depan. Penjualan tersebut masuk ke pos Laba Bersih, namun kas riil belum masuk ke rekening bank perusahaan (masih berupa pos Piutang Usaha).
          </p>
          <p>
            Untuk memastikan kesehatan bisnis, perhatikan <strong>Free Cash Flow (FCF)</strong>, yaitu kas masuk bersih dari aktivitas operasi dikurangi belanja modal (Capex) untuk perawatan aset. Emiten yang sehat secara konsisten menghasilkan kas dingin positif yang selaras dengan laba bersihnya.
          </p>
        {/if}
      </section>

      <section class="space-y-4">
        <h2 class="font-outfit font-bold text-2xl text-white">
          {$language === 'en' ? "Identifying an 'Economic Moat' (Competitive Defense)" : "Mengenali 'Economic Moat' (Parit Perlindungan Bisnis)"}
        </h2>
        {#if $language === 'en'}
          <p>
            In competitive markets, fat margins inevitably invite new rivals to undercut prices. Companies that compound across decades possess an <em>Economic Moat</em>: structural protection that keeps competitors from capturing market share.
          </p>
          <p>
            Common economic moats across listed equities include:
          </p>
          <ul class="list-disc list-inside space-y-2 text-slate-300 pl-2">
            <li><strong>Pricing Power:</strong> Ability to raise prices without losing unit volume because customers stay loyal to the brand or product.</li>
            <li><strong>High Switching Cost:</strong> Steep operational friction or expense if customers migrate elsewhere, such as core transactional banking ecosystems.</li>
            <li><strong>Low-Cost Advantage:</strong> Structurally lower operating costs than peers through integrated mining concessions or massive supply-chain scale.</li>
          </ul>
        {:else}
          <p>
            Dalam persaingan bisnis yang bebas, laba yang tinggi akan selalu memancing kompetitor baru untuk masuk dan menurunkan harga. Perusahaan yang mampu bertahan puluhan tahun adalah perusahaan yang memiliki <em>Economic Moat</em>, keunggulan proteksi yang membuat pesaing kesulitan merebut pasar.
          </p>
          <p>
            Bentuk parit ekonomi yang umum ditemui di bursa:
          </p>
          <ul class="list-disc list-inside space-y-2 text-slate-300 pl-2">
            <li><strong>Pricing Power:</strong> Kemampuan menaikkan harga jual tanpa kehilangan volume penjualan karena konsumen sangat loyal terhadap merek produk tersebut.</li>
            <li><strong>High Switching Cost:</strong> Beban biaya dan kerumitan yang tinggi bila konsumen berpindah ke penyedia lain, misalnya ekosistem perbankan transaksional utama.</li>
            <li><strong>Low-Cost Advantage:</strong> Keunggulan struktur biaya operasional yang jauh lebih murah dibanding rata-rata industri berkat aset tambang terintegrasi atau skala rantai pasok masif.</li>
          </ul>
        {/if}
      </section>

      <section class="space-y-4">
        <h2 class="font-outfit font-bold text-2xl text-white">
          {$language === 'en' ? 'Stress-Testing Leverage (DER)' : 'Menguji Batas Beban Utang (DER)'}
        </h2>
        {#if $language === 'en'}
          <p>
            Even great businesses face default distress when expansion relies heavily on floating-rate debt into a rising rate cycle. Always check the <strong>Debt to Equity Ratio (DER)</strong>.
          </p>
          <p>
            For non-financial issuers, DER below 1.0x indicates interest-bearing liabilities remain comfortably covered by shareholders' equity. Paired with a consistent <strong>Return on Equity (ROE)</strong> above 15%, this confirms disciplined capital stewardship.
          </p>
        {:else}
          <p>
            Perusahaan hebat sekalipun dapat terancam gagal bayar bila membiayai ekspansi dengan utang berbunga tinggi di saat siklus suku bunga naik. Periksa rasio utang terhadap ekuitas (<strong>Debt to Equity Ratio / DER</strong>).
          </p>
          <p>
            Untuk perusahaan non-keuangan, rasio DER di bawah 1,0x menunjukkan bahwa total utang berbunga masih dapat ditutup oleh ekuitas pemegang saham. Didukung dengan tingkat pengembalian ekuitas (<strong>Return on Equity / ROE</strong>) konsisten di atas 15%, ini menjadi indikator efisiensi manajemen modal yang teruji.
          </p>
        {/if}
      </section>

      <!-- Key Takeaways Box -->
      <div class="p-6 sm:p-8 rounded-2xl bg-blue-950/20 border border-blue-500/30">
        <h3 class="font-outfit font-bold text-blue-400 text-lg sm:text-xl flex items-center gap-2 mb-4">
          <CheckCircle size={22} weight="fill" />
          {$language === 'en' ? 'Fundamental Screening Checklist:' : 'Indikator Seleksi Fundamental:'}
        </h3>
        <ul class="space-y-2.5 text-sm sm:text-base text-slate-300">
          <li class="flex items-start gap-2">
            <span class="text-blue-400 font-bold">•</span>
            <span>{$language === 'en' ? 'Positive operating cash flow and Free Cash Flow consistently matching net profit growth.' : 'Arus kas operasional positif dan Free Cash Flow selalu mengiringi pertumbuhan laba bersih.'}</span>
          </li>
          <li class="flex items-start gap-2">
            <span class="text-blue-400 font-bold">•</span>
            <span>{$language === 'en' ? 'ROE consistently above 15% over a minimum 3 to 5 consecutive years.' : 'Rasio ROE konsisten di atas 15% selama minimal 3–5 tahun berturut-turut.'}</span>
          </li>
          <li class="flex items-start gap-2">
            <span class="text-blue-400 font-bold">•</span>
            <span>{$language === 'en' ? 'Controlled debt structure (DER < 1.0x for non-financial sectors).' : 'Struktur utang terkendali (DER < 1,0x untuk sektor non-finansial).'}</span>
          </li>
          <li class="flex items-start gap-2">
            <span class="text-blue-400 font-bold">•</span>
            <span>{$language === 'en' ? 'Possesses a durable competitive moat difficult for new entrants to replicate.' : 'Memiliki parit keunggulan bisnis yang sulit ditiru oleh pendatang baru.'}</span>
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
          href="/articles/warren-buffett-mindset"
          class="group bg-[#0A0A0A] border border-white/10 rounded-2xl overflow-hidden hover:border-emerald-500/50 transition-all duration-300 hover:-translate-y-2 hover:shadow-[0_12px_40px_rgba(16,185,129,0.2)] flex flex-col h-full cursor-pointer"
        >
          <div class="relative aspect-[16/10] overflow-hidden bg-[#111111]">
            <img
              src="/assets/article-1.webp"
              alt={$t("articles.1.title")}
              class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"
              loading="lazy"
            />
            <div class="absolute inset-0 bg-gradient-to-t from-[#0A0A0A] via-transparent to-transparent opacity-80 pointer-events-none"></div>
            <div class="absolute top-4 left-4 z-10">
              <span class="bg-black/70 backdrop-blur-md border border-white/10 text-xs font-semibold px-3 py-1 rounded-full text-white/90 group-hover:border-emerald-500/40 group-hover:text-emerald-400 transition-colors">
                {$t("articles.1.badge")}
              </span>
            </div>
            <div class="absolute top-4 right-4 z-10 w-8 h-8 rounded-full bg-black/70 backdrop-blur-md border border-white/10 flex items-center justify-center text-white/70 group-hover:bg-emerald-500 group-hover:text-slate-950 group-hover:border-emerald-500 transition-all">
              <ArrowUpRight size={16} />
            </div>
          </div>
          <div class="p-6 flex flex-col flex-grow justify-between">
            <div>
              <h4 class="text-xl font-bold text-white group-hover:text-emerald-400 transition-colors line-clamp-2 leading-snug font-outfit">
                {$t("articles.1.title")}
              </h4>
              <p class="mt-2 text-sm text-white/60 line-clamp-2 leading-relaxed">
                {$t("articles.1.desc")}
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

    <div class="mt-12 glass-card p-8 text-center border-blue-500/30">
      <h3 class="font-outfit font-bold text-xl sm:text-2xl text-white mb-2">
        {$t("articles.cta.grid_title")}
      </h3>
      <p class="text-slate-300 text-sm max-w-lg mx-auto mb-6">
        {$t("articles.cta.grid_desc")}
      </p>
      <a href="/market-system?market=idx" class="btn-patriot inline-flex items-center gap-2">
        <ChartLineUp size={20} weight="bold" />
        <span>{$t("articles.cta.grid_btn")}</span>
      </a>
    </div>
  </main>

  <Footer />
</div>
