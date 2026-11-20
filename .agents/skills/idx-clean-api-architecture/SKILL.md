---
name: idx-clean-api-architecture
description: Standar arsitektur controller-service-repository, aturan zero-logic pada router/controller, eliminasi redundansi fungsi, skema output sederhana bahasa Indonesia, memori context learning chat, dan integrasi QR WAHA pada IDX-Intel AI
---

# 🏛️ Standar Arsitektur Clean API & Controller-Service IDX-Intel

Dokumen skill ini adalah pedoman mutlak arsitektur backend untuk pengembangan, refaktorisasi, dan pemeliharaan API pada sistem IDX-Intel AI.

---

## 1. Prinsip Mutlak: Controller - Service - Repository (CSR)

Setiap endpoint API wajib mematuhi pemisahan tanggung jawab 3 lapis secara ketat:

### 1.1 Controller / Router Layer (`app/routers/`)
- **Tanggung Jawab:** HANYA sebagai pintu gerbang HTTP transport. Menerima request HTTP, validasi parameter input Pydantic, memanggil method Service, dan mengembalikan HTTP response.
- **ATURAN MUTLAK KONTROLER:**
  - ❌ **DILARANG** mendefinisikan kelas atau fungsi pembantu (*helper functions*) di dalam file router.
  - ❌ **DILARANG** menulis logika bisnis, iterasi transformasi data, kalkulasi matematis, atau manipulasi string/markdown di dalam router.
  - ❌ **DILARANG** memanggil database ORM (`session.execute`, SQLAlchemy query) langsung dari router.
  - ❌ **DILARANG** memanggil Redis langsung dari router.
  - ✅ **WAJIB** murni melakukan *single-line delegation* ke Service instance (contoh: `return await self.service.get_stock_detail(ticker)`).

### 1.2 Service Layer Terdedikasi (`app/services/`)
- Seluruh pilar memiliki service terdedikasi:
  - `IDXStockService` & `IHSGDossierService` (Saham BEI, seeding `idx.csv`)
  - `USStockService` (Saham Wall Street, seeding `us.csv` -> `backend/rag/snp500/{SYMBOL}.md`)
  - `CryptoIntelligenceService` (Bitcoin Spot, Halving, ETF, SMC)
  - `XAUService` (Emas XAU Drivers, ETF US picks sederhana, Saham Tambang)
  - `MacroService` (12 Komoditas & Overview Makro)
  - `ChatAgentService` (Multi-Persona Memory & AUTO_HERMES Classifier)
  - `OpsCoordinatorService` (Scraper, Broadcast, Seeding, Cache Invalidation)

### 1.3 Repository & Database Layer (`app/repositories/`)
- **Tanggung Jawab:** Kapsulasi mutlak query basis data PostgreSQL menggunakan SQLAlchemy 2.0 Async (`asyncpg`).
- **ATURAN ZERO HARDCODE (SIAP HERMES):** Seluruh data profil emiten, nama konglomerat, prompt persona AI, batas limitasi, dan riwayat pesan WAJIB disimpan dan dibaca dari tabel PostgreSQL.

---

## 2. Invariant Mutlak: Anti-Hardcode Seed Data (Zero Mock/Seed Invariant)

Seluruh komponen backend, service, pipeline AI, dan repositori IDX-Intel AI terikat pada aturan mutlak **Zero Mock / Zero Synthetic Seed**:
1. ❌ **DILARANG KERAS** menanamkan daftar saham tiruan (*hardcoded dummy tickers*), harga statis buatan (*fabricated stock prices*), metrik valuasi palsu, atau berita tiruan (*sample/mock curated news*) di dalam kode produksi service maupun router.
2. ❌ **DILARANG KERAS** menggunakan array fallback sintetis yang memalsukan data (contoh: URL berita buatan atau ticker statis) saat scraper atau cache kosong.
3. ✅ **WAJIB Grounded pada Sumber Otoritatif:** Seluruh data pasar, pergerakan harga, rasio keuangan, dan berita bursa wajib bersumber dari:
   - Live scraping real-time / live external API.
   - Cache JSONL terverifikasi (`backend/cache/idx/`, `backend/cache/macro/`).
   - Basis data PostgreSQL resmi melalui Repository layer.
   - Basis pengetahuan RAG resmi (`backend/rag/politicial_konglo_stock.md`, `idx.csv`, `us.csv`).
