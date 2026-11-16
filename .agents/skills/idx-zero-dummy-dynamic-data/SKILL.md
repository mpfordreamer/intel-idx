---
name: idx-zero-dummy-dynamic-data
description: Standar mutlak zero dummy/mock/seed data untuk seluruh data dinamis dan real-time (harga saham, indeks bursa, valas, komoditas, berita). AI agent dilarang keras menanamkan data statis, seed tiruan, atau simulasi drift buatan saat mengembangkan atau memodifikasi sistem IDX-Intel AI.
---

# 🚫 Standar Mutlak Zero Dummy & Seed Data untuk Data Dinamis IDX-Intel AI

Dokumen skill ini adalah pedoman mutlak arsitektur dan rekayasa perangkat lunak untuk seluruh AI Agent saat mengembangkan, memodifikasi, menguji, atau memelihara sistem IDX-Intel AI.

---

## 1. Prinsip Dasar: Dynamic Data Must Be Authentically Sourced

Data dinamis (harga saham, indeks bursa IHSG/S&P 500, kuotasi valuta asing, harga fisik komoditas dunia, dan berita bursa terkini) adalah nyawa dari platform analitik intelijen investasi. 

Memasukkan angka fiktif atau template seed buatan (seperti menetapkan IHSG di level 5.110 atau S&P 500 di level 7.580) merusak integritas analitik, menyebabkan halusinasi model AI, dan meracuni basis data PostgreSQL secara permanen.

---

## 2. Invariant Mutlak untuk AI Agent

### 2.1 Larangan Keras (Zero Tolerance)
1. ❌ **DILARANG MENULIS SEED/DUMMY PADA DATA DINAMIS:** Dilarang keras menanamkan dictionary harga statis, hardcoded baselines (contoh: `COMMODITY_BASELINES`, `CURRENCY_BASELINES`, `default_baselines`), atau angka baku di kode Python/TypeScript untuk instrumen yang memiliki harga pasar bergerak.
2. ❌ **DILARANG MENGGUNAKAN SIMULASI DRIFT/NOISE ACAK:** Dilarang keras menggunakan fungsi angka acak (seperti `random.uniform()`, `hash() % noise`, atau simulasi drift) untuk mengarang harga atau grafik kurva indeks bursa dan komoditas.
3. ❌ **DILARANG MENGGUNAKAN FALLBACK HARGA PADA FRONTEND:** Dilarang keras menempatkan angka harga palsu sebagai objek fallback saat API belum selesai merespons (contoh: `return barometerItems[0] || { price: 5110.00 }`). Antarmuka WAJIB menyajikan state loading/skeleton sampai data riil diterima.

### 2.2 Kewajiban Arsitektural (Mandatory Standards)
1. ✅ **Pure Last Scraper Execution:** Seluruh harga pasar WAJIB ditarik langsung dari scraper atau API publik terverifikasi (Yahoo Finance dengan session crumb & browser headers, Stooq, Binance API, Trading Economics, dsb.).
2. ✅ **PostgreSQL SSOT sebagai Cadangan Terakhir:** Apabila scraper eksternal mengalami timeout atau terkena rate limit sementara, sistem HANYA boleh mengambil **harga penutupan valid terakhir yang berhasil ditarik oleh scraper sebelumnya** dari tabel PostgreSQL (`realtime_market_quotes`).
3. ✅ **Graceful Loading & Skeletons:** Jika data belum pernah berhasil ditarik sama sekali (kondisi database kosong pada inisialisasi awal), sistem WAJIB menampilkan status `"Syncing..."` atau indikator visual loading skeleton, BUKAN menyajikan angka fiktif.
4. ✅ **Validasi Integritas Cache:** Sebelum menyimpan ke Redis atau disk cache, verifikasi bahwa harga bernilai positif (`price > 0`). Buang cache yang mengandung angka 0.00 atau data korup.
