<script lang="ts">
  import { onMount } from 'svelte';
  import {
    Newspaper,
    Sparkle,
    TrendUp,
    TrendDown,
    Clock,
    Tag,
    ArrowUpRight,
    CaretRight,
    Broadcast
  } from 'phosphor-svelte';
  import { clientCacheDB } from '../../models/clientCacheDB';

  export let currentMarket: string = 'all';

  let isLoading = false;
  let newsItems: any[] = [];

  // Market-specific AI Executive Summaries
  $: marketSummary = (() => {
    switch (currentMarket) {
      case 'idx':
        return {
          title: "Ringkasan Eksekutif AI Pasar Saham Indonesia",
          badge: "BULLISH BIAS SELEKTIF",
          badgeColor: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
          points: [
            "Arus akumulasi investor institusi asing bertahan positif pada sektor perbankan utama dan konsumsi.",
            "Aksi korporasi akuisisi grup konglomerat menopang likuiditas transaksi harian bursa domestik.",
            "Sentimen stabilitas nilai tukar Rupiah memberikan ruang bernapas bagi emiten importir bahan baku."
          ],
          sourceHint: "Sumber: Bursa Efek Indonesia, CNBC Indonesia, dan Kontan Market Feed"
        };
      case 'us':
        return {
          title: "Ringkasan Eksekutif AI Pasar Wall Street",
          badge: "NETRAL KONSOLIDASI",
          badgeColor: "bg-blue-500/20 text-blue-300 border-blue-500/40",
          points: [
            "Musim rilis laba emiten teknologi raksasa melampaui proyeksi konsensus analis pasar New York.",
            "Imbal hasil obligasi pemerintah sepuluh tahun bergerak stabil meredam tekanan volatilitas indeks.",
            "Sektor kecerdasan buatan dan semikonduktor memimpin perputaran modal jangka pendek."
          ],
          sourceHint: "Sumber: Wall Street Journal, Bloomberg, dan TradingView US Market Feed"
        };
      case 'btc':
        return {
          title: "Ringkasan Eksekutif AI Pasar Aset Digital",
          badge: "BULLISH EKSPANSI SEJATI",
          badgeColor: "bg-amber-500/20 text-amber-300 border-amber-500/40",
          points: [
            "Arus dana masuk bersih melalui instrumen ETF Spot mempertahankan rata-rata serapan tinggi.",
            "Jumlah pasokan koin pada bursa terpusat mencatat penurunan berkelanjutan ke level terendah.",
            "Tingkat daya komputasi hashrate jaringan bertahan kokoh di puncak historis."
          ],
          sourceHint: "Sumber: On-Chain Whale Radar, Deribit, dan Farside ETF Inflow Desk"
        };
      case 'xau':
        return {
          title: "Ringkasan Eksekutif AI Pasar Komoditas dan Emas",
          badge: "BULLISH LINDUNG NILAI KUAT",
          badgeColor: "bg-yellow-500/20 text-yellow-300 border-yellow-500/40",
          points: [
            "Pembelian emas fisik oleh bank sentral dunia menjadi pondasi kuat penahan koreksi harga.",
            "Pengetatan kuota produksi energi menopang stabilitas harga minyak mentah di pasar internasional.",
            "Permintaan komoditas industri seperti tembaga dan kelapa sawit terdorong oleh konsumsi manufaktur."
          ],
          sourceHint: "Sumber: CME Comex, London Bullion Market Association, dan OPEC Monitor"
        };
      case 'congress':
        return {
          title: "Ringkasan Eksekutif AI Transaksi Kongres Amerika",
          badge: "MONITORING INFORMASI INSIDER",
          badgeColor: "bg-purple-500/20 text-purple-300 border-purple-500/40",
          points: [
            "Pengungkapan transaksi anggota dewan menunjukkan konsentrasi pembelian pada sektor energi dan pertahanan.",
            "Penjualan parsial saham perbankan mendahului penyesuaian regulasi permodalan perbankan federal.",
            "Rotasi posisi pejabat publik memberikan indikasi tren alokasi modal institusional jangka menengah."
          ],
          sourceHint: "Sumber: US Senate Financial Disclosures dan House Stock Act Reports"
        };
      default:
        return {
          title: "Ringkasan Eksekutif AI Makro Global Terpadu",
          badge: "BULLISH BIAS GLOBAL",
          badgeColor: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
          points: [
            "Pelonggaran siklus moneter global membuka jalur likuiditas baru ke instrumen berisiko dan komoditas.",
            "Divergensi pertumbuhan antar kawasan memicu rotasi modal lintas bursa secara selektif.",
            "Emas dan aset digital mencatatkan korelasi positif sebagai instrumen lindung nilai modern."
          ],
          sourceHint: "Sumber: TradingView Macro Intelligence dan Global Market Council"
        };
    }
  })();

  // Default Fallback News Items based on active market
  $: sampleNews = (() => {
    switch (currentMarket) {
      case 'idx':
        return [
          { title: "Bank Central Asia Membukukan Pertumbuhan Kredit Sehat pada Kuartal Ketiga", source: "IDX Channel", time: "18 menit lalu", impact: "Tinggi", category: "Emiten Perbankan" },
          { title: "Barito Renewables Energy Menyelesaikan Penambahan Kapasitas Pembangkit Panas Bumi", source: "Kontan", time: "34 menit lalu", impact: "Tinggi", category: "Energi Bersih" },
          { title: "Bank Indonesia Mempertahankan Suku Bunga Acuan untuk Menjaga Stabilitas Nilai Tukar", source: "CNBC Indonesia", time: "1 jam lalu", impact: "Sedang", category: "Kebijakan Moneter" }
        ];
      case 'us':
        return [
          { title: "Nvidia Meluncurkan Platform Semikonduktor AI Generasi Terbaru dengan Efisiensi Tinggi", source: "Bloomberg", time: "22 menit lalu", impact: "Tinggi", category: "Teknologi AI" },
          { title: "Apple Mengumumkan Ekspansi Layanan Berlangganan dan Pembelian Kembali Saham Mandiri", source: "Reuters", time: "45 menit lalu", impact: "Sedang", category: "Big Tech" },
          { title: "Indeks S and P 500 Menguat Ditopang Kinerja Positif Sektor Industri dan Finansial", source: "TradingView US", time: "1 jam lalu", impact: "Tinggi", category: "Pasar Saham" }
        ];
      case 'btc':
        return [
          { title: "Arus Dana Masuk ETF Spot Bitcoin Wall Street Mencatatkan Akumulasi Bersih Mingguan", source: "Farside Investors", time: "15 menit lalu", impact: "Tinggi", category: "ETF Spot" },
          { title: "Aktivitas Dompet Paus Menunjukkan Pemindahan Koin dari Bursa ke Penyimpanan Dingin", source: "Whale Radar", time: "38 menit lalu", impact: "Tinggi", category: "On-Chain" },
          { title: "Tingkat Kesulitan Penambangan Bitcoin Menyesuaikan Naik Mencerminkan Partisipasi Kuat", source: "Coindesk", time: "2 jam lalu", impact: "Sedang", category: "Mining Hashrate" }
        ];
      case 'xau':
        return [
          { title: "Harga Emas Spot Dunia Menguji Rekor Tertinggi Baru di Tengah Pembelian Bank Sentral", source: "CME Comex", time: "12 menit lalu", impact: "Tinggi", category: "Emas Spot" },
          { title: "Minyak Mentah Brent Bertahan Stabil Menanti Keputusan Kuota Produksi Negara Pengekspor", source: "OPEC Monitor", time: "50 menit lalu", impact: "Tinggi", category: "Minyak Mentah" },
          { title: "Ekspor Minyak Kelapa Sawit Menunjukkan Kenaikan Permintaan dari Pasar Konsumsi Asia", source: "Market Insider", time: "2 jam lalu", impact: "Sedang", category: "Komoditas Sawit" }
        ];
      case 'congress':
        return [
          { title: "Laporan Stock Act: Pejabat Komite Anggaran Melaporkan Pembelian Saham Sektor Semikonduktor", source: "House Records", time: "25 menit lalu", impact: "Tinggi", category: "Insider Kongres" },
          { title: "Anggota Senat Melaporkan Transaksi Pelepasan Obligasi Daerah Menjelang Rapat Kebijakan", source: "Senate Disclosures", time: "1 jam lalu", impact: "Sedang", category: "Transaksi Saham" },
          { title: "Pengawasan Regulasi Sektor Kecerdasan Buatan Mendapatkan Dukungan Bipartisan Parlemen", source: "Capitol Hill News", time: "3 jam lalu", impact: "Sedang", category: "Regulasi Pasar" }
        ];
      default:
        return [
          { title: "Kalender Berita TradingView: Pasar Menantikan Rilis Data Ketenagakerjaan Global", source: "TradingView", time: "10 menit lalu", impact: "Tinggi", category: "Makroekonomi" },
          { title: "Indeks Dolar Amerika Mengalami Pelemahan Tipis Memberi Dorongan pada Aset Acuan", source: "Reuters", time: "30 menit lalu", impact: "Tinggi", category: "Valuta Asing" },
          { title: "Survei Sentimen Manajer Pembelian Manufaktur Global Menunjukkan Pemulihan Bertahap", source: "S and P Global", time: "1 jam lalu", impact: "Sedang", category: "Ekonomi Riil" }
        ];
    }
  })();

  async function fetchMarketNews() {
    isLoading = true;
    try {
      let endpoint = "/api/v1/macro/hot-news";
      if (currentMarket === 'idx') endpoint = "/api/v1/idx/news";
      else if (currentMarket === 'us') endpoint = "/api/v1/us/news";
      else if (currentMarket === 'btc') endpoint = "/api/v1/crypto/btc/news";
      else if (currentMarket === 'congress') endpoint = "/api/v1/us/congress/recent";

      const res = await fetch(`http://localhost:8045${endpoint}`);
      if (res.ok) {
        const json = await res.json();
        const items = json.news || json.data || json || [];
        if (Array.isArray(items) && items.length > 0) {
          newsItems = items.slice(0, 6);
          await clientCacheDB.saveNavbarCategoryCache(currentMarket, "hot_news", newsItems, 300000);
        } else {
          newsItems = sampleNews;
        }
      } else {
        const cached = await clientCacheDB.getNavbarCategoryCache<any[]>(currentMarket, "hot_news");
        newsItems = (cached && cached.data) ? cached.data : sampleNews;
      }
    } catch {
      const cached = await clientCacheDB.getNavbarCategoryCache<any[]>(currentMarket, "hot_news");
      newsItems = (cached && cached.data) ? cached.data : sampleNews;
    } finally {
      isLoading = false;
    }
  }

  $: if (currentMarket) {
    fetchMarketNews();
  }

  onMount(() => {
    fetchMarketNews();
  });
