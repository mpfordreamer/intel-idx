<script lang="ts">
  import Navbar from '../../components/layout/Navbar.svelte';
  import Footer from '../../components/layout/Footer.svelte';
  import { t } from '../../lib/i18n';
  import {
    CaretLeft,
    Brain,
    ChartLineUp,
    Lightning,
    CheckCircle,
    ArrowUpRight,
    Sparkle,
    ShieldCheck,
    WhatsappLogo,
    BookOpen,
    Eye,
  } from 'phosphor-svelte';

  let activeTab = 'investor-mindset';

  function scrollToSection(id: string) {
    activeTab = id;
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }
</script>

<svelte:head>
  <title>Artikel & Panduan Edukasi Saham | IDX-Intel AI</title>
  <meta name="description" content="Panduan mindset investor ala Warren Buffett, analisis fundamental praktis, dan teknologi intelijen pasar IDX-Intel AI." />
</svelte:head>

<div class="min-h-screen flex flex-col bg-[#090D16] text-white font-inter">
  <Navbar />

  <main class="flex-1 max-w-5xl w-full mx-auto px-4 py-8 md:py-14">
    <!-- Breadcrumb & Status -->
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
        <span>{$t("articles.page_badge")}</span>
      </div>
    </div>

    <!-- Header Section -->
    <div class="text-center max-w-3xl mx-auto mb-12">
      <h1 class="font-outfit font-extrabold text-3xl sm:text-4xl md:text-5xl text-white mb-4 tracking-tight">
        {$t("articles.page_title")}
      </h1>
      <p class="text-slate-400 text-base md:text-lg leading-relaxed">
        {$t("articles.page_subtitle")}
      </p>

      <!-- Quick Anchor Pills -->
      <div class="flex flex-wrap items-center justify-center gap-2 sm:gap-3 mt-8">
        <button
          type="button"
          on:click={() => scrollToSection('investor-mindset')}
          class="px-4 py-2 rounded-full text-xs sm:text-sm font-semibold transition-all duration-200 border flex items-center gap-2 {activeTab === 'investor-mindset' ? 'bg-emerald-500 text-slate-950 border-emerald-400 shadow-lg shadow-emerald-500/25' : 'bg-slate-900/80 text-slate-300 border-white/10 hover:border-emerald-500/40'}"
        >
          <Brain size={16} />
          <span>Investor Mindset</span>
        </button>

        <button
          type="button"
          on:click={() => scrollToSection('stock-fundamental')}
          class="px-4 py-2 rounded-full text-xs sm:text-sm font-semibold transition-all duration-200 border flex items-center gap-2 {activeTab === 'stock-fundamental' ? 'bg-emerald-500 text-slate-950 border-emerald-400 shadow-lg shadow-emerald-500/25' : 'bg-slate-900/80 text-slate-300 border-white/10 hover:border-emerald-500/40'}"
        >
          <ChartLineUp size={16} />
          <span>Stock Fundamental</span>
        </button>

        <button
          type="button"
          on:click={() => scrollToSection('intel-idx-ai')}
          class="px-4 py-2 rounded-full text-xs sm:text-sm font-semibold transition-all duration-200 border flex items-center gap-2 {activeTab === 'intel-idx-ai' ? 'bg-emerald-500 text-slate-950 border-emerald-400 shadow-lg shadow-emerald-500/25' : 'bg-slate-900/80 text-slate-300 border-white/10 hover:border-emerald-500/40'}"
        >
          <Lightning size={16} />
          <span>Intel IDX AI</span>
        </button>
      </div>
    </div>

    <!-- Container Articles -->
    <div class="space-y-16 md:space-y-24">
      
      <!-- ========================================== -->
      <!-- ARTIKEL 1: INVESTOR MINDSET -->
      <!-- ========================================== -->
      <article id="investor-mindset" class="glass-card p-6 sm:p-10 md:p-12 border-emerald-500/30 scroll-mt-24 relative overflow-hidden">
        <!-- Glow accent -->
        <div class="absolute -top-32 -right-32 w-80 h-80 bg-emerald-500/10 rounded-full blur-3xl pointer-events-none"></div>

        <!-- Category & Title -->
        <div class="flex items-center gap-2 mb-4">
          <span class="px-3 py-1 rounded-full bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 text-xs font-bold tracking-wide uppercase">
            Topik 1 · Psikologi &amp; Prinsip
          </span>
          <span class="text-xs text-slate-400">Waktu baca: 4 menit</span>
        </div>

        <h2 class="font-outfit font-extrabold text-2xl sm:text-3xl md:text-4xl text-white mb-6 leading-tight">
          Mengenal Batas Kemampuan (Circle of Competence) &amp; Ketenangan Menghadapi Volatilitas Pasar
        </h2>

        <!-- Featured Quote Box -->
        <div class="bg-black/40 border-l-4 border-emerald-400 p-5 rounded-r-xl mb-8">
          <p class="text-base sm:text-lg italic text-slate-200">
            "The important thing is to know what you know and know what you don't know. Don't invest in something you don't understand."
          </p>
          <p class="text-xs text-slate-400 mt-2">
            (Hal yang penting adalah mengetahui apa yang Anda ketahui dan mengetahui apa yang tidak Anda ketahui. Jangan berinvestasi pada sesuatu yang tidak Anda pahami.) — <strong>Warren Buffett</strong>
          </p>
        </div>

        <!-- Body Prose -->
        <div class="prose prose-invert max-w-none space-y-5 text-slate-300 text-sm sm:text-base leading-relaxed">
          <p>
            Banyak investor pemula merasa harus menjadi ahli di segala bidang. Ketika saham perbankan naik mereka ingin ikut, ketika saham tambang nikel viral mereka mengejar di pucuk, dan ketika sektor teknologi naik daun mereka tergesa-gesa membeli tanpa tahu produk apa yang dijual perusahaan tersebut. Hasilnya? Kepanikan dan portofolio yang tergerus volatilitas pasar.
          </p>
          
          <h3 class="text-lg sm:text-xl font-bold text-white font-outfit mt-6">
            1. Lingkaran Kompetensi (Circle of Competence)
          </h3>
          <p>
            Warren Buffett dan Charlie Munger berulang kali menekankan: ukuran lingkaran kompetensi Anda tidak penting, yang krusial adalah <em>mengetahui persis di mana batas lingkaran tersebut</em>. Jika Anda bekerja di industri ritel konsumsi, Anda mungkin jauh lebih paham mengapa mie instan atau produk susu tertentu selalu laku dibandingkan dokter atau insinyur. Fokuslah pada 5 hingga 10 perusahaan yang model bisnisnya bisa Anda jelaskan dengan bahasa sederhana kepada anak umur 10 tahun.
          </p>

          <h3 class="text-lg sm:text-xl font-bold text-white font-outfit mt-6">
            2. Analogi Kartu 20 Pukulan (The 20-Slot Punch Card)
          </h3>
          <p>
            Bayangkan jika sejak awal membuka rekening saham, Anda diberikan sebuah kartu dengan 20 lubang tiket. Setiap kali Anda membeli satu saham, satu lubang dicoblos. Setelah 20 lubang habis, Anda tidak boleh lagi membeli saham lain seumur hidup. 
          </p>
          <p>
            Dengan batasan mental seperti ini, Anda tidak akan lagi tergiur membeli saham gorengan karena bisikan grup obrolan atau rumor media sosial. Anda akan melakukan riset mendalam, memeriksa kesehatan keuangan perusahaan, dan bersabar menunggu harga diskon yang wajar.
          </p>

          <h3 class="text-lg sm:text-xl font-bold text-white font-outfit mt-6">
            3. Memahami Perangai "Mr. Market"
          </h3>
          <p>
            Pasar saham bukanlah hakim kebenaran atas nilai bisnis Anda, melainkan mitra bisnis emosional bernama <em>Mr. Market</em>. Ada hari di mana dia sangat euforia dan menawarkan harga beli yang terlalu mahal. Namun, ada hari di mana dia depresi panik dan menjual saham perusahaan luar biasa dengan harga obral murah. Investor sejati tidak membiarkan emosi Mr. Market menular; sebaliknya, investor memanfaatkan ketakutan pasar untuk mengakumulasi aset berkualitas dengan diskon (<em>Margin of Safety</em>).
          </p>

          <div class="mt-8 p-5 rounded-2xl bg-emerald-950/20 border border-emerald-500/20">
            <h4 class="font-bold text-emerald-400 text-sm sm:text-base flex items-center gap-2 mb-2">
              <CheckCircle size={18} weight="fill" />
              Rangkuman Mindset Esensial:
            </h4>
            <ul class="list-disc list-inside text-xs sm:text-sm text-slate-300 space-y-1">
              <li>Jangan pernah berinvestasi pada bisnis yang tidak Anda pahami cara menghasilkan uangnya.</li>
              <li>Fluktuasi harga jangka pendek bukan cerminan nilai intrinsik bisnis yang sesungguhnya.</li>
              <li>Kesabaran menunggu momentum diskon adalah keunggulan kompetitif terbesar investor ritel.</li>
            </ul>
          </div>
        </div>
      </article>

      <!-- ========================================== -->
      <!-- ARTIKEL 2: STOCK FUNDAMENTAL -->
      <!-- ========================================== -->
      <article id="stock-fundamental" class="glass-card p-6 sm:p-10 md:p-12 border-blue-500/30 scroll-mt-24 relative overflow-hidden">
        <!-- Glow accent -->
        <div class="absolute -top-32 -right-32 w-80 h-80 bg-blue-500/10 rounded-full blur-3xl pointer-events-none"></div>

        <!-- Category & Title -->
        <div class="flex items-center gap-2 mb-4">
          <span class="px-3 py-1 rounded-full bg-blue-500/15 border border-blue-500/30 text-blue-400 text-xs font-bold tracking-wide uppercase">
            Topik 2 · Fundamental &amp; Laporan Keuangan
          </span>
          <span class="text-xs text-slate-400">Waktu baca: 5 menit</span>
        </div>

        <h2 class="font-outfit font-extrabold text-2xl sm:text-3xl md:text-4xl text-white mb-6 leading-tight">
          Menemukan Perusahaan Hebat: Cara Sederhana Membaca Laba Bersih, Arus Kas &amp; 'Economic Moat'
        </h2>

        <!-- Featured Concept Box -->
        <div class="bg-black/40 border-l-4 border-blue-400 p-5 rounded-r-xl mb-8">
          <p class="text-base sm:text-lg italic text-slate-200">
            "Revenue is vanity, profit is sanity, but cash is king."
          </p>
          <p class="text-xs text-slate-400 mt-2">
            (Pendapatan itu gengsi, laba itu kewarasan, tetapi arus kas adalah raja sesungguhnya.)
          </p>
        </div>

        <!-- Body Prose -->
        <div class="prose prose-invert max-w-none space-y-5 text-slate-300 text-sm sm:text-base leading-relaxed">
          <p>
            Membaca laporan keuangan setebal 200 halaman sering membuat investor pemula enggan memulai riset fundamental. Padahal, Anda tidak perlu gelar akuntansi untuk mengetahui apakah suatu emiten layak diinvestasikan. Ada 3 pilar sederhana yang bisa disaring dalam waktu kurang dari 10 menit:
          </p>

          <h3 class="text-lg sm:text-xl font-bold text-white font-outfit mt-6">
            1. Bedakan Laba Akuntansi vs Arus Kas Dingin (Free Cash Flow)
          </h3>
          <p>
            Laba bersih (<em>Net Income</em>) bisa saja terlihat melonjak tinggi karena emiten mencatat penjualan kredit dengan piutang yang belum dibayar pelanggan. Namun, perusahaan tidak bisa membayar dividen atau melunasi utang dengan piutang. Yang Anda butuhkan adalah <strong>Free Cash Flow (FCF)</strong> — yaitu sisa uang tunai riil dari operasional setelah dikurangi belanja modal (Capex). Emiten yang sehat selalu memiliki arus kas operasional positif yang mengiringi laba bersihnya.
          </p>

          <h3 class="text-lg sm:text-xl font-bold text-white font-outfit mt-6">
            2. Mengenali 'Economic Moat' (Parit Pelindung Bisnis)
          </h3>
          <p>
            Dalam analogi kastil kuno, kastil yang hebat dikelilingi parit air yang dalam (<em>moat</em>) agar musuh tidak mudah menyerang. Di pasar saham, moat adalah keunggulan kompetitif unik yang membuat kompetitor sulit merebut pangsa pasar emiten tersebut. Ciri-ciri moat kuat:
          </p>
          <ul class="list-disc list-inside text-slate-300 space-y-1">
            <li><strong>Pricing Power:</strong> Emiten dapat menaikkan harga jual produk tanpa kehilangan pelanggan loyal (misalnya rokok kretek legendaris, makanan konsumen unggulan, atau jalan tol monopoli).</li>
            <li><strong>High Switching Cost:</strong> Sangat repot dan mahal bagi nasabah atau perusahaan untuk berpindah ke kompetitor (contoh: bank dengan ekosistem perputaran dana harian yang masif).</li>
            <li><strong>Low Cost Advantage:</strong> Biaya produksi per unit jauh lebih murah karena skala ekonomi atau kepemilikan aset tambang terintegrasi.</li>
          </ul>

          <h3 class="text-lg sm:text-xl font-bold text-white font-outfit mt-6">
            3. Uji Ketahanan Neraca (Batas Aman Utang)
          </h3>
          <p>
            Perusahaan luar biasa sekalipun bisa bangkrut jika terlilit utang bunga yang tinggi saat krisis moneter melanda. Pastikan rasio utang terhadap ekuitas (<strong>Debt to Equity Ratio / DER</strong>) berada pada batas wajar (idealnya di bawah 1x untuk sektor non-finansial), dan tingkat pengembalian modal (<strong>Return on Equity / ROE</strong>) konsisten di atas 15% selama bertahun-tahun.
          </p>

          <div class="mt-8 p-5 rounded-2xl bg-blue-950/20 border border-blue-500/20">
            <h4 class="font-bold text-blue-400 text-sm sm:text-base flex items-center gap-2 mb-2">
              <CheckCircle size={18} weight="fill" />
              Checklist Cepat Analisis Fundamental:
            </h4>
            <ul class="list-disc list-inside text-xs sm:text-sm text-slate-300 space-y-1">
              <li>ROE konsisten &gt; 15% (menunjukkan efisiensi manajemen mengelola uang pemegang saham).</li>
              <li>Free Cash Flow (FCF) selalu positif dan selaras dengan laba bersih.</li>
              <li>Beban bunga bank terkendali dan rasio lancar aman.</li>
              <li>Memiliki Economic Moat yang membuat bisnis sulit disaingi pemain baru.</li>
            </ul>
          </div>
        </div>
      </article>

      <!-- ========================================== -->
      <!-- ARTIKEL 3: INTEL IDX AI -->
      <!-- ========================================== -->
      <article id="intel-idx-ai" class="glass-card p-6 sm:p-10 md:p-12 border-[#E1242E]/30 scroll-mt-24 relative overflow-hidden">
        <!-- Glow accent -->
        <div class="absolute -top-32 -right-32 w-80 h-80 bg-[#E1242E]/10 rounded-full blur-3xl pointer-events-none"></div>

        <!-- Category & Title -->
        <div class="flex items-center gap-2 mb-4">
          <span class="px-3 py-1 rounded-full bg-[#E1242E]/15 border border-[#E1242E]/30 text-[#E1242E] text-xs font-bold tracking-wide uppercase">
            Topik 3 · Teknologi &amp; Intelijen Pasar
          </span>
          <span class="text-xs text-slate-400">Waktu baca: 4 menit</span>
        </div>

        <h2 class="font-outfit font-extrabold text-2xl sm:text-3xl md:text-4xl text-white mb-6 leading-tight">
          Mendeteksi Jejak Smart Money &amp; Akumulasi Konglomerat BEI Secara Otomatis
        </h2>

        <!-- Featured Concept Box -->
        <div class="bg-black/40 border-l-4 border-[#E1242E] p-5 rounded-r-xl mb-8">
          <p class="text-base sm:text-lg italic text-slate-200">
            "Follow the footprint of smart money before the narrative hits the public media."
          </p>
          <p class="text-xs text-slate-400 mt-2">
            (Ikuti jejak modal besar sebelum narasi cerita disebarkan ke media publik.)
          </p>
        </div>

        <!-- Body Prose -->
        <div class="prose prose-invert max-w-none space-y-5 text-slate-300 text-sm sm:text-base leading-relaxed">
          <p>
            Di Bursa Efek Indonesia (BEI), setiap hari kerja diterbitkan puluhan dokumen keterbukaan informasi: laporan kepemilikan saham di atas 5%, aksi korporasi penambahan modal tanpa HMETD (Private Placement), transaksi afiliasi, hingga perubahan pengendali utama (PSP). Sering kali dokumen-dokumen ini berupa berkas PDF puluhan halaman dengan istilah hukum pasar modal yang padat dan rumit.
          </p>

          <h3 class="text-lg sm:text-xl font-bold text-white font-outfit mt-6">
            1. Mengapa Investor Ritel Sering Tertinggal?
          </h3>
          <p>
            Saat sebuah emiten mengalami aksi <em>Backdoor Listing</em> atau diakuisisi oleh konglomerat besar (seperti Grup Barito / Prajogo Pangestu, Salim Group, Djarum, atau konglomerasi terkemuka lainnya), akumulasi saham sering kali terjadi terlebih dahulu di pasar negosiasi melalui transaksi <em>crossing jumbo</em>. Ketika berita tersebut dirilis di portal berita umum 2 minggu kemudian, harga sahamnya sudah naik ratusan persen dan investor ritel yang baru membeli justru menjadi target likuiditas penjualan (<em>exit liquidity</em>).
          </p>

          <h3 class="text-lg sm:text-xl font-bold text-white font-outfit mt-6">
            2. Peran Otomasi &amp; AI Intelligence
          </h3>
          <p>
            IDX-Intel AI dibangun untuk menjembatani kesenjangan informasi ini. Sistem bekerja 24 jam sehari memantau seluruh saluran resmi bursa:
          </p>
          <ul class="list-disc list-inside text-slate-300 space-y-1">
            <li><strong>Auto Deduplication &amp; Filtering:</strong> Menyaring kebisingan data (seperti jadwal rapat rutin atau pengumuman standar) agar Anda tidak kebanjiran notifikasi yang tidak relevan.</li>
            <li><strong>Klasifikasi 3-Kategori Ketat:</strong> Mengidentifikasi apakah suatu keterbukaan masuk dalam kategori <code>KONGLO_MOVE</code>, <code>BACKDOOR_LISTING</code>, atau <code>IRRELEVANT</code>.</li>
            <li><strong>Ringkasan Instan via WhatsApp:</strong> Menerjemahkan dokumen legal yang membingungkan menjadi ringkasan 30 detik yang mudah dipahami, lengkap dengan nama aktor pengendali, nilai transaksi, dan implikasi bisnisnya.</li>
          </ul>

          <h3 class="text-lg sm:text-xl font-bold text-white font-outfit mt-6">
            3. Mengombinasikan Intelijen Pasar dengan Disiplin Fundamental
          </h3>
          <p>
            Sistem IDX-Intel AI bukanlah penyedia sinyal spekulatif atau ajakan beli buta (<em>financial advice</em>). Sistem ini adalah alat bantu riset (<em>research intelligence tool</em>) yang memberikan Anda fakta objektif lebih awal. Ketika Anda melihat konglomerat besar mengakumulasi saham dari emiten yang fundamentalnya kokoh, Anda memiliki konfirmasi data yang kuat untuk membuat keputusan investasi yang tenang dan terukur.
          </p>

          <div class="mt-8 p-5 rounded-2xl bg-[#E1242E]/10 border border-[#E1242E]/20">
            <h4 class="font-bold text-[#E1242E] text-sm sm:text-base flex items-center gap-2 mb-2">
              <CheckCircle size={18} weight="fill" />
              Keunggulan Pantauan Real-Time IDX-Intel AI:
            </h4>
            <ul class="list-disc list-inside text-xs sm:text-sm text-slate-300 space-y-1">
              <li>Penyaringan otomatis 24/7 tanpa perlu membaca ratusan lembar PDF bursa secara manual.</li>
              <li>Deteksi pergerakan Top 200 Konglomerat &amp; pemegang saham pengendali &gt; 5%.</li>
              <li>Notifikasi ringkas dan langsung ke ponsel melalui aplikasi WhatsApp resmi.</li>
            </ul>
          </div>
        </div>
      </article>

    </div>

    <!-- Bottom Call-to-Action Card -->
    <div class="mt-16 sm:mt-24 glass-card p-8 sm:p-12 text-center border-emerald-500/30 relative overflow-hidden">
      <div class="absolute -top-24 left-1/2 -translate-x-1/2 w-96 h-96 bg-emerald-500/10 rounded-full blur-3xl pointer-events-none"></div>
      
      <div class="w-14 h-14 rounded-2xl bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 flex items-center justify-center mx-auto mb-4">
        <WhatsappLogo size={32} weight="fill" />
      </div>

      <h3 class="font-outfit font-extrabold text-2xl sm:text-3xl text-white mb-3">
        Mulai Pantau Pasar Saham Lebih Cerdas Sekarang
      </h3>
      <p class="text-slate-300 text-sm sm:text-base max-w-xl mx-auto mb-6">
        Dapatkan akses gratis seumur hidup ke notifikasi keterbukaan informasi bursa dan intelijen aksi korporasi BEI langsung di WhatsApp Anda.
      </p>

      <div class="flex flex-col sm:flex-row items-center justify-center gap-4">
        <a href="/connect" class="btn-patriot w-full sm:w-auto">
          <span>Gabung Komunitas WhatsApp Gratis</span>
          <ArrowUpRight size={18} />
        </a>
        <a href="/stocks" class="px-6 py-3 rounded-full text-slate-300 hover:text-white border border-white/10 hover:border-white/30 text-sm font-semibold transition-all">
          Buka Market Intelligence Grid
        </a>
      </div>
    </div>
  </main>

  <Footer />
</div>
