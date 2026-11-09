import { writable, derived } from 'svelte/store';

export type Language = 'id' | 'en';

export const translations: Record<Language, Record<string, string>> = {
  id: {
    // Navbar
    "nav.brand": "IDX-Intel AI",
    "nav.us_brand": "US-Intel AI",
    "nav.badge": "IHSG",
    "nav.badge_us": "S&P 500 & NASDAQ",
    "nav.ihsg": "IHSG",
    "nav.sp500": "S&P 500",
    "nav.btc": "Crypto",
    "nav.xau": "XAU",
    "nav.macro": "Makro & Komoditas",
    "nav.stocks": "Grid Saham",
    "nav.demoSystem": "Sistem Demo",
    "nav.why": "Kenapa",
    "nav.features": "Fitur",
    "nav.pricing": "Harga",
    "nav.faq": "FAQ",
    "nav.demo": "Tanya AI",
    "nav.back": "Kembali ke Dashboard",
    "nav.getStarted": "Gabung Sekarang",

    // Stocks Grid Dashboard
    "stocks.title": "Market Intelligence Grid",
    "stocks.subtitle": "Pemantauan Multi-Aset Real-Time BEI, Wall Street S&P 500, Kongres AS, Bitcoin & Emas",
    "stocks.searchPlaceholder": "Cari ticker, nama emiten, sektor, atau konglomerat... Tekan '/' untuk fokus",
    "stocks.barometer.title": "Barometer Pasar Global",
    "stocks.barometer.subtitle": "Pilih salah satu instrumen di bawah untuk memuat live chart real-time",
    "stocks.tabs.all": "Semua Pasar",
    "stocks.tabs.idx": "IDX BEI",
    "stocks.tabs.us": "Wall Street S&P 500",
    "stocks.tabs.btc": "Bitcoin BTC",
    "stocks.tabs.xau": "Spot Gold XAU",
    "stocks.tabs.congress": "Transaksi Kongres AS",
    "stocks.card.details": "Analisis Forensik",
    "stocks.card.moat": "Moat Keunggulan",
    "stocks.card.pe": "P/E Ratio",
    "stocks.card.forwardPe": "Forward P/E",
    "stocks.card.peg": "PEG Ratio",
    "stocks.card.pbv": "PBV",
    "stocks.card.roe": "ROE",
    "stocks.card.der": "DER",
    "stocks.card.netMargin": "Net Margin",
    "stocks.card.divYield": "Div Yield",
    "stocks.card.marketCap": "Market Cap",
    "stocks.card.range52w": "Rentang 52 Minggu",
    "stocks.card.congressBadge": "Transaksi STOCK Act",
    "floating.tanyaAi": "Tanya AI",
    "floating.onlineStatus": "AI Online 24/7",
    "floating.tooltip": "Konsultasi Pasar, Saham & Portofolio 24/7",
    "stocks.modal.forensic": "Dossier Forensik AI",
    "stocks.modal.congress": "Aktivitas Kongres AS",
    "stocks.modal.financials": "Fundamental & Valuasi",
    "stocks.modal.close": "Tutup",
    "stocks.modal.engineLabel": "Mesin Analisis",
    "stocks.modal.engineHermes": "Cognitive AI Dossier",
    "stocks.modal.engineLangGraph": "LangGraph Quantitative Fast",
    "stocks.loading": "Memuat data intelijen pasar...",
    "stocks.empty": "Tidak ada data aset ditemukan.",
    "stocks.pagination.prev": "Sebelumnya",
    "stocks.pagination.next": "Selanjutnya",
    "stocks.pagination.page": "Halaman",

    // Hero Section
    "hero.badge": "🇮🇩 IDX INTELLIGENCE & 🇺🇸 WALL STREET S&P 500 / NASDAQ",
    "hero.title":
      "Bangun Sistem yang Mengubah Informasi Pasar Menjadi Keputusan Investasi yang Tepat.",
    "hero.subtitle":
      "IDX-Intel AI & US-Intel AI memantau pergerakan pasar saham BEI, Wall Street (S&P 500 & NASDAQ), serta komoditas global 24/7 dan mengirimkan ringkasan penting langsung ke WhatsApp Anda.",
    "hero.btn.primary": "Sistem Demo",
    "hero.btn.secondary": "Gabung Komunitas",

    // Problem Section
    "prob.badge": "MASALAH UTAMA",
    "prob.title": "Anda bukan kekurangan informasi, masalah anda adalah:",
    "prob.1.title": "Informasi Terlambat Sampai",
    "prob.1.desc1":
      "Saat berita keterbukaan informasi atau aksi korporasi muncul di portal berita umum, pergerakan harga saham sering kali sudah selesai karena smart money telah bergerak lebih awal.",
    "prob.1.desc2":
      "Investor ritel yang mengandalkan berita konvensional sering terjebak membeli di harga pucuk (buying at the top) atau menjual saat panik di dasar, kehilangan momentum krusial yang sesungguhnya.",
    "prob.2.title": "Keputusan Berbasis Emosi & FOMO",
    "prob.2.desc1":
      "Tanpa data objektif dan verifikasi transaksi konglomerat, keputusan investasi mudah terseret euforia pasar saat harga hijau, atau panik berlebih (panic selling) saat koreksi tajam.",
    "prob.2.desc2":
      "Emosi dan bias psikologis adalah musuh terbesar investor. Mengandalkan intuisi tanpa sistem penyaring informasi terukur secara konsisten mengikis modal portofolio dalam jangka panjang.",
    "prob.3.title": "Tenggelam dalam Ratusan Dokumen",
    "prob.3.desc1":
      "Setiap hari bursa mempublikasikan puluhan laporan keterbukaan, lapkeu ratusan halaman, hingga prospektus rights issue yang padat regulasi dan istilah hukum yang rumit.",
    "prob.3.desc2":
      "Membaca dan membedah seluruh dokumen tersebut secara manual membutuhkan waktu berjam-jam yang mustahil dilakukan oleh investor perorangan di tengah rutinitas harian.",
    "prob.4.title": "Ketiadaan Sistem Otomasi Real-Time",
    "prob.4.desc1":
      "Memantau keterbukaan informasi BEI, rotasi pasar global Wall Street, dan crossing negosiasi jumbo secara manual selama 24 jam adalah pekerjaan yang tidak efisien.",
    "prob.4.desc2":
      "Tanpa agen AI yang bekerja otomatis memfilter data bursa setiap detik, anomali pergerakan uang pintar dan akumulasi pengendali baru akan terus terlewat dari radar Anda.",

    // Filter Section
    "filter.title": "IDX-Intel AI & US-Intel AI bukan untuk semua orang.",
    "filter.btn": "Gabung Komunitas",
    "filter.not.title": "Sistem ini bukan untuk Anda jika:",
    "filter.not.1": "Mencari sinyal beli instan tanpa analisa.",
    "filter.not.2": "Ingin cepat kaya dalam semalam.",
    "filter.not.3": "Tidak mau memahami data dan pergerakan pasar.",
    "filter.yes.title": "Sistem ini cocok jika Anda:",
    "filter.yes.1": "Ingin memantau aktivitas saham IDX dan Wall Street secara objektif.",
    "filter.yes.2": "Ingin mendapatkan ringkasan data penting dalam hitungan detik.",
    "filter.yes.3": "Serius membangun keputusan investasi berbasis data dan teknologi AI.",

    // Deliverables Section
    "deliv.badge": "FITUR UTAMA",
    "deliv.title": "Apa yang akan Anda dapatkan?",
    "deliv.1.title": "🇮🇩 Saham Indonesia & Top 200 Konglomerat BEI (24/7)",
    "deliv.1.desc":
      "Setiap kali ada pengumuman keterbukaan informasi BEI, Konglo Move, Crossing Jumbo, atau Backdoor Listing, AI langsung merangkum intinya ke WhatsApp Anda.",
    "deliv.2.title": "🇺🇸 S&P 500, NASDAQ & Sektor Komoditas Global",
    "deliv.2.desc":
      "Analisis rotasi sektor Wall Street, Semikonduktor, Big Tech NASDAQ, Perbankan AS, serta pergerakan komoditas strategis (Emas, Minyak, Timah, Tembaga).",

    // Authority Section
    "auth.badge": "DIBANGUN OLEH",
    "auth.title": "Ternak AI & IDX Intelligence Lab",
    "auth.desc":
      "Dibangun oleh praktisi pasar modal dan AI engineer yang memahami seluk-beluk keterbukaan informasi bursa. Sistem ini dirancang untuk bekerja secara otomatis, terstruktur, dan akurat tanpa rekayasa data.",

    // Pricing Section
    "price.title": "Daftar & Gabung Sekarang",
    "price.badge": "AKSES PENUH · SEUMUR HIDUP",
    "price.normal": "Rp 999.000",
    "price.free": "Rp 0",
    "price.free.tag": "(GRATIS / FREE)",
    "price.check.1": "Pemantauan Keterbukaan Informasi BEI & Aktivitas Saham 24/7",
    "price.check.2": "Notifikasi real-time via WhatsApp langsung ke ponsel Anda",
    "price.check.3": "Analisis cerdas atas aktivitas saham dan pergerakan pasar modal",
    "price.check.4": "Akses tanya jawab interaktif ke AI Customer Service seputar pasar",
    "price.btn": "Daftar & Gabung WhatsApp Gratis",

    // FAQ Section
    "faq.title": "FAQ",
    "faq.q1": "Apakah IDX-Intel AI berbayar?",
    "faq.a1":
      "Tidak. Saat ini akses 100% GRATIS (dari nilai normal Rp 999.000). Anda bisa langsung bergabung ke grup WhatsApp kami.",
    "faq.q2": "Apakah ini grup sinyal saham?",
    "faq.a2":
      "Bukan. IDX-Intel AI adalah sistem pemantau data dan penyaring informasi bursa, membantu Anda mendapatkan fakta lebih cepat dan objektif.",
    "faq.q3": "Dari mana data diambil?",
    "faq.a3":
      "Sistem memantau pengumuman resmi Bursa Efek Indonesia (BEI) dan media finansial terpercaya secara real-time.",
    "faq.q4": "Bagaimana cara bergabung?",
    "faq.a4":
      "Cukup klik tombol Gabung Sekarang, scan QR Code atau gunakan link undangan grup WhatsApp yang disediakan.",
    "faq.q5": "Apakah saya bisa bertanya ke AI?",
    "faq.a5":
      "Ya, Anda bisa berinteraksi melalui menu Tanya AI untuk berkonsultasi seputar informasi bursa.",

    // Footer
    "footer.tagline":
      "IDX-Intel AI & US-Intel AI · Platform Intelijen Pasar Modal Indonesia & Global",
    "footer.copy": "© 2026 Ternak Automation. All rights reserved.",

    // Connect / Gabung Komunitas
    "connect.badge": "Komunitas Eksklusif Investor & Trader",
    "connect.back": "Kembali ke Beranda",
    "connect.title": "Gabung Komunitas WhatsApp Intelijen Pasar",
    "connect.subtitle": "Pindai QR code di bawah atau klik tombol untuk langsung bergabung ke komunitas resmi Ternak Saham dan menerima update pasar secara real-time.",
    "connect.btn.join": "Gabung Grup WhatsApp Sekarang",
    "connect.scan_hint": "Arahkan kamera ponsel Anda untuk memindai QR code",
    "connect.steps.title": "Petunjuk Langkah Bergabung:",
    "connect.steps.1": "Buka aplikasi kamera atau pemindai QR di ponsel pintar Anda.",
    "connect.steps.2": "Arahkan kamera ke QR code di atas, atau langsung klik tombol hijau di atas.",
    "connect.steps.3": "Ketuk 'Bergabung ke Komunitas' di WhatsApp untuk langsung masuk ke grup diskusi dan sinyal pasar.",

    // Macro & Commodities
    "macro.badge": "Benchmark Energi & Logam Dunia",
    "macro.title": "11 Komoditas Utama & Pasar Makro Dunia",
    "macro.subtitle": "Grafik visual interaktif real-time dengan status momentum pergerakan modal pembeli vs penjual.",
    "macro.live_feed": "Live Feed Real-Time",
    "macro.auto_refresh": "Auto-Refresh Aktif",
    "macro.low": "R",
    "macro.high": "T",
    "commodities.Perak": "Perak",
    "commodities.Minyak Mentah WTI": "Minyak Mentah WTI",
    "commodities.Minyak Mentah Brent": "Minyak Mentah Brent",
    "commodities.Gas Alam": "Gas Alam",
    "commodities.Batubara": "Batubara",
    "commodities.Nikel": "Nikel",
    "commodities.Timah": "Timah",
    "commodities.Tembaga": "Tembaga",
    "commodities.Aluminium": "Aluminium",
    "commodities.Gandum": "Gandum",
    "commodities.Jagung": "Jagung",
    "commodities.CPO": "Minyak Kelapa Sawit (CPO)",
    "categories.Logam Mulia": "Logam Mulia",
    "categories.Energi": "Energi",
    "categories.Logam Industri": "Logam Industri",
    "categories.Agrikultur": "Agrikultur",
    "momentum.Strong Buyer Momentum": "Momentum Pembeli Kuat",
    "momentum.Moderate Buying Interest": "Minat Beli Moderat",
    "momentum.Consolidation Range": "Rentang Konsolidasi",
    "momentum.Minor Seller Pressure": "Tekanan Jual Ringan",
    "momentum.Sellers In Control": "Penjual Memegang Kendali",

    // Macro News and Institutional Suite
    "macro.suite.title": "Pusat Intelijen Berita dan Kalender Makro",
    "macro.suite.subtitle": "Pemantauan Berita Ekonomi Global, Kalender Ekonomi Dua Tahun Penuh, dan Analisis Pakar AI",
    "macro.sessions.title": "Sesi Bursa:",
    "macro.sessions.open": "Buka",
    "macro.sessions.closed": "Tutup",
    "macro.top3.title": "Top Berita Utama Terkini",
    "macro.summary.title": "Ringkasan Eksekutif AI Makro Global",
    "macro.summary.badge": "BIAS BULLISH GLOBAL KUAT",
    "macro.verdict.tab": "Putusan Cepat AI",
    "macro.calendar.tab": "Kalender Ekonomi",
    "macro.council.tab": "AI Expert Analysis",
    "macro.verdict.status": "Status Analisis Otomatis: Berita Terkini Telah Diproses",
    "macro.verdict.consensus": "Konsensus Suara Dewan",
    "macro.verdict.vance": "Hasil Putusan Grand Master Vance",
    "macro.verdict.guidance": "Panduan Taktis Eksekusi",
    "macro.verdict.volatility": "Estimasi Rentang Volatilitas",
    "macro.verdict.refreshBtn": "Perbarui Analisis Sekarang",
    "macro.verdict.refreshing": "Memproses Berita...",
    "macro.calendar.filters": "Filter Peristiwa",
    "macro.calendar.timeRange": "Periode",
    "macro.calendar.allReleases": "Semua Rilis",
    "macro.calendar.upcoming": "Mendatang",
    "macro.calendar.today": "Hari Ini",
    "macro.calendar.thisWeek": "Pekan Ini",
    "macro.calendar.impact": "Tingkat Dampak",
    "macro.calendar.currency": "Mata Uang",
    "macro.calendar.high": "Dampak Tinggi",
    "macro.calendar.medium": "Dampak Sedang",
    "macro.calendar.low": "Dampak Rendah",
    "macro.calendar.all": "Semua",
    "macro.calendar.prev": "Sebelumnya",
    "macro.calendar.forecast": "Konsensus",
    "macro.calendar.actual": "Aktual",
    "macro.council.conviction": "Tingkat Keyakinan",
    "macro.council.impactPips": "Dampak Pips",
    "macro.council.thesis": "Tesis Analisis Independen",
  },
  en: {
    // Navbar
    "nav.brand": "IDX-Intel AI",
    "nav.us_brand": "US-Intel AI",
    "nav.badge": "IHSG",
    "nav.badge_us": "S&P 500 & NASDAQ",
    "nav.ihsg": "IHSG",
    "nav.sp500": "S&P 500",
    "nav.btc": "Crypto",
    "nav.xau": "XAU",
    "nav.macro": "Macro & Commodities",
    "nav.stocks": "Stocks Grid",
    "nav.demoSystem": "Demo System",
    "nav.why": "Why Us",
    "nav.features": "Features",
    "nav.pricing": "Pricing",
    "nav.faq": "FAQ",
    "nav.demo": "Ask AI",
    "nav.back": "Back to Dashboard",
    "nav.getStarted": "Join Now",

    // Stocks Grid Dashboard
    "stocks.title": "Market Intelligence Grid",
    "stocks.subtitle": "Real-Time Multi-Asset Intelligence for IDX, Wall Street S&P 500, US Congress, Bitcoin & Gold",
    "stocks.searchPlaceholder": "Search ticker, company name, sector, or conglomerate... Press '/' to focus",
    "stocks.barometer.title": "Global Market Barometer",
    "stocks.barometer.subtitle": "Select an instrument below to load its real-time interactive live chart",
    "stocks.tabs.all": "All Markets",
    "stocks.tabs.idx": "IDX Indonesia",
    "stocks.tabs.us": "Wall Street S&P 500",
    "stocks.tabs.btc": "Bitcoin BTC",
    "stocks.tabs.xau": "Spot Gold XAU",
    "stocks.tabs.congress": "US Congress Trades",
    "stocks.card.details": "Forensic Analysis",
    "stocks.card.moat": "Economic Moat",
    "stocks.card.pe": "P/E Ratio",
    "stocks.card.forwardPe": "Forward P/E",
    "stocks.card.peg": "PEG Ratio",
    "stocks.card.pbv": "P/B Ratio",
    "stocks.card.roe": "ROE",
    "stocks.card.der": "D/E Ratio",
    "stocks.card.netMargin": "Net Margin",
    "stocks.card.divYield": "Div Yield",
    "stocks.card.marketCap": "Market Cap",
    "stocks.card.range52w": "52-Week Range",
    "stocks.card.congressBadge": "STOCK Act Trades",
    "floating.tanyaAi": "Ask AI",
    "floating.onlineStatus": "AI Online 24/7",
    "floating.tooltip": "Ask AI Market, Stock & Portfolio Forensics 24/7",
    "stocks.modal.forensic": "AI Forensic Dossier",
    "stocks.modal.congress": "US Congress Activity",
    "stocks.modal.financials": "Fundamentals & Valuation",
    "stocks.modal.close": "Close",
    "stocks.modal.engineLabel": "Analysis Engine",
    "stocks.modal.engineHermes": "Cognitive AI Dossier",
    "stocks.modal.engineLangGraph": "LangGraph Quantitative Fast",
    "stocks.loading": "Loading market intelligence...",
    "stocks.empty": "No assets found.",
    "stocks.pagination.prev": "Previous",
    "stocks.pagination.next": "Next",
    "stocks.pagination.page": "Page",

    // Hero Section
    "hero.badge": "🇮🇩 IDX INTELLIGENCE & 🇺🇸 WALL STREET S&P 500 / NASDAQ",
    "hero.title":
      "Build a System That Turns Market Information Into Smarter Investment Decisions.",
    "hero.subtitle":
      "IDX-Intel AI & US-Intel AI monitor IDX disclosures, Wall Street (S&P 500 & NASDAQ), and global commodities 24/7, sending intelligent summaries directly to your WhatsApp.",
    "hero.btn.primary": "Demo System",
    "hero.btn.secondary": "Join Community",

    // Problem Section
    "prob.badge": "CORE PROBLEMS",
    "prob.title": "You don't lack information, your problem is:",
    "prob.1.title": "Information Arrives Too Late",
    "prob.1.desc1":
      "By the time corporate actions or disclosures appear on generic news portals, price movements have often concluded as smart money already positioned themselves.",
    "prob.1.desc2":
      "Retail investors relying on mainstream media frequently get trapped buying at market peaks or panic selling at bottoms, missing the actual profitable wave.",
    "prob.2.title": "Decisions Driven by Emotion & FOMO",
    "prob.2.desc1":
      "Without objective data and verified conglomerate tracking, investment decisions easily succumb to market euphoria when green or excessive panic during sharp corrections.",
    "prob.2.desc2":
      "Emotional biases are an investor's biggest hazard. Trading on gut feelings without systematic data filters relentlessly erodes portfolio capital over time.",
    "prob.3.title": "Drowning in Hundreds of Documents",
    "prob.3.desc1":
      "Every day, exchanges release dozens of corporate disclosures, thick multi-hundred page financial statements, and dense legalistic rights issue prospectuses.",
    "prob.3.desc2":
      "Reading and extracting intelligence from all these filings manually requires hours of dedicated work that individual investors simply do not have.",
    "prob.4.title": "Lack of Automated Real-Time Systems",
    "prob.4.desc1":
      "Manually monitoring exchange filings, Wall Street sector rotations, and jumbo negotiated crossings 24/7 is an unsustainable human task.",
    "prob.4.desc2":
      "Without autonomous AI agents filtering exchange data every second, critical smart money signals and major controlling shareholder shifts will slip past your radar.",

    // Filter Section
    "filter.title": "IDX-Intel AI & US-Intel AI is not for everyone.",
    "filter.btn": "Join Community",
    "filter.not.title": "This system is not for you if you:",
    "filter.not.1": "Are looking for instant buy signals without analysis.",
    "filter.not.2": "Want to get rich quick overnight.",
    "filter.not.3": "Don't want to understand market data and movements.",
    "filter.yes.title": "This system is a fit for you if you:",
    "filter.yes.1": "Want to monitor IDX and Wall Street movements objectively.",
    "filter.yes.2": "Want to get important data summaries in seconds.",
    "filter.yes.3": "Are serious about building investment decisions based on data and AI technology.",

    // Deliverables Section
    "deliv.badge": "KEY FEATURES",
    "deliv.title": "What will you get?",
    "deliv.1.title": "🇮🇩 Indonesia Equities & Top 200 Conglomerates (24/7)",
    "deliv.1.desc":
      "Whenever there are official IDX announcements, Conglomerate Moves, Negotiated Crossings, or Backdoor Listings, AI summarizes the core into your WhatsApp.",
    "deliv.2.title": "🇺🇸 S&P 500, NASDAQ & Global Commodities",
    "deliv.2.desc":
      "Intelligence on Wall Street sector rotations, Semis, Big Tech NASDAQ, US Banks, and critical commodities (Gold, Crude Oil, Tin, Copper).",

    // Authority Section
    "auth.badge": "BUILT BY",
    "auth.title": "Ternak AI & Intelligence Lab",
    "auth.desc":
      "Built by capital market practitioners and AI engineers who understand the ins and outs of exchange disclosures. The system is designed to work automatically, structured, and accurately without data manipulation.",

    // Pricing Section
    "price.title": "Register & Join Now",
    "price.badge": "FULL ACCESS · LIFETIME",
    "price.normal": "Rp 999.000",
    "price.free": "Rp 0",
    "price.free.tag": "(FREE)",
    "price.check.1": "24/7 Monitoring of IDX & Wall Street Disclosures",
    "price.check.2": "Real-time notifications via WhatsApp direct to your phone",
    "price.check.3": "Smart analysis of stock activities and sector movements",
    "price.check.4": "Interactive Q&A access to AI Customer Service regarding the market",
    "price.btn": "Register & Join WhatsApp Free",

    // FAQ Section
    "faq.title": "FAQ",
    "faq.q1": "Are these alert services paid?",
    "faq.a1":
      "No. Currently, access is 100% FREE (from a normal value of Rp 999.000). You can join our WhatsApp groups right away.",
    "faq.q2": "Are these stock signal groups?",
    "faq.a2":
      "No. IDX-Intel AI & US-Intel AI are data monitoring and filtering platforms, helping you get facts faster and objectively.",
    "faq.q3": "Where is the data sourced from?",
    "faq.a3":
      "The system monitors official Indonesia Stock Exchange (IDX) announcements, Wall Street indices, and trusted global financial media in real-time.",
    "faq.q4": "How do I join?",
    "faq.a4":
      "Simply click the Join Now button, scan the QR Code, or use the provided WhatsApp group invitation links.",
    "faq.q5": "Can I ask the AI questions?",
    "faq.a5":
      "Yes, you can consult with the AI through the Ask AI menu for exchange insights.",

    // Footer
    "footer.tagline":
      "IDX-Intel AI & US-Intel AI · Platform for Indonesian & Global Market Intelligence",
    "footer.copy": "© 2026 Ternak Automation. All rights reserved.",

    // Connect / Join Community
    "connect.badge": "Exclusive Investor & Trader Community",
    "connect.back": "Back to Home",
    "connect.title": "Join Market Intelligence WhatsApp Community",
    "connect.subtitle": "Scan the QR code below or click the button to directly join the official Ternak Saham community and receive real-time market updates.",
    "connect.btn.join": "Join WhatsApp Group Now",
    "connect.scan_hint": "Point your phone camera to scan the QR code",
    "connect.steps.title": "How to Join:",
    "connect.steps.1": "Open your smartphone camera or any QR scanner app.",
    "connect.steps.2": "Point your camera at the QR code above, or click the green button above.",
    "connect.steps.3": "Tap 'Join Community' in WhatsApp to instantly enter the discussion group and market alerts.",

    // Macro & Commodities
    "macro.badge": "Global Energy & Metal Benchmarks",
    "macro.title": "11 Global Benchmark Commodities & Macro Markets",
    "macro.subtitle": "Interactive real-time visual charts with buyer vs seller capital momentum.",
    "macro.live_feed": "Real-Time Live Feed",
    "macro.auto_refresh": "Live Auto-Refresh Active",
    "macro.low": "L",
    "macro.high": "H",
    "commodities.Perak": "Silver",
    "commodities.Minyak Mentah WTI": "Crude Oil WTI",
    "commodities.Minyak Mentah Brent": "Brent Crude",
    "commodities.Gas Alam": "Natural Gas",
    "commodities.Batubara": "Coal",
    "commodities.Nikel": "Nickel",
    "commodities.Timah": "Tin",
    "commodities.Tembaga": "Copper",
    "commodities.Aluminium": "Aluminum",
    "commodities.Gandum": "Wheat",
    "commodities.Jagung": "Corn",
    "commodities.CPO": "Crude Palm Oil (CPO)",
    "categories.Logam Mulia": "Precious Metals",
    "categories.Energi": "Energy",
    "categories.Logam Industri": "Industrial Metals",
    "categories.Agrikultur": "Agriculture",
    "momentum.Strong Buyer Momentum": "Strong Buyer Momentum",
    "momentum.Moderate Buying Interest": "Moderate Buying Interest",
    "momentum.Consolidation Range": "Consolidation Range",
    "momentum.Minor Seller Pressure": "Minor Seller Pressure",
    "momentum.Sellers In Control": "Sellers In Control",

    // Macro News and Institutional Suite
    "macro.suite.title": "Macro News and Institutional Calendar Hub",
    "macro.suite.subtitle": "Global Economic News Monitoring, Two Plus Years Economic Calendar, and AI Expert Analysis",
    "macro.sessions.title": "Market Sessions:",
    "macro.sessions.open": "Open",
    "macro.sessions.closed": "Closed",
    "macro.top3.title": "Top Breaking Market News",
    "macro.summary.title": "AI Global Macro Executive Summary",
    "macro.summary.badge": "STRONG GLOBAL BULLISH BIAS",
    "macro.verdict.tab": "Automated AI Verdict",
    "macro.calendar.tab": "Economic Calendar",
    "macro.council.tab": "AI Expert Analysis",
    "macro.verdict.status": "Automated Status: Latest Scraped News Processed",
    "macro.verdict.consensus": "Council Voting Consensus",
    "macro.verdict.vance": "Grand Master Vance Ruling",
    "macro.verdict.guidance": "Tactical Execution Guidance",
    "macro.verdict.volatility": "Estimated Volatility Range",
    "macro.verdict.refreshBtn": "Refresh Analysis Now",
    "macro.verdict.refreshing": "Processing News...",
    "macro.calendar.filters": "Event Filters",
    "macro.calendar.timeRange": "Time Range",
    "macro.calendar.allReleases": "All Releases",
    "macro.calendar.upcoming": "Upcoming",
    "macro.calendar.today": "Today",
    "macro.calendar.thisWeek": "This Week",
    "macro.calendar.impact": "Impact Level",
    "macro.calendar.currency": "Currency",
    "macro.calendar.high": "High Impact",
    "macro.calendar.medium": "Medium Impact",
    "macro.calendar.low": "Low Impact",
    "macro.calendar.all": "All",
    "macro.calendar.prev": "Previous",
    "macro.calendar.forecast": "Forecast",
    "macro.calendar.actual": "Actual",
    "macro.council.conviction": "Conviction Rate",
    "macro.council.impactPips": "Pips Impact",
    "macro.council.thesis": "Independent Analytical Thesis",
  },
};

// Initial state from localStorage if available
const initialLang: Language =
  typeof window !== 'undefined' &&
    (localStorage.getItem('idx_lang') === 'en' || localStorage.getItem('idx_lang') === 'id')
    ? (localStorage.getItem('idx_lang') as Language)
    : 'id';

export const language = writable<Language>(initialLang);

export const t = derived(language, ($lang) => (key: string): string => {
  return translations[$lang]?.[key] || key;
});

export function toggleLanguage(): void {
  language.update((curr) => {
    const next: Language = curr === 'id' ? 'en' : 'id';
    if (typeof window !== 'undefined') {
      localStorage.setItem('idx_lang', next);
    }
    return next;
  });
}

