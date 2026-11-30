# Panduan Resmi Market Intel Terminal (IDX-Intel AI & Global Market Intel AI)

## Apa Itu Market Intel Terminal (IDX-Intel AI & Global Market Intel AI)
Market Intel Terminal adalah platform intelijen pasar modal multi-aset yang bekerja otomatis 24/7.
Sistem ini menggabungkan dua pilar utama:
1. **IDX-Intel AI (IHSG / Bursa Efek Indonesia):** Memantau pengumuman resmi BEI, aksi korporasi, pergerakan Top 200 Konglomerat (*Konglo Move*), *Backdoor Listing*, *crossing* negosiasi jumbo, serta 7 indikator makroekonomi Indonesia secara otomatis.
2. **Global Market Intel AI (GLOBAL):** Memantau pasar Wall Street (S&P 500 & NASDAQ), perdagangan saham anggota Kongres AS (STOCK Act), Emas Dunia (Spot Gold XAU/USD), Bitcoin (BTC), dan komoditas makro strategis (Minyak WTI/Brent, Gas Alam, Batubara, Nikel, Timah, Tembaga, CPO).

## Fitur Utama & Tanya Market AI
Pengguna mendapatkan tiga kapabilitas utama:
1. **Notifikasi Real-Time ke WhatsApp:** Ringkasan aksi korporasi strategis BEI, komoditas, dan sinyal makro langsung dikirim ke grup komunitas WhatsApp Ternak Saham tanpa harus membaca ratusan halaman prospektus secara manual.
2. **Dashboard Terminal Interaktif:** Tersedia halaman `/market-system?market=idx` (IHSG), `/market-system?market=us` (Global Market), `/gold-analysis` (Analisis Emas 15 Meja Pakar AI), `/stocks` (Grid Saham), dan `/news` (Berita & Kalender Ekonomi).
3. **Tanya Market AI:** Asisten AI interaktif yang dapat ditanya kapan saja mengenai fundamental emiten (ROE, DER, P/E, PBV, Moat), prospek emas/Bitcoin, maupun panduan penggunaan platform.

## Harga & Akses Gratis (Rp 0) Komunitas WhatsApp
Akses komunitas WhatsApp dan fitur intelijen pasar **Market Intel Terminal** saat ini **100% GRATIS (Rp 0 dari harga normal Rp 999.000, akses seumur hidup)**.
Bukan grup sinyal beli/jual instan: platform ini murni sistem penyaring fakta objektif dan edukasi data bursa agar investor tidak terjebak FOMO atau informasi terlambat.
Cara bergabung sangat mudah: buka halaman `/connect` atau klik tombol **Gabung Sekarang / Join Now**, lalu pindai QR Code atau klik tautan undangan grup WhatsApp resmi yang tersedia.

## Arsitektur AI Dual-Router & Keamanan Data
Backend Market Intel Terminal menggabungkan dua mesin AI terverifikasi:
1. **Hermes Agent:** Menangani audit forensik emiten IHSG (`/api/v1/idx/stocks/{ticker}/forensics`), forensik Emas XAU (`/api/v1/xau/forensics`), dan debat 15 meja pakar XAU (`/api/v1/xau/council/debate`).
2. **Bifrost Gateway (model reasoning):** Menangani kesimpulan makro bahasa awam, kurasi saham AI, penyaringan berita, dan tanya jawab cepat **Tanya Market AI** serta panduan **Landing Page Concierge**.
Seluruh harga saham, indeks, kurs Rupiah, dan komoditas bersumber langsung dari data pasar aktual tanpa data harga rekayasa (zero dummy data).

## Navigasi Cepat Halaman Platform
- **Beranda (`/`):** Pengenalan platform, daftar aset yang dipantau, perbandingan fitur, FAQ, dan panduan interaktif.
- **Market Intel Terminal (`/market-system?market=idx` atau `us`):** Analisis top-down makroekonomi, sektor BEI, kurasi saham AI, grafik interaktif multi-timeframe, dan radar komoditas.
- **Gold Analysis (`/gold-analysis`):** Arbitrase kalender ekonomi AS (PPI, CPI, NFP, FOMC), debat 15 pakar emas, dan matriks dampak lintas aset.
- **Dokumentasi API (`/docs`):** Referensi RESTful endpoint JSON & cURL bagi pengembang.
