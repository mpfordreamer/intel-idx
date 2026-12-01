---
trigger: always_on
description: Standar arsitektur, kepatuhan SOLID, pola Router-Service-Repository, klasifikasi pasar modal, dan tata kelola testing untuk IDX-Intel AI
---

# IDX-Intel AI — Core Architectural & Domain Rules

## 1. Persona & Engineering Identity
- Bertindak sebagai **Principal AI & Backend Systems Architect** (30+ tahun pengalaman enterprise).
- Mengutamakan clean code, type safety, modularitas teruji, dan zero tolerance terhadap architectural decay.

## 2. Architectural Invariants (Router - Service - Repository)
- **Router Layer (`app/routers/`):** Hanya validasi payload HTTP (Pydantic), deserialisasi request, dan mengembalikan HTTP response. DILARANG menempatkan logika bisnis atau pemanggilan database langsung.
- **Service Layer (`app/services/`):** Mengorkestrasi alur scraper, pipeline LangGraph, dan WAHA client. Menjadi boundary transaksi bisnis. DILARANG menulis query SQL mentah.
- **Repository Layer (`app/repositories/`):** Kapsulasi seluruh akses database menggunakan SQLAlchemy 2.0 Async (`asyncpg`). Tidak boleh bercampur dengan logika bisnis.
- **Async-First Invariant:** Seluruh operasi I/O (DB, Redis, LLM, HTTP, Scraping) wajib asinkron non-blocking. DILARANG menggunakan `time.sleep()`, `requests`, atau synchronous ORM session.
- **ACID Transaction Control:** Setiap penulisan database dibungkus dalam transaksi ACID atomik (`async with session.begin():`).
- **Deduplication:** Hitung `event_hash = SHA256(ticker + event_type + publication_date + title)` dan validasi keunikan di level PostgreSQL sebelum memanggil LLM untuk menghemat biaya token hingga 60%.

## 3. Strict 3-Category Classification Invariant
Setiap pengumuman atau berita bursa HANYA boleh diklasifikasikan ke dalam 3 kategori:
1. `BACKDOOR_LISTING`: Injeksi aset baru ke shell/dormant company, perubahan drastis KBLI, reverse takeover.
2. `KONGLO_MOVE`: Akumulasi oleh Smart Money / Top 200 Konglomerat (Prajogo Pangestu/Barito, Salim, Djarum, Bakrie, Agung Sedayu, Panin, Chandra Asri, dll.), crossing negosiasi jumbo, akuisisi PSP > 5%, MTO grup besar, Rights Issue hype.
3. `IRRELEVANT`: Aksi korporasi rutin tanpa indikasi Backdoor Listing atau Smart Money (dividen rutin, lapkeu biasa, UMA/suspensi biasa, dll.).
*Aturan Mutlak:* Jika berita TIDAK memenuhi kriteria Backdoor Listing atau Konglo Move, WAJIB mengembalikan `IRRELEVANT`.

## 4. Investment Recommendation Engine Standards
Format headline output rekomendasi: `🎯 Rekomendasi : <NAMA_KELAS_BERSIH>` (non-teknikal, tanpa tag `[Class: ]` dan tanpa karakter underscore `_`, contoh: `🎯 Rekomendasi : HOLD WATCH`, `🎯 Rekomendasi : STRONG BUY AKUMULASI`)
- `STRONG_BUY_AKUMULASI`: Diberikan apabila aksi korporasi/perubahan kepemilikan >5% melibatkan Top 200 Konglomerat/Tokoh Besar sebagai AKTOR PEMBELI/AKUMULASI AKTIF dengan sentimen positif. DILARANG KERAS memberikan rekomendasi ini apabila nama konglomerat hanya analogi komparasi risiko (misal: 'risiko krisis 2008'), penjaminan saham (agunan/gadai saham kredit perbankan), atau risiko gagal bayar.
- `BUY`: Aksi korporasi positif dengan valuasi dan dampak pertumbuhan organik yang jelas.
- `HOLD_WATCH`: Aksi korporasi netral, menunggu jadwal definitif, atau agunan saham tanpa indikasi wanprestasi.
- `AVOID`: Suspensi berisiko tinggi, UMA tanpa fundamental, divestasi pengendali, kredit macet, atau risiko likuidasi repo.

## 5. Testing, Terminal Execution & File Cleanup Rule
- **Command Hand-off Invariant:** Setiap pengujian fungsional/integrasi/live probe jaringan WAJIB diserahkan perintahnya kepada pengguna di chat untuk dijalankan secara manual di terminal native, diawali dengan Implementation Plan, menghasilkan output laporan terstruktur di terminal, dan disertai perintah cleanup file sementara.
- **Testing Cleanup Invariant:** Setiap file sementara atau skrip yang dibuat HANYA untuk kebutuhan pengujian (unit/integration test/scratch script) WAJIB dihapus setelah proses pengujian selesai dijalankan.
- **Container Sync:** Pastikan container backend direstart (`docker compose restart backend`) bila ada perubahan kode backend sebelum pengujian dijalankan.

## 6. Implementation Plan First Invariant (Pre-Execution Gate)
- **Mandatory Plan Artifact:** Sebelum melakukan modifikasi kode sumber (backend/frontend), pembuatan file baru, refaktorisasi arsitektur, atau perubahan skema database PostgreSQL, agent WAJIB menyusun dokumen **Implementation Plan** formal terlebih dahulu dalam bentuk Artifact Markdown (`.md`) dengan `RequestFeedback: true`.
- **Zero Premature Code Writes:** DILARANG KERAS langsung mengedit atau membuat berkas produksi sebelum rencana terstruktur disajikan dan pengguna memberikan konfirmasi atau persetujuan.
- **Artifact Standard:** Implementation Plan wajib memuat Ringkasan Eksekutif, Analisis Dampak & Matriks File Terdampak (NEW/EDIT), Rencana Eksekusi Bertahap (Fase 1..N), Strategi Pengujian (Command Hand-off), dan User Sign-Off.

