# Rencana Pengembangan Model Lokal 1B Parameter: Analisis Makro IHSG & Komoditas (`idx-macro-slm:1b`)

**Status:** Dokumen Perencanaan Arsitektur (Belum Dieksekusi)  
**Target Penggunaan Pertama:** Analisis Makroekonomi IHSG & Momentum Komoditas Global

---

## 1. Tujuan & Fokus Model Pertama
Membangun model bahasa lokal berukuran **1B parameter** (`idx-macro-slm:1b`) yang di-*fine-tune* khusus untuk membaca data numerik makroekonomi Indonesia dan pergerakan harga komoditas global, lalu menghasilkan ringkasan terstruktur (JSON + narasi ringkas dwibahasa `ID`/`EN`) secara cepat dan hemat biaya tanpa bergantung penuh pada API cloud.

---

## 2. Pemilihan Base Model
- **Pilihan Utama:** **`google/gemma-3-1b-it`** (1.0B parameter)
  - Dukungan Bahasa Indonesia dan Inggris sangat baik untuk ukuran 1B.
  - Mendukung *context window* hingga `32K` token.
  - Ringan dijalankan di Ollama (`~0.8 – 1.2 GB VRAM` pada kuantisasi `Q4_K_M`).
- **Alternatif:** `meta-llama/Llama-3.2-1B-Instruct` (1.24B) apabila mengutamakan ekosistem template Unsloth/GGUF.

---

## 3. Ruang Lingkup Tugas Model 1B (Makro IHSG & Komoditas)
Model dilatih untuk menerima input JSON ringkas (angka aktual vs periode sebelumnya) dan menghasilkan output JSON deterministik:
1. **Evaluasi 7 Variabel Makro RI** (PDB, Inflasi, BI-Rate, Kurs USD/IDR, Defisit APBN, Investasi Swasta, Neraca Perdagangan) terhadap data historis (`Last` vs `Previous`).
2. **Penentuan Stance IHSG** (`BULLISH`, `SIDEWAYS`, `BEARISH`) beserta alasan objektif non-halusinasi.
3. **Analisis Momentum Komoditas & Proksi Saham BEI** (Emas, Nikel, Batubara, CPO, Tembaga, Minyak WTI/Brent, Timah) untuk `Commodity Radar for IDX` dan ringkasan broadcast harian.

---

## 4. Pipeline Pelatihan (*QLoRA Fine-Tuning*)
1. **Pengumpulan Dataset (*Teacher Distillation*):**
   - Mengekspor data historis dari `backend/cache/idx/macro_weekly_history.jsonl`, `backend/cache/idx/macro_subagent_latest.json`, `backend/cache/commodity/commodity_proxies_latest.json`, serta log output Tier-1 (`Gemini` / `Hermes`) yang sudah terverifikasi.
   - Target awal: `1.500 – 3.000` pasangan input-output berformat ChatML (`system` + `user` JSON angka makro/komoditas -> `assistant` JSON analisis & stance).
2. **Konfigurasi Training (Unsloth / TRL `SFTTrainer`):**
   - Metode: `QLoRA 4-bit`, `r=16`, `lora_alpha=32`, `epochs=3`, `max_seq_length=2048`.
   - Kebutuhan GPU: 1 GPU `8–12 GB VRAM` (atau Google Colab T4).
3. **Evaluasi & Deployment Lokal:**
   - Uji akurasi kesesuaian schema JSON (`>= 98%` valid JSON) dan konsistensi stance terhadap baseline historis.
   - Export ke format **GGUF (`Q4_K_M`)** -> jalankan di **Ollama** (`idx-macro-slm:1b`) -> integrasikan ke `LLMFactory` sebagai tier lokal khusus makro/komoditas.