4. ✅ **Honest Empty Response:** Jika live source atau cache kosong, sistem WAJIB mengembalikan list kosong (`[]`), status `warning`, atau error terstruktur yang jujur. Dilarang memalsukan data demi tampilan UI.
5. ✅ **Dedicated Seeding Scripts:** Injeksi data awal (seeding) hanya boleh dilakukan melalui script migrasi atau pipeline RAG resmi yang membaca berkas ground truth, bukan dengan cara menyisipkan mock dictionary di dalam runtime logic.

---

## 3. Standar Skema Output Ganda (*Dual Schema Output*)

Setiap endpoint instrumen wajib menghasilkan:
1. **JSON Data:** Data bersih dan terstruktur untuk frontend website/dashboard.
2. **Formatted Social Text (`whatsapp_copy`):** Teks siap siar untuk WhatsApp & Telegram dengan format baku (*bold emoji, headline `🎯 Rekomendasi : <KELAS>`, katalis berbobot, disclaimer*).

---

## 4. Standar 9-Pilar Prompt Persona Ahli & AUTO_HERMES

1. **Auto-Persona Routing ("AUTO_HERMES"):**
   - Menganalisis konteks pertanyaan pengguna secara mandiri dan memilih persona ahli yang paling relevan.
2. **Struktur 9-Komponen Baku:**
   - Persona, Context, Skills, Limitation, Output Format & Style, Tone & Voice, Target Audience, Examples/Few-Shot, dan **Antislop** (larangan kata klise AI: *delve, testament, tapestry, in summary, leverage synergies*, dll.).
3. **Persiapan Hermes:**
   - Modul autonomous agent Hermes disiapkan dalam kode sebagai modul pasif/terkomentari (*dormant stubs*).

---

## 5. Standarisasi Endpoint Berita (`/news` di Setiap Pilar)

- `/api/v1/idx/news`
- `/api/v1/us/news`
- `/api/v1/macro/news`
- `/api/v1/btc/news`
- `/api/v1/xau/news`

---

## 6. Taksonomi Endpoint Kanonikal Bersih

1. 🇮🇩 **IDX:** `/api/v1/idx/sectors`, `/api/v1/idx/stocks/{ticker}`, `/api/v1/idx/stocks`, `/api/v1/idx/news`
2. 🇺🇸 **US:** `/api/v1/us/sectors`, `/api/v1/us/stocks/{ticker}`, `/api/v1/us/stocks`, `/api/v1/us/news`
3. 🌍 **Macro:** `/api/v1/macro/overview`, `/api/v1/macro/commodities/{key}`, `/api/v1/macro/news`
4. 🟠 **Bitcoin:** `/api/v1/btc`, `/api/v1/btc/news`
5. 🟡 **Gold:** `/api/v1/xau`, `/api/v1/xau/news`
6. 🤖 **AI:** `/api/v1/ai/chat`, `/api/v1/ai/personas`
7. ⚙️ **Ops & WAHA:** `/api/v1/waha/{session_id}/qr`, `/api/v1/waha/{session_id}/status`, `/webhook/waha`, `/api/v1/ops/trigger`, `/health`, `/metrics`

---

## 7. Standar Desain Kartu & Kontainer Finansial (Anti-Slop Card Hygiene)

Seluruh komponen kartu visual di frontend IDX-Intel AI wajib mematuhi standar desain anti-slop:
1. ❌ **DILARANG KERAS Garis Samping Asimetris (`border-l-*`):** Dilarang membubuhkan garis vertikal highlight di satu sisi (misal: `border-l-2 border-amber-400`, `border-l-4 border-emerald-400`, atau `rounded-r-xl` asimetris) yang mencerminkan pola template "AI-generated slop".
2. ✅ **Simetri 4 Sudut Proporsional:** Seluruh kartu penampung metrik, berita, dan modul finansial wajib simetris dengan radius seragam (`rounded-xl` atau `rounded-2xl`).
3. ✅ **Kontras Tonal Alami Stockbit/Bloomberg:** Menggunakan kanvas gelap bertingkat `#090D16` dan permukaan modul `#0A0E17` dengan subtle hairline dividers `border border-white/5` tanpa border luar kotak tebal yang tidak perlu.

