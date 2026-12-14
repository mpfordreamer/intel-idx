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
    Lightning,
  } from 'phosphor-svelte';
</script>

<svelte:head>
  <title>{$language === 'en' ? 'What Is AlterAI Market ID & Its Benefits | AlterAI Market ID' : 'Apa Itu AlterAI Market ID & Manfaatnya | AlterAI Market ID'}</title>
  <meta
    name="description"
    content={$language === 'en'
      ? 'AlterAI Market ID purpose: automated 24/7 IDX disclosure scanning, block negotiation crossing & conglomerate accumulation detection, and instant WhatsApp briefs.'
      : 'Tujuan sistem AlterAI Market ID: otomasi pemindaian keterbukaan informasi BEI 24/7, deteksi transaksi crossing negosiasi jumbo & akumulasi konglomerat, serta notifikasi instan WhatsApp.'}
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
      <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-red-500/10 border border-red-500/30 text-xs font-semibold text-red-400">
        <Sparkle size={13} />
        <span>{$t("articles.3.badge")}</span>
      </div>
    </div>

    <!-- Article Header & Hero Image -->
    <header class="mb-10">
      <h1 class="font-outfit font-extrabold text-3xl sm:text-4xl md:text-5xl text-white mb-4 tracking-tight leading-tight">
        {$language === 'en' ? 'What Is AlterAI Market ID & Its Benefits' : 'Apa Itu AlterAI Market ID & Manfaatnya'}
      </h1>
      <p class="text-slate-400 text-base md:text-lg leading-relaxed mb-8">
        {$t("articles.3.desc")}
      </p>

      <div class="relative aspect-[16/10] w-full rounded overflow-hidden border border-white/10 shadow-2xl bg-[#111111]">
        <img
          src="/assets/article-3.webp"
          alt="AlterAI Market ID System"
          class="w-full h-full object-cover"
        />
        <div class="absolute inset-0 bg-gradient-to-t from-[#090D16] via-transparent to-transparent opacity-60"></div>
      </div>
    </header>

    <!-- Article Content (Anti-Slop Human Writing) -->
    <article class="space-y-8 text-slate-300 text-base sm:text-lg leading-relaxed">
      <!-- Quote Callout (Clean Symmetric Container, Anti-AI Slop) -->
      <div class="bg-[#0A0E17] border border-white/5 p-6 rounded">
        <p class="text-lg sm:text-xl font-medium text-white italic">
          "Follow the footprint of smart money before the narrative hits the public media."
        </p>
        <p class="text-sm text-slate-400 mt-2">{$language === 'en' ? 'Capital Market Detection Principle' : 'Prinsip Deteksi Pasar Modal'}</p>
      </div>

      <section class="space-y-4">
        <h2 class="font-outfit font-bold text-2xl text-white">
          {$language === 'en' ? 'The Retail Investor Information Gap' : 'Kesenjangan Informasi Investor Ritel'}
        </h2>
        {#if $language === 'en'}
          <p>
            Every day, the Indonesia Stock Exchange publishes dozens of formal regulatory filings: controlling ownership changes above 5%, affiliated party transactions, private placements without pre-emptive rights, and merger or acquisition announcements.
          </p>
          <p>
            Those disclosures often arrive as dense PDF attachments packed with capital-markets legal terminology. Individual investors juggling full-time careers rarely have hours each evening to parse and verify hundreds of filing pages.
          </p>
          <p>
            By the time mainstream media portals cover the corporate action one or two weeks later, the stock price has frequently rallied hard, leaving late retail buyers chasing peaks.
          </p>
        {:else}
          <p>
            Bursa Efek Indonesia mempublikasikan puluhan dokumen keterbukaan informasi setiap hari: perubahan kepemilikan saham pengendali di atas 5%, laporan transaksi afiliasi, penambahan modal tanpa hak memesan efek terlebih dahulu (Private Placement), hingga aksi merger dan akuisisi.
          </p>
          <p>
            Masalahnya, dokumen-dokumen ini kerap berbentuk lampiran PDF tebal dengan bahasa hukum pasar modal yang padat. Seorang investor individu dengan kesibukan harian praktis tidak memiliki waktu untuk membaca dan memverifikasi ratusan lembar dokumen tersebut setiap sore.
          </p>
          <p>
            Akibatnya, ketika kabar aksi korporasi tersebut akhirnya diulas di portal berita umum satu atau dua minggu kemudian, harga saham sering kali sudah mengalami lonjakan tajam. Investor ritel yang baru membaca berita tersebut rentan menjadi pihak yang membeli di harga pucuk.
          </p>
        {/if}
      </section>

      <section class="space-y-4">
        <h2 class="font-outfit font-bold text-2xl text-white">
          {$language === 'en' ? 'How AlterAI Market ID Operates' : 'Bagaimana AlterAI Market ID Bekerja'}
        </h2>
        {#if $language === 'en'}
          <p>
            AlterAI Market ID is engineered as an autonomous intelligence pipeline monitoring official exchange feeds around the clock:
          </p>
          <ul class="list-disc list-inside space-y-2 text-slate-300 pl-2">
            <li><strong>Filtering &amp; Deduplication:</strong> Eliminates routine administrative clutter such as standard public-expose notices so you only inspect high-signal filings.</li>
            <li><strong>Strict 3-Category Classification:</strong> Tests each disclosure for major conglomerate accumulation (<code>KONGLO_MOVE</code>), control/shell injection shifts (<code>BACKDOOR_LISTING</code>), or ordinary routine filings (<code>IRRELEVANT</code>).</li>
            <li><strong>Conglomerate Crossing Detection:</strong> Tracks controlling shareholder transfers, block negotiation crossings, and verified participation by major Indonesian business groups.</li>
          </ul>
        {:else}
          <p>
            AlterAI Market ID dirancang sebagai sistem intelijen terotomasi yang bekerja memantau seluruh saluran resmi bursa 24 jam sehari tanpa henti:
          </p>
          <ul class="list-disc list-inside space-y-2 text-slate-300 pl-2">
            <li><strong>Penyaringan &amp; Deduplikasi:</strong> Menyingkirkan kebisingan data seperti jadwal paparan publik rutin atau pengumuman administratif biasa, sehingga Anda hanya menerima informasi bernilai strategis tinggi.</li>
            <li><strong>Klasifikasi 3-Kategori Ketat:</strong> Menguji apakah suatu pengumuman mengandung indikasi akumulasi modal besar (<code>KONGLO_MOVE</code>), perubahan kendali bisnis (<code>BACKDOOR_LISTING</code>), atau sekadar rutinitas bursa (<code>IRRELEVANT</code>).</li>
            <li><strong>Pelacakan Transaksi Konglomerat:</strong> Memindai perpindahan saham pemegang saham pengendali, crossing transaksi jumbo di pasar negosiasi, dan keterlibatan figur konglomerat terkemuka Indonesia.</li>
          </ul>
        {/if}
      </section>

      <section class="space-y-4">
        <h2 class="font-outfit font-bold text-2xl text-white">
          {$language === 'en' ? 'Practical Edge for Your Decisions' : 'Nilai Tambah Nyata Bagi Keputusan Anda'}
        </h2>
        {#if $language === 'en'}
          <p>
            This platform is an objective research instrument, not a speculative signal group. Complex exchange disclosures are distilled into a 30-second factual brief delivered to WhatsApp: buyer identity, block size and execution price, plus fundamental implications.
          </p>
          <p>
            With verified facts surfaced early, you gain room to complete independent fundamental due diligence before broad market consensus reprices the capital flow.
          </p>
        {:else}
          <p>
            Sistem ini bukan grup pemberi rekomendasi sinyal spekulatif. AlterAI Market ID adalah instrumen riset objektif. Dokumen bursa yang rumit disarikan menjadi ringkasan faktual 30 detik yang dikirim langsung ke WhatsApp Anda: siapa pihak pembeli, berapa volume dan harga transaksi, serta apa implikasi fundamentalnya bagi emiten tersebut.
          </p>
          <p>
            Dengan fakta yang terverifikasi lebih awal, Anda memiliki ruang waktu untuk melakukan analisis mendalam secara mandiri sebelum pasar secara luas menyadari pergerakan modal tersebut.
          </p>
        {/if}
      </section>

      <!-- Key Takeaways Box -->
      <div class="p-6 sm:p-8 rounded bg-red-950/20 border border-[#E1242E]/30">
        <h3 class="font-outfit font-bold text-[#E1242E] text-lg sm:text-xl flex items-center gap-2 mb-4">
          <CheckCircle size={22} weight="fill" />
          {$language === 'en' ? 'Core Functions & Benefits:' : 'Fungsi & Manfaat Sistem:'}
        </h3>
        <ul class="space-y-2.5 text-sm sm:text-base text-slate-300">
          <li class="flex items-start gap-2">
            <span class="text-[#E1242E] font-bold">•</span>
            <span>{$language === 'en' ? 'Automated 24/7 exchange monitoring without reading dozens of dense PDF filings manually.' : 'Pemantauan bursa otomatis 24/7 tanpa perlu membaca puluhan dokumen PDF secara manual.'}</span>
          </li>
          <li class="flex items-start gap-2">
            <span class="text-[#E1242E] font-bold">•</span>
            <span>{$language === 'en' ? 'Early detection of block negotiation crossings and controlling conglomerate capital moves.' : 'Deteksi awal transaksi negosiasi crossing jumbo dan manuver konglomerat pengendali saham.'}</span>
          </li>
          <li class="flex items-start gap-2">
            <span class="text-[#E1242E] font-bold">•</span>
            <span>{$language === 'en' ? 'Concise 30-second human-readable briefs delivered directly to your phone via verified WhatsApp alerts.' : 'Ringkasan bahasa manusia 30 detik dikirim langsung ke ponsel Anda via WhatsApp resmi.'}</span>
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
          class="group bg-[#0A0A0A] border border-white/10 rounded overflow-hidden hover:border-emerald-500/50 transition-all duration-300 hover:-translate-y-2 hover:shadow-[0_12px_40px_rgba(16,185,129,0.2)] flex flex-col h-full cursor-pointer"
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
          href="/articles/stock-fundamental"
          class="group bg-[#0A0A0A] border border-white/10 rounded overflow-hidden hover:border-emerald-500/50 transition-all duration-300 hover:-translate-y-2 hover:shadow-[0_12px_40px_rgba(16,185,129,0.2)] flex flex-col h-full cursor-pointer"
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
      </div>
    </div>

    <div class="mt-12 glass-card !rounded p-8 text-center border-emerald-500/30">
      <h3 class="font-outfit font-extrabold text-xl sm:text-2xl text-white mb-2">
        {$t("articles.cta.notif_title")}
      </h3>
      <p class="text-slate-300 text-sm max-w-lg mx-auto mb-6">
        {$t("articles.cta.notif_desc")}
      </p>
      <a href="/connect" class="btn-patriot inline-flex items-center gap-2">
        <WhatsappLogo size={20} weight="fill" />
        <span>{$t("articles.cta.notif_btn")}</span>
      </a>
    </div>
  </main>

  <Footer />
</div>