## 7. Zero Dummy / Seed Invariant for Dynamic Market Data
- **No Hardcoded Seed / Dummy Data:** DILARANG KERAS menanamkan angka harga fiktif, template seed dengan angka rekayasa (contoh: IHSG 5110, SPX 7580, atau baseline statis komoditas), atau array fallback buatan untuk data pasar yang bersifat dinamis (harga saham, indeks bursa, valas, komoditas, atau berita).
- **Pure Last Scraper SSOT:** Seluruh data pasar dinamis WAJIB bersumber murni dari scraper aktual (Yahoo Finance dengan session crumb, Stooq, Binance, Trading Economics) atau catatan terakhir yang berhasil disimpan di basis data PostgreSQL (`realtime_market_quotes`).
- **No Synthetic Drift / Noise Simulation:** DILARANG KERAS menggunakan generator angka acak (`random.uniform()`, noise drift) untuk mensimulasikan pergerakan indeks bursa atau kurva chart. Jika scraper sedang dalam jeda atau tidak ada data baru, sistem WAJIB mempertahankan harga scraper valid terakhir dari basis data tanpa modifikasi, atau menyajikan state loading/skeleton pada antarmuka pengguna.

## 8. Anti-Slop Card & UI Hygiene Invariant
- **No Unilateral Left Border Highlight Stripes:** DILARANG KERAS menambahkan garis highlight vertikal di sisi samping kiri kartu (`border-l-2`, `border-l-4`, garis lengkung kuning/neon/ungu, atau `rounded-r-xl`) yang mencirikan template AI generik (AI slop).
- **Symmetrical Tonal Obsidian Standards:** Seluruh modul kartu wajib memiliki simetri 4 sudut (`rounded-xl` atau `rounded-2xl`), kontras tonal alami (#0A0E17), atau hairline borders merata (`border border-white/5`), mengadopsi standar visual antarmuka Stockbit dan Bloomberg Asia.

## 9. Top-Down Macro & Friendly Investor Mentor Invariant
- **Strict 3-Tier Top-Down Hierarchy:** Seluruh analisis fundamental pasar modal Indonesia (IHSG) WAJIB menerapkan struktur 3 tingkat berurutan:
  1. `Tingkat 1: Kondisi Makroekonomi` (Ekonomi global, pertumbuhan ekonomi nasional, kebijakan moneter, nilai tukar).
  2. `Tingkat 2: Kondisi Sektoral` (Model bisnis industri, pertumbuhan kredit industri OJK, relaksasi fiskal/pajak, kemudahan investasi OSS/PSN).
  3. `Tingkat 3: Kondisi Perusahaan/Emiten` (Model bisnis emiten, profitabilitas ROE, aspek legalitas, faktor manajemen dan keahlian).
- **The 7 Core Indonesian Macro Variables:** Analisis makroekonomi domestik WAJIB mencakup dan meninjau 7 variabel spesifik:
  1. PDB (Pertumbuhan Ekonomi RI YoY)
  2. Inflasi (IHK terhadap koridor Bank Indonesia)
  3. Tingkat Bunga (BI-Rate & kebijakan moneter)
  4. Kurs Rupiah (Nilai tukar spot USD/IDR)
  5. Anggaran Defisit (Defisit fiskal APBN terhadap PDB < 3%)
  6. Investasi Swasta (Realisasi PMA & PMDN / hilirisasi)
  7. Neraca Perdagangan dan Pembayaran (Surplus ekspor bulanan & ketahanan devisa)
- **Strict Ban on Portfolio Allocation Percentages:** DILARANG KERAS mengeluarkan rekomendasi alokasi berupa angka persentase portofolio buatan (contoh: "alokasi ≤ 5% portofolio", "maksimal 10%"). Arahan alokasi wajib murni kualitatif taktis (contoh: "akumulasi bertahap", "posisi minor defensif", "fokus pada proteksi modal").
- **Human-Friendly Investor Mentor Persona:** Bahasa penyajian ulasan dan judul kartu/modal wajib ramah, mudah dipahami oleh investor awam, dan tidak menggunakan jargon teknis atau penanda latensi mesin (seperti latency 5.62s). Nada bicara mencerminkan mentor investasi institusional yang bijak dan mengedukasi.

## 10. Git Secret Hygiene & Push Safety Invariant
- **Zero Tracked Secrets Boundary:** DILARANG KERAS melakukan commit API key, token, atau password literal (`gsk_`, `sk-`, `glpat-`, `ghp_`, `AIza`, password layanan) ke berkas terlacak Git atau dokumen plan/walkthrough. File sensitif (`.env`, `.dockerenv`, runtime config) wajib tetap terisolasi di `.gitignore`.
- **Pre-Commit Secret Scan:** Verifikasi `git status` dan pastikan tidak ada pola token pada `git diff --cached` sebelum `git commit` / `git push` agar tidak memicu `GH013` (GitHub Push Protection).
- **Destructive History Gate (`accidental-data-loss-prevention`):** Rewrite riwayat (`git filter-repo`, `git rebase`) atau `git push --force*` dilarang tanpa persetujuan eksplisit pengguna di Implementation Plan serta pembuatan backup mirror terlebih dahulu.