</script>

<section class="w-full mt-10 pt-8 border-t border-slate-800/80 space-y-6">
  <!-- Section Title -->
  <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
    <div>
      <div class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full border border-purple-500/40 bg-purple-500/10 text-xs font-semibold text-purple-300 mb-1.5">
        <Broadcast size={14} class="text-purple-400 animate-pulse" />
        <span>Hot News and AI Market Briefing</span>
      </div>
      <h3 class="text-xl sm:text-2xl font-extrabold text-white tracking-tight">
        Berita Terhangat Pasar
      </h3>
      <p class="text-xs text-slate-400">
        Berita aktual bursa terintegrasi dengan ringkasan sentimen kecerdasan buatan
      </p>
    </div>

    <!-- Quick Link to Dedicated News Route -->
    <a
      href="/news"
      class="self-start sm:self-auto inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-purple-600/20 hover:bg-purple-600 text-purple-300 hover:text-white border border-purple-500/40 text-xs font-bold transition group"
    >
      <span>Buka Pusat Berita dan Putusan AI Lengkap</span>
      <ArrowUpRight size={14} class="group-hover:translate-x-0.5 group-hover:-translate-y-0.5 transition-transform" />
    </a>
  </div>

  <!-- 1. AI EXECUTIVE SUMMARY (TOP BANNER) -->
  <div class="rounded-2xl p-5 md:p-6 bg-gradient-to-r from-slate-900 via-slate-900 to-purple-950/25 border border-purple-500/30 shadow-xl space-y-3">
    <div class="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-slate-800">
      <div class="flex items-center gap-2">
        <Sparkle size={18} class="text-purple-400 animate-pulse" />
        <span class="font-bold text-white text-sm sm:text-base">
          {marketSummary.title}
        </span>
      </div>

      <span class={`text-[10px] font-extrabold px-2.5 py-1 rounded-full border tracking-wide uppercase ${marketSummary.badgeColor}`}>
        {marketSummary.badge}
      </span>
    </div>

    <!-- 3 Core Points -->
    <div class="grid grid-cols-1 md:grid-cols-3 gap-3 pt-1">
      {#each marketSummary.points as point, idx}
        <div class="p-3.5 rounded-xl bg-slate-950/60 border border-slate-800/80 space-y-1.5">
          <div class="flex items-center gap-1.5 text-[10px] text-purple-400 font-bold uppercase font-mono">
            <span>Poin Utama {idx + 1}</span>
          </div>
          <p class="text-xs text-slate-200 leading-relaxed">
            {point}
          </p>
        </div>
      {/each}
    </div>

    <div class="text-[10px] text-slate-500 font-mono pt-1">
      {marketSummary.sourceHint}
    </div>
  </div>

  <!-- 2. HOT NEWS CARDS GRID (BOTTOM FEED) -->
  <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
    {#each (newsItems.length > 0 ? newsItems : sampleNews) as item}
      <div class="p-4 rounded-xl bg-slate-900/60 hover:bg-slate-900/90 border border-slate-800 hover:border-purple-500/50 transition-all duration-200 flex flex-col justify-between space-y-3 group">
        <div class="space-y-2">
          <div class="flex items-center justify-between gap-2 text-[10px] text-slate-400 font-mono">
            <span class="px-2 py-0.5 rounded bg-slate-800 text-purple-300 font-bold border border-slate-700">
              {item.source || "Bursa Feed"}
            </span>
            <div class="flex items-center gap-2 text-slate-500">
              {#if item.date}
                <span class="text-slate-400">{item.date}</span>
                <span>•</span>
              {/if}
              <span class="flex items-center gap-1">
                <Clock size={11} />
                <span>{item.time || "Baru saja"}</span>
              </span>
            </div>
          </div>

          <h4 class="text-xs md:text-sm font-semibold text-white group-hover:text-purple-300 transition-colors line-clamp-2">
            {item.title}
          </h4>
        </div>

        <div class="pt-2.5 border-t border-slate-800/60 flex items-center justify-between text-[11px]">
          <span class="text-slate-400 flex items-center gap-1">
            <Tag size={12} class="text-purple-400" />
            <span>{item.category || "Pasar Modal"}</span>
          </span>

          <span class="text-[10px] px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 font-bold uppercase">
            {item.impact || "Tinggi"}
          </span>
        </div>
      </div>
    {/each}
  </div>
</section>

