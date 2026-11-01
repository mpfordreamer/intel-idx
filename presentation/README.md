# 📊 Ternak AI — Invest Automation Slide Deck

Folder ini berisi master presentation deck sistem **Ternak AI — Invest Automation** yang dirancang dalam format Markdown yang kompatibel dengan **[Marp](https://marp.app/)**.

---

## 📁 File Presentation

- **[`pitch_deck_invest_automation.md`](./pitch_deck_invest_automation.md)**: Master 8 slide presentasi dengan visual modern (dark theme slate `#0b1120`, aksen cyan & emerald), analogi alur kerja yang mudah dipahami orang awam, kebutuhan teknis lengkap di Slide 2, penyebutan 8 sumber data resmi di Slide 3, serta pengiriman multi-kanal (WhatsApp, Web Dashboard, dan Chatbot) di Slide 8. Dilengkapi juga dengan *Speaker Notes* di setiap slide.

---

## 🖥️ Cara Menampilkan / Presentasi

### Opsi 1: Menggunakan Ekstensi VS Code / Cursor (Paling Mudah)
1. Buka VS Code / Cursor Extensions (`Ctrl + Shift + X`).
2. Cari dan instal ekstensi **`Marp for VS Code`** (oleh *Marp team*).
3. Buka file [`pitch_deck_invest_automation.md`](./pitch_deck_invest_automation.md).
4. Klik tombol **Open Preview to the Side** (`Ctrl + K, V`) di pojok kanan atas editor.
5. Tekan tombol presentasi layar penuh atau klik icon Marp di status bar untuk masuk ke mode **Presenter Mode**.

### Opsi 2: Ekspor ke HTML, PDF, atau PowerPoint (PPTX) via Marp CLI
Jika Anda memiliki Node.js / npx, Anda dapat mengekspor slide menjadi file presentasi dengan satu perintah terminal:

```bash
# 1. Ekspor ke HTML interaktif
npx @marp-team/marp-cli presentation/pitch_deck_invest_automation.md -o presentation/pitch_deck.html

# 2. Ekspor ke PDF (dokumen siap cetak / dibagikan)
npx @marp-team/marp-cli presentation/pitch_deck_invest_automation.md --pdf -o presentation/pitch_deck.pdf

# 3. Ekspor ke PowerPoint (.pptx)
npx @marp-team/marp-cli presentation/pitch_deck_invest_automation.md --pptx -o presentation/pitch_deck.pptx
```

---

## 📋 Ringkasan 8 Slide Presentasi

1. **Slide 1 — Judul:** *Ternak AI — Asisten Cerdas Pemantau Pasar Finansial Multi-Aset 24/7*.
2. **Slide 2 — Fondasi & Kebutuhan Sistem (Technical Invariants):** 6 standar baku keandalan (*Async-First I/O, Sidik Jari SHA-256 Deduplikasi, Transaksi ACID PostgreSQL, Formula Matematika Pasti Zero-Hallucination, Arsitektur Dua Format JSON + Teks, Isolasi Multi-Kanal*).
3. **Slide 3 — Langkah 1 (Radar Berita Otomatis):** Menyerap data 24 jam dari 8 sumber resmi (*BEI/IDX, TradingView, Yahoo Finance, CNBC Indonesia, IDN Financials, Kontan, Google News, IPOTNews*).
4. **Slide 4 — Langkah 2 (Saringan Anti-Spam):** Menyaring 80% berita receh, sidik jari anti-duplikasi, dan hanya meloloskan manuver Smart Money konglomerat besar.
5. **Slide 5 — Langkah 3 (Pabrik Analisis AI):** Memproses berita lewat 5 meja kerja perakitan (*Penyortir Kategori ➔ Pencatat Fakta ➔ Penilai Kas & Utang ➔ Pemberi Saran Stance ➔ Penulis Ringkasan*).
6. **Slide 6 — Langkah 4 (Cek Rekam Jejak & Kalkulator Pasti):** Membuka buku catatan masa lalu (memory 5 event terakhir) + kalkulator matematis baku (skor Piotroski 0–9, Altman Z'' deteksi pailit, Graham Fair Value & MOS diskon saham, jam siklus Bitcoin 4 fase).
7. **Slide 7 — Langkah 5 (Kemasan Dua Bentuk):** Output otomatis dalam 2 format serentak (*Bentuk 1: Data Visual JSON + UI Hints untuk Web Dashboard; Bentuk 2: Teks Bersih Siap Baca di Smartphone*).
8. **Slide 8 — Langkah 6 (Pengiriman Multi-Kanal):** Fleksibilitas pengiriman melalui **WhatsApp Alerts** (pemisahan grup lokal vs global), **Web Dashboard** (pusat visual radar sektor & peta panas), dan **Chatbot Interaktif** (tanya jawab instan `/cek BBCA` & `/summary` dengan proteksi kuota).
