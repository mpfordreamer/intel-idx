---
marp: true
theme: gaia
_class: lead
paginate: true
backgroundColor: #0b1120
color: #e2e8f0
style: |
  section {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    padding: 34px 44px;
    background-color: #0b1120;
    color: #e2e8f0;
    font-size: 1.12rem;
    line-height: 1.48;
  }
  h1 {
    color: #38bdf8;
    font-size: 1.85rem;
    margin-bottom: 0.25em;
  }
  h2 {
    color: #38bdf8;
    font-size: 1.45rem;
    border-bottom: 2px solid #1e293b;
    padding-bottom: 6px;
    margin-bottom: 0.45em;
  }
  h3 {
    color: #34d399;
    font-size: 1.15rem;
    margin-top: 0.35em;
    margin-bottom: 0.2em;
  }
  strong {
    color: #fbbf24;
  }
  table {
    font-size: 0.78rem;
    width: 100%;
    margin-top: 8px;
  }
  th {
    background-color: #1e293b;
    color: #38bdf8;
    padding: 7px 8px;
  }
  td {
    border-color: #334155;
    padding: 5px 8px;
  }
  .card-container {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 14px;
    margin-top: 8px;
  }
  .card-container-4 {
    display: grid;
    grid-template-columns: 1fr 1fr 1fr 1fr;
    gap: 10px;
    margin-top: 8px;
  }
  .card-container-3 {
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    gap: 12px;
    margin-top: 8px;
  }
  .card {
    background: #131c31;
    border: 1px solid #1e293b;
    border-radius: 8px;
    padding: 10px 12px;
  }
  .card-header {
    font-weight: 700;
    color: #38bdf8;
    margin-bottom: 4px;
    font-size: 0.9rem;
  }
  .badge {
    display: inline-block;
    padding: 2px 7px;
    border-radius: 4px;
    font-size: 0.7rem;
    font-weight: 600;
    margin-right: 4px;
  }
  .badge-blue { background: #0c4a6e; color: #38bdf8; border: 1px solid #0284c7; }
  .badge-green { background: #064e3b; color: #34d399; border: 1px solid #059669; }
  .badge-gold { background: #78350f; color: #fbbf24; border: 1px solid #d97706; }
  .badge-purple { background: #4c1d95; color: #c084fc; border: 1px solid #7c3aed; }
  .badge-orange { background: #7c2d12; color: #fb923c; border: 1px solid #ea580c; }
  footer {
    font-size: 0.7rem;
    color: #64748b;
  }
header: "Ternak AI — Autonomous Multi-Asset Intelligence Engine"
footer: "Ternak AI | Invest-Automation Multi-Asset System Flow"
---

# 🚀 Ternak AI — Invest Automation
### Asisten Cerdas Pemantau Multi-Aset 24/7 (Saham, Emas & Kripto)

Platform intelijen otonom yang memantau 4 pilar aset finansial dunia secara simultan: menyaring rumor bursa, menganalisis kesehatan keuangan & likuiditas makro dengan matematika pasti, dan mengantarkan sinyal investasi terukur langsung ke **WhatsApp**, **Web Dashboard**, dan **Chatbot Interaktif**.

<div class="card-container-4">
  <div class="card">
    <div class="card-header">🇮🇩 Saham Indonesia</div>
    <span class="badge badge-blue">IHSG</span> <span class="badge badge-gold">Top 200 Konglo</span>
    <p style="font-size: 0.72rem; margin-top: 4px; color: #cbd5e1;">Aksi korporasi Salim, Prajogo Pangestu, Djarum, Bakrie, dan 11 sektor IDX.</p>
  </div>
  <div class="card">
    <div class="card-header">🇺🇸 Wall Street (US)</div>
    <span class="badge badge-purple">S&P 500</span> <span class="badge badge-blue">AI Semis</span>
    <p style="font-size: 0.72rem; margin-top: 4px; color: #cbd5e1;">Multiples P/E, PEG ratio, Free Cash Flow yield, dan pelacakan ETF benchmark.</p>
  </div>
  <div class="card">
    <div class="card-header">🪙 Emas (XAU/USD)</div>
    <span class="badge badge-gold">Safe Haven</span> <span class="badge badge-green">TIPS Yield</span>
    <p style="font-size: 0.72rem; margin-top: 4px; color: #cbd5e1;">Yield riil obligasi AS, cadangan emas Bank Sentral dunia, dan batas biaya AISC.</p>
  </div>
  <div class="card">
    <div class="card-header">⚡ Bitcoin (BTC/USD)</div>
    <span class="badge badge-orange">Halving Clock</span> <span class="badge badge-blue">Spot ETF</span>
    <p style="font-size: 0.72rem; margin-top: 4px; color: #cbd5e1;">Siklus 4 fase Halving, arus masuk dana institusi Wall Street, dan likuiditas M2.</p>
  </div>
</div>

<div style="margin-top: 8px;">
  <span class="badge badge-blue">Python 3.11+</span> <span class="badge badge-blue">FastAPI</span> <span class="badge badge-purple">LangGraph StateGraph</span> <span class="badge badge-green">PostgreSQL ACID</span> <span class="badge badge-gold">Redis Caching</span> <span class="badge badge-green">WAHA Client</span>
</div>

<!-- _notes_
Selamat datang di presentasi Ternak AI - Invest Automation.
Hari ini kami akan memaparkan bagaimana sistem ini bekerja memantau 4 pilar aset utama: Saham Indonesia, Saham Wall Street, Emas Dunia (XAU/USD), dan Bitcoin (BTC).
Ternak AI dirancang bukan hanya sebagai bot saham, melainkan asisten intelijen multi-aset berstandar institusi yang bekerja 24 jam sehari, membantu investor mengambil keputusan berbasis data nyata dan matematika pasti.
-->

---

## ⚙️ Slide 2: Fondasi & Kebutuhan Teknis (Technical Invariants)

Untuk memastikan sistem memantau saham, emas, dan Bitcoin tanpa henti dan **bebas dari salah tebak (zero hallucination)**, arsitektur dibangun di atas 6 standar teknis ketat:

| Komponen Kebutuhan | Spesifikasi Teknis (Technical Invariants) | Manfaat bagi Pengguna |
| :--- | :--- | :--- |
| **Async-First I/O** | 100% asinkron non-blocking (`httpx`, `asyncpg`, `asyncio.gather`). Tanpa `time.sleep()`. | Sistem memproses kuotasi live emas, BTC, dan berita emiten dalam hitungan detik. |
| **Penyaring Cerdas (SHA-256)** | Fingerprint unik `SHA256(ticker + event + date + title)` dicek di PostgreSQL sebelum panggil AI. | Menghemat biaya token LLM hingga **60%**, bebas dari notifikasi kembar/spam. |
| **Integritas Data (ACID)** | Transaksi database atomik bergaransi penuh (`async with session.begin():`). | Riwayat aksi korporasi dan pencatatan sinyal 100% konsisten tanpa korupsi data. |
| **Matematika Pasti (Zero Bias)** | Rumus baku: Piotroski F-Score & Altman Z (Saham), TIPS & AISC (Emas), Halving & MVRV (BTC). | Keputusan berakar pada metrik finansial riil, bukan tebakan atau halusinasi AI. |
| **Arsitektur Dua Format** | Satu komputasi otomatis menghasilkan **Pydantic JSON** (`ui_hints`) & **Clean Text WhatsApp**. | Data siap seketika untuk tampilan grafik Web Dashboard maupun pesan teks ponsel. |
| **Multi-Kanal Terisolasi** | Pemisahan jalur broadcast lokal (`BROADCAST_CHAT_ID`) vs global/makro/kripto (`SP500`). | Informasi tersalurkan rapi dan terarah sesuai portofolio masing-masing investor. |

<!-- _notes_
Slide kedua merangkum fondasi teknis yang menjadi tulang punggung Ternak AI.
Ada 6 pilar teknis: operasi asinkron non-blocking agar super cepat, sidik jari SHA-256 untuk memotong biaya AI dan mencegah berita ganda, database ACID agar data transaksi selalu konsisten, serta rumus matematika pasti untuk seluruh kelas aset: saham dengan Piotroski/Altman Z, emas dengan yield riil TIPS, dan Bitcoin dengan jam siklus halving.
-->

---

## 📡 Slide 3: Langkah 1 — Radar 8 Pintu Masuk Data (Cakupan Multi-Aset)

Sistem bekerja layaknya ratusan analis pasar yang membaca pergerakan pasar global 24 jam sehari melalui **8 Sumber Data Resmi & Terpercaya**:

<div class="card-container">
  <div class="card">
    <div class="card-header">🏛️ 1. Bursa Efek Indonesia (IDX / BEI)</div>
    <p style="font-size: 0.76rem; color: #cbd5e1; margin: 0;">Pengumuman resmi keterbukaan informasi, prospektus aksi korporasi, dan laporan kepemilikan PSP >5%.</p>
  </div>
  <div class="card">
    <div class="card-header">📈 2. TradingView Real-Time Data</div>
    <p style="font-size: 0.76rem; color: #cbd5e1; margin: 0;">Kuotasi live dan breaking headlines internasional untuk <strong>Emas (XAU/USD)</strong>, <strong>Bitcoin (BTC/USD)</strong>, dan minyak dunia.</p>
  </div>
  <div class="card">
    <div class="card-header">🌐 3. Yahoo Finance Global Engine</div>
    <p style="font-size: 0.76rem; color: #cbd5e1; margin: 0;">Feed bursa Wall Street, S&P 500, Spot ETF Bitcoin (<strong>$IBIT, $FBTC</strong>), dan ETF Emas fisik (<strong>$GLD, $IAU</strong>).</p>
  </div>
  <div class="card">
    <div class="card-header">🌍 4. TradingEconomics & Komoditas Dunia</div>
    <p style="font-size: 0.76rem; color: #cbd5e1; margin: 0;">Data 12 komoditas fisik (batubara Newcastle, CPO, nikel), yield obligasi riil US TIPS 10Y, dan indeks dolar DXY.</p>
  </div>
  <div class="card">
    <div class="card-header">📰 5. CNBC Indonesia Market RSS</div>
    <p style="font-size: 0.76rem; color: #cbd5e1; margin: 0;">Breaking news pasar domestik, pergerakan konglomerat lokal, dan kebijakan suku bunga Bank Indonesia.</p>
  </div>
  <div class="card">
    <div class="card-header">📊 6. IDN Financials, Kontan & IPOTNews</div>
    <p style="font-size: 0.76rem; color: #cbd5e1; margin: 0;">Tabel kuantitatif pemegang saham pengendali, riset pasar IndoPremier, jadwal RUPS, dan berita industri.</p>
  </div>
</div>

<div style="text-align: center; margin-top: 8px; font-size: 0.8rem; color: #34d399;">
  ⚡ <em>Seluruh data diserap secara paralel tanpa hambatan (non-blocking), siap disortir ke tahap berikutnya.</em>
</div>

<!-- _notes_
Langkah pertama dalam sistem adalah Radar Penyerapan Data 24 Jam.
Investor sering kesulitan karena data saham lokal, bursa AS, emas, dan kripto terpisah di berbagai platform.
Di sini, mesin kami secara serentak mengawasi 8 sumber data resmi: mulai dari rilis keterbukaan IDX, TradingView untuk harga live Emas XAU dan Bitcoin, Yahoo Finance untuk ETF institusi seperti BlackRock IBIT dan GLD, hingga TradingEconomics untuk yield obligasi riil dan komoditas energi.
-->

---

## 🛡️ Slide 4: Langkah 2 — Saringan Anti-Spam & Katalis Riil (Noise Filter)

Di pasar finansial, 80% berita harian hanyalah kebisingan (*noise*). Sistem bertindak sebagai **"satpam pintar"** yang menyaring berita sampah dan mengunci katalis berbobot tinggi:

<div class="card-container-3">
  <div class="card" style="border-top: 3px solid #38bdf8;">
    <div class="card-header">🇮🇩 Saham Indonesia & US</div>
    <ul style="font-size: 0.72rem; color: #cbd5e1; padding-left: 14px; margin: 0;">
      <li><strong style="color: #f87171;">Buang:</strong> Berita seremonial, pergantian alamat, dan rumor tak berdasar.</li>
      <li><strong style="color: #34d399;">Kunci:</strong> Crossing triliunan rupiah konglomerat besar (Salim, Barito, Bakrie), suntikan aset baru, dan akuisisi PSP >5%.</li>
    </ul>
  </div>

  <div class="card" style="border-top: 3px solid #fbbf24;">
    <div class="card-header">🪙 Emas Dunia (XAU/USD)</div>
    <ul style="font-size: 0.72rem; color: #cbd5e1; padding-left: 14px; margin: 0;">
      <li><strong style="color: #f87171;">Buang:</strong> Fluktuasi mikro harian tanpa perubahan arah fundamental.</li>
      <li><strong style="color: #34d399;">Kunci:</strong> Borongan cadangan emas fisik oleh Bank Sentral (PBoC, BI), pergeseran suku bunga The Fed, dan lonjakan risiko geopolitik.</li>
    </ul>
  </div>

  <div class="card" style="border-top: 3px solid #fb923c;">
    <div class="card-header">⚡ Bitcoin (BTC/USD)</div>
    <ul style="font-size: 0.72rem; color: #cbd5e1; padding-left: 14px; margin: 0;">
      <li><strong style="color: #f87171;">Buang:</strong> Hype media sosial, koin meme spekulatif, dan kepanikan sesaat.</li>
      <li><strong style="color: #34d399;">Kunci:</strong> Arus masuk bersih Spot ETF Wall Street ($IBIT, $FBTC), titik belok siklus Halving, dan ekspansi likuiditas M2 global.</li>
    </ul>
  </div>
</div>

<div class="card" style="margin-top: 10px; border-left: 4px solid #38bdf8; padding: 7px 12px;">
  <span style="font-size: 0.78rem; color: #cbd5e1;">
    🔍 <strong>Sidik Jari Digital (SHA-256):</strong> Jika 5 portal berita mengabarkan isu yang sama, sistem hanya membaca 1 kali. Ponsel Anda tidak akan pernah dibanjiri pesan duplikat.
  </span>
</div>

<!-- _notes_
Masuk ke langkah kedua: Saringan Anti-Spam dan Deteksi Katalis Riil.
Banyak investor terjebak membeli saham karena rumor atau panik menjual Bitcoin karena isu di media sosial.
Sistem kami memilah dengan tegas: untuk saham hanya meloloskan transaksi triliunan konglomerat, untuk emas hanya meloloskan borongan bank sentral dan suku bunga riil, dan untuk Bitcoin hanya mengunci akumulasi ETF institusi dan siklus halving.
Sidik jari SHA-256 memastikan berita yang sama tidak berulang.
-->

---

## 🏭 Slide 5: Langkah 3 — Pabrik Analisis AI Multi-Aset (5 Meja Kerja)

Data penting yang lolos saringan diproses layaknya **pabrik perakitan cerdas (*assembly line*) melalui 5 meja kerja analis spesialis**:

```text
[Meja 1: Penyortir] ➔ [Meja 2: Pencatat Angka] ➔ [Meja 3: Penilai Neraca/Makro] ➔ [Meja 4: Rekomendasi] ➔ [Meja 5: Perangkum]
```

<div class="card-container" style="margin-top: 8px;">
  <div class="card">
    <div class="card-header">1️⃣ Meja Penyortir Kategori</div>
    <p style="font-size: 0.75rem; color: #cbd5e1; margin: 0;">Mengelompokkan jenis peristiwa: <em>Konglo Move</em>, <em>Backdoor Listing</em>, <em>Gold Macro Catalyst</em>, atau <em>Bitcoin Halving Impulse</em>.</p>
  </div>
  <div class="card">
    <div class="card-header">2️⃣ Meja Pencatat Fakta & Angka</div>
    <p style="font-size: 0.75rem; color: #cbd5e1; margin: 0;">Mengunci angka riil: Berapa triliun rupiah nilai akuisisi? Berapa juta dolar inflow ETF Bitcoin? Di level berapa yield riil obligasi TIPS?</p>
  </div>
  <div class="card">
    <div class="card-header">3️⃣ Meja Penilai Neraca & Likuiditas</div>
    <p style="font-size: 0.75rem; color: #cbd5e1; margin: 0;">Mengukur dampak ke kas operasional emiten (saham) atau pengaruh pasokan likuiditas global M2 terhadap daya dorong Emas dan Bitcoin.</p>
  </div>
  <div class="card">
    <div class="card-header">4️⃣ Meja Pemberi Rekomendasi</div>
    <p style="font-size: 0.75rem; color: #cbd5e1; margin: 0;">Menentukan stance resmi: <strong>STRONG BUY AKUMULASI</strong>, <strong>BUY</strong>, <strong>HOLD WATCH</strong>, atau <strong>AVOID</strong>.</p>
  </div>
</div>

<div class="card" style="margin-top: 8px; padding: 7px 12px;">
  <div class="card-header" style="font-size: 0.82rem;">5️⃣ Meja Perangkum Narasi:</div>
  <span style="font-size: 0.74rem; color: #cbd5e1;">Menyusun penjelasan bahasa Indonesia yang elegan, target horizon waktu investasi (1–14 hari vs 6–12 bulan), serta titik pembatalan analisis (*invalidation trigger*).</span>
</div>

<!-- _notes_
Langkah ketiga adalah Pabrik Analisis AI.
Di sini kami tidak mengandalkan satu prompt AI tunggal yang rawan bias, melainkan membaginya ke dalam 5 meja kerja spesialis layaknya jalur perakitan institusi.
Mulai dari memilah kategori aset, mencatat angka fakta di lapangan, menilai dampak neraca dan likuiditas global, menetapkan sikap rekomendasi yang tegas, hingga merangkumnya menjadi bahasa yang mudah dicerna dan siap aksi.
-->

---

## 🧮 Slide 6: Langkah 4 — Kalkulator Matematika Pasti (Saham vs Emas vs Bitcoin)

Agar keputusan investasi bebas dari angan-angan atau tebak-tebakan, sistem melengkapi kecerdasan AI dengan **3 Kalkulator Kuantitatif Baku**:

<div class="card-container-3">
  <div class="card" style="border-top: 3px solid #38bdf8;">
    <div class="card-header">🇮🇩 & 🇺🇸 Kalkulator Saham</div>
    <ul style="font-size: 0.71rem; color: #cbd5e1; padding-left: 14px; margin: 0;">
      <li><strong>Piotroski F-Score (0–9):</strong> Mengukur kesehatan laba, margin kas, dan utang emiten.</li>
      <li><strong>Altman Z''-Score:</strong> Menguji potensi kebangkrutan (Safe Zone vs Distress Zone).</li>
      <li><strong>Graham Fair Value & MOS %:</strong> Menghitung diskon harga wajar saham riil.</li>
    </ul>
  </div>

  <div class="card" style="border-top: 3px solid #fbbf24;">
    <div class="card-header">🪙 Kalkulator Emas (XAU/USD)</div>
    <ul style="font-size: 0.71rem; color: #cbd5e1; padding-left: 14px; margin: 0;">
      <li><strong>Yield Riil US TIPS 10Y:</strong> Tolok ukur biaya peluang (yield turun = daya dorong emas menguat).</li>
      <li><strong>Cadangan Bank Sentral:</strong> Akumulasi emas fisik global per kuartal.</li>
      <li><strong>Batas Biaya Tambang (AISC Floor):</strong> Biaya produksi penambang ($1,350–$1,450/oz) sebagai jangkar dasar harga.</li>
    </ul>
  </div>

  <div class="card" style="border-top: 3px solid #fb923c;">
    <div class="card-header">⚡ Kalkulator Bitcoin (BTC)</div>
    <ul style="font-size: 0.71rem; color: #cbd5e1; padding-left: 14px; margin: 0;">
      <li><strong>Jam Siklus 4 Fase Halving:</strong>
        <span style="font-size: 0.67rem; display: block; color: #94a3b8;">1. Akumulasi Murah Pasca-Halving<br>2. Lonjakan Bull Run<br>3. Puncak Ambil Untung<br>4. Koreksi & Reset</span>
      </li>
      <li><strong>Arus Masuk Bersih ETF (7 Hari):</strong> Mengukur volume beli institusi Wall Street.</li>
      <li><strong>MVRV Z-Score:</strong> Mengukur status harga wajar vs terlalu panas (overheated).</li>
    </ul>
  </div>
</div>

<div style="background: #1e293b; border-radius: 6px; padding: 6px 14px; margin-top: 8px; font-size: 0.76rem; color: #38bdf8;">
  🛡️ <strong>Memori Rekam Jejak Historis:</strong> Sistem selalu memeriksa 5 catatan peristiwa sebelumnya di database. Jika emiten pernah gagal bayar atau Bitcoin berada di fase distribusi puncak, rekomendasi otomatis diturunkan menjadi waspada!
</div>

<!-- _notes_
Di langkah keempat, sistem menghitung kesehatan finansial dan valuasi menggunakan matematika pasti.
Untuk saham lokal dan Wall Street, kami menghitung skor Piotroski, deteksi kebangkrutan Altman Z, dan Margin of Safety Graham.
Untuk Emas XAU, kami memantau suku bunga riil TIPS, pembelian bank sentral, dan biaya dasar penambangan.
Untuk Bitcoin, kami menggunakan 4 Fase Siklus Halving yang mudah dipahami, arus dana Spot ETF institusi, serta rasio MVRV.
Semuanya berbasis angka dan rumus pasti, bukan tebakan.
-->

---

## 🎨 Slide 7: Langkah 5 — Kemasan Dua Bentuk (Layar Dashboard & Pesan Singkat)

Satu kali proses analisis langsung dikemas menjadi **dua format serentak** untuk memenuhi kebutuhan tampilan visual maupun pesan instan:

<div class="card-container">
  <div class="card" style="border: 1px solid #38bdf8;">
    <div class="card-header" style="color: #38bdf8;">💻 Bentuk 1: Data Visual untuk Web Dashboard</div>
    <p style="font-size: 0.76rem; color: #cbd5e1; margin-bottom: 4px;">Data terstruktur JSON lengkap dengan parameter antarmuka (<em>UI Hints</em>):</p>
    <ul style="font-size: 0.73rem; color: #cbd5e1; padding-left: 16px; margin: 0;">
      <li><strong>Meteran Angka (Gauge Score 0–100):</strong> Skor keyakinan instan (Saham, Emas, BTC).</li>
      <li><strong>Lampu Warna Visual:</strong> Hijau = Aman/Murah, Kuning = Pantau, Merah = Bahaya/Puncak.</li>
      <li><strong>Lencana Status Pintar:</strong>
        <span class="badge badge-green">MOS 35% UNDERVALUED</span> <span class="badge badge-gold">SAFE HAVEN DEMAND</span> <span class="badge badge-orange">BULL RUN PHASE</span>
      </li>
    </ul>
  </div>

  <div class="card" style="border: 1px solid #34d399;">
    <div class="card-header" style="color: #34d399;">📱 Bentuk 2: Teks Bersih untuk Pesan Siap Baca</div>
    <p style="font-size: 0.76rem; color: #cbd5e1; margin-bottom: 4px;">Narasi bahasa Indonesia yang elegan dan nyaman dibaca di smartphone:</p>
    <ul style="font-size: 0.73rem; color: #cbd5e1; padding-left: 16px; margin: 0;">
      <li><strong>Headline Baku:</strong> <code>🎯 Rekomendasi : STRONG BUY AKUMULASI</code></li>
      <li><strong>Ulasan 2 Paragraf:</strong> Logika aksi konglomerat, dinamika emas, atau fase Bitcoin.</li>
      <li><strong>Panduan Waktu:</strong> Jangka pendek (1–14 hari) vs jangka panjang (6–12 bulan).</li>
      <li><strong>Titik Pembatalan:</strong> Level harga atau kondisi yang menggugurkan skenario.</li>
    </ul>
  </div>
</div>

<div style="text-align: center; margin-top: 8px; font-size: 0.78rem; color: #94a3b8;">
  ✨ <em>Satu engine cerdas, langsung mengisi grafik interaktif dashboard dan menyapa pengguna di WhatsApp.</em>
</div>

<!-- _notes_
Langkah kelima adalah Pengemasan Dua Bentuk.
Investor membutuhkan format yang fleksibel: kadang mereka ingin melihat grafik interaktif dan meteran warna di layar dashboard, kadang mereka butuh membaca notifikasi ringkas di ponsel saat bepergian.
Sistem kami memproduksi keduanya sekaligus dalam satu kali komputasi:
Format pertama adalah data visual lengkap dengan Gauge Score dan badge warna untuk Web Dashboard.
Format kedua adalah narasi teks bersih yang nyaman dibaca di WhatsApp.
-->

---

## 📲 Slide 8: Langkah 6 — Pengiriman Multi-Kanal (WhatsApp, Web & Chatbot)

Pada langkah terakhir, hasil intelijen multi-aset disajikan secara fleksibel melalui **3 Kanal Akses Utama**:

<div class="card-container-3">
  <div class="card" style="border-top: 4px solid #10b981;">
    <div class="card-header">1. 📲 WhatsApp Alerts</div>
    <p style="font-size: 0.73rem; color: #cbd5e1;">Pesan otomatis dengan pemisahan saluran sesuai minat investor:</p>
    <ul style="font-size: 0.7rem; color: #cbd5e1; padding-left: 14px; margin: 0;">
      <li><strong>Grup Saham Domestik:</strong> Aksi konglo & keterbukaan IDX.</li>
      <li><strong>Grup Global & Kripto:</strong> Wall Street, Emas XAU, dan Bitcoin.</li>
    </ul>
  </div>

  <div class="card" style="border-top: 4px solid #38bdf8;">
    <div class="card-header">2. 🌐 Web Dashboard</div>
    <p style="font-size: 0.73rem; color: #cbd5e1;">Pusat kontrol visual untuk memantau pasar multi-aset:</p>
    <ul style="font-size: 0.7rem; color: #cbd5e1; padding-left: 14px; margin: 0;">
      <li>Radar peringkat sektor terkuat hari ini.</li>
      <li>Jam siklus 4 fase Halving Bitcoin.</li>
      <li>Heatmap komoditas global & valuasi emas.</li>
    </ul>
  </div>

  <div class="card" style="border-top: 4px solid #f59e0b;">
    <div class="card-header">3. 🤖 Chatbot Interaktif</div>
    <p style="font-size: 0.73rem; color: #cbd5e1;">Asisten tanya jawab 2 arah via ruang chat:</p>
    <ul style="font-size: 0.7rem; color: #cbd5e1; padding-left: 14px; margin: 0;">
      <li><code>/cek BBCA</code> ➔ Rapor emiten & Piotroski.</li>
      <li><code>/cek XAU</code> ➔ Analisis emas & yield riil.</li>
      <li><code>/cek BTC</code> ➔ Jam siklus halving & ETF inflow.</li>
      <li><code>/macro</code> ➔ Ringkasan pasar komoditas dunia.</li>
    </ul>
  </div>
</div>

<br>

<div style="text-align: center; background: #131c31; border: 1px solid #1e293b; border-radius: 8px; padding: 8px 16px;">
  <span style="font-size: 0.92rem; font-weight: 700; color: #38bdf8;">Ternak AI — Mengubah Ketidakpastian Pasar Multi-Aset Menjadi Keputusan Terukur</span>
  <div style="font-size: 0.74rem; color: #94a3b8; margin-top: 2px;">Saham Indonesia • Wall Street • Emas Dunia • Bitcoin | Otonom 24/7</div>
</div>

<!-- _notes_
Slide terakhir merangkum pengiriman ke tangan pengguna melalui 3 kanal:
Pertama, WhatsApp Alerts otomatis dengan pemisahan grup domestik vs global/kripto agar pesan tidak campur aduk.
Kedua, Web Dashboard interaktif lengkap dengan jam siklus halving Bitcoin dan peta komoditas.
Ketiga, Chatbot Interaktif di mana pengguna bisa mengetik perintah langsung seperti '/cek BBCA', '/cek XAU', atau '/cek BTC' untuk mendapatkan laporan dalam 3 detik.
Inilah Ternak AI: platform intelijen multi-aset lengkap, akurat, dan siap pakai.
Terima kasih!
-->
