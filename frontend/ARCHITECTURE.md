# IDX-Intel AI & US-Intel AI — Frontend Architectural Blueprint (SvelteKit MVC & ACID)

## 1. Ringkasan Eksekutif & Paradigma Framework

Aplikasi frontend IDX-Intel AI dibangun di atas **SvelteKit 2** dengan **Svelte 5 Runes** dan menerapkan pola arsitektur **Model-View-Controller (MVC)** yang ketat. Menggantikan arsitektur lama (Next.js 14 / React 18), SvelteKit dipilih untuk memberikan performa ultra-ringan (*zero virtual DOM*), reaktivitas native, serta *latensi sub-milidetik* pada pembaruan harga bursa real-time 1-detik.

### Keunggulan Inti:
- **Zero Virtual DOM Overhead:** Pembaruan tick harga langsung memanipulasi node DOM yang ditargetkan tanpa proses rekonsiliasi pohon komponen.
- **Ultra-lightweight Bundle:** Bundle JavaScript berukuran kecil (~15 KB runtime vs ~130 KB React/Next.js) yang mengeliminasi lag pada interaksi pengguna.
- **Full-Duplex Real-Time Streaming:** Terhubung langsung ke WebSocket backend (`/ws/market-stream`) dengan pembaruan setiap 1 detik.
- **ACID Local Persistence:** Memanfaatkan IndexedDB v2.0 dengan 5 *isolated object stores* dan transaksi atomik.

---

## 2. Struktur Folder & Pola Arsitektur MVC (Model-View-Controller)

```
frontend/
├── ARCHITECTURE.md                  # Dokumentasi Resmi Arsitektur (Dokumen ini)
├── svelte.config.js                 # Konfigurasi SvelteKit & adapter-static (output dir 'out')
├── vite.config.ts                   # Konfigurasi Vite bundler & dev port 3000
├── tailwind.config.ts               # Desain sistem & token warna Patriot Red & Space Dark
├── postcss.config.js                # Konfigurasi PostCSS
├── tsconfig.json                    # Konfigurasi TypeScript SvelteKit
├── src/
│   ├── app.html                     # HTML Shell dengan Google Fonts (Outfit & Inter)
│   ├── app.css                      # Global Stylesheet (Patriot Red, Glass-card, Radial gradients)
│   ├── models/                      # MODEL LAYER: Data Entities, Schemas & Local DB
│   │   ├── clientCacheDB.ts         # ACID-Compliant IndexedDB Cache Client (5 isolated stores)
│   │   ├── stockGrid.types.ts       # Type definitions untuk instrumen saham & barometer
│   │   └── canonical.types.ts       # DTO contract mirroring FastAPI backend
│   ├── controllers/                 # CONTROLLER LAYER: Orchestration, Streams & State
│   │   ├── marketStreamController.ts# WebSocket Full-Duplex 1s stream & reactive tick distribution
│   │   ├── stockGridController.ts   # State filter pasar, pagination, search debounce & modal
│   │   ├── chatController.ts        # AI Terminal chat orchestration & auto-routing
│   │   └── wahaConnectController.ts # WhatsApp QR session polling & lifecycle
│   ├── services/                    # SERVICE LAYER: HTTP API Gateway Client
│   │   ├── apiClient.ts             # Centralized fetch wrapper dengan base URL resolver
│   │   ├── stockGridService.ts      # Multi-asset browse, barometer, dan timeframe charts
│   │   ├── macroService.ts          # Makro global, Emas (XAU), dan Bitcoin (BTC)
│   │   ├── idxService.ts            # Data emiten & sektor Bursa Efek Indonesia (BEI)
│   │   ├── usStockService.ts        # Data saham Wall Street S&P 500 & NASDAQ
│   │   ├── wahaService.ts           # WAHA WhatsApp Gateway session & QR endpoints
│   │   └── aiChatService.ts         # Endpoint multi-persona AI chat backend
│   ├── components/                  # VIEW LAYER: Reusable Svelte 5 UI Components
│   │   ├── common/
│   │   │   └── FloatingTanyaAI.svelte   # FAB Icon-only sirkular dengan tooltip & ping emerald
│   │   ├── layout/
│   │   │   ├── Navbar.svelte            # Landing page header & language switch
│   │   │   ├── DashboardNavbar.svelte   # Market dashboard header & ticker selector
│   │   │   └── Footer.svelte            # Footer resmi & disclaimer DYOR
│   │   ├── home/
│   │   │   ├── HeroSection.svelte       # Hero landing page dengan CTA ganda
│   │   │   ├── ProblemTimeline.svelte   # Modul visual timeline 4 masalah utama investor
│   │   │   ├── FilterSection.svelte     # Komponen filter target audiens
│   │   │   ├── DeliverablesSection.svelte # Fitur utama WhatsApp notification
│   │   │   ├── PricingSection.svelte    # Pricing card (100% Gratis seumur hidup)
│   │   │   └── FaqAccordion.svelte      # FAQ interaktif
│   │   └── stocks/
│   │       ├── MarketChartHero.svelte   # Hero chart interaktif SVG + barometer 4 aset
│   │       ├── StockSearchBar.svelte    # Search bar dengan hotkey '/' & fast autocomplete
│   │       ├── MarketFilterTabs.svelte  # Filter kategori pasar (IDX, US, BTC, XAU, Congress)
│   │       ├── StockCard.svelte         # Kartu emiten dengan 6 institutional multiples & 52w bar
│   │       ├── StockCardGrid.svelte     # Grid container dengan skeleton & pagination
│   │       └── StockDetailModal.svelte  # Modal dossier AI, STOCK Act kongres, & Finnhub
│   ├── lib/
│   │   └── i18n.ts                  # Localization engine (ID 🇮🇩 & EN 🇺🇸) via Svelte stores
│   └── routes/                      # VIEW ROUTING: SvelteKit Pages
│       ├── +layout.svelte           # Root layout memuat app.css & FloatingTanyaAI
│       ├── +page.svelte             # Halaman Beranda / Landing Page
│       ├── market-system/+page.svelte # Market Intelligence Grid Dashboard
│       ├── chat/+page.svelte        # Terminal Konsultasi AI
│       ├── connect/+page.svelte     # Tautan WhatsApp Gateway QR
│       ├── demo/+page.svelte        # Client redirect ke /market-system
│       └── stocks/+page.svelte      # Client redirect ke /market-system
```

---

## 3. ACID Compliance pada Local Persistence Layer (`clientCacheDB.ts`)

Layer persistensi browser menggunakan IndexedDB API versi 2.0 dengan nama database `IDXIntelClientDB`. Setiap operasi baca dan tulis mematuhi standar formal **ACID**:

1. **Atomicity (A):**
   Setiap mutasi dibungkus di dalam transaksi eksplisit:
   ```typescript
   const tx = db.transaction([storeName], "readwrite");
   tx.onerror = () => { tx.abort(); reject(tx.error); };
   tx.oncomplete = () => resolve();
   ```
   Apabila terjadi kegagalan sistem atau interupsi browser, seluruh operasi di-rollback (`abort()`), mencegah *partial write*.

2. **Consistency (C):**
   Skema object store memaksakan batasan kunci primer unik (`keyPath: "id"` untuk quotes/timeframes dan `keyPath: "ticker"` untuk saham individual). Data yang tidak memenuhi struktur tidak akan disimpan.

3. **Isolation (I):**
   IndexedDB menyediakan isolasi transaksi berbasis snapshot secara native. Pembacaan transaksi (`readonly`) tidak akan terpengaruh oleh operasi penulisan (`readwrite`) yang sedang berjalan secara simultan.

4. **Durability (D):**
   Promise operasi tulis hanya di-resolve setelah event `oncomplete` dari transaksi berhasil diterima, memastikan data telah di-flush ke media penyimpanan disk lokal perangkat pengguna.

### 5 Isolated Object Stores:
| Store Name | Kunci Primer | Deskripsi & Isi Data | Kebijakan TTL / Invalidasi |
| :--- | :--- | :--- | :--- |
| `db_btc` | `id` ("live" / "1D" / "1W") | Bitcoin live tick & time series | Real-time tick / Timeframe TTL 1m–1h |
| `db_ihsg` | `id` ("live" / "1D" / "1W") | IHSG Composite live tick & series | Real-time tick / Timeframe TTL 1m–1h |
| `db_snp500` | `id` ("live" / "1D" / "1W") | S&P 500 live tick & series | Real-time tick / Timeframe TTL 1m–1h |
| `db_xau` | `id` ("live" / "1D" / "1W") | Spot Gold live tick & series | Real-time tick / Timeframe TTL 1m–1h |
| `db_stocks` | `ticker` ("BBCA", "NVDA") | Metrik emiten individual, rasio fundamental | **Daily Calendar Sync** (kedaluwarsa jika `cached_date !== today`) |

---

## 4. Real-Time Streaming Engine: Full-Duplex WebSocket

Komunikasi real-time ditangani oleh `marketStreamController.ts`:
- **Protokol:** Native WebSocket (`wss://` atau `ws://`) ke endpoint backend `/ws/market-stream` (Port Host Docker `8045`, Port Dev Server `3000`).
- **Frekuensi Pembaruan:** Interval 1-detik (*1-second cadence*), dipancarkan oleh background broadcaster backend.
- **Heartbeat Ping:** Ping setiap 15 detik untuk menjaga socket tetap terbuka (*keepalive*).
- **Auto-Reconnect:** Rekoneksi otomatis setiap 3 detik bila koneksi terputus.
- **Zero-Latency Initial Paint:** Saat komponen `MarketChartHero.svelte` dimount, data harga langsung dihidrasi dari IndexedDB (0ms FCP) sebelum koneksi socket terjalin.

---

## 5. Provenance & Integritas Sumber Data (100% Open-Source / Bebas Biaya)

| Aset / Metrik | Sumber Data Asli | Lisensi / Biaya | Mekanisme Ingestion |
| :--- | :--- | :--- | :--- |
| **Bitcoin (BTC)** | Binance Public Ticker Stream | Bebas Biaya / Public API | WebSocket / REST |
| **Spot Gold (XAU)** | Yahoo Finance v8 (`GC=F`) | Bebas Biaya / Open REST | Backend Scraper & Cache |
| **S&P 500 (SPX)** | Yahoo Finance v8 (`^GSPC`) | Bebas Biaya / Open REST | Backend Scraper & Cache |
| **IHSG Composite** | Yahoo Finance v8 (`^JKSE`) | Bebas Biaya / Open REST | Backend Scraper & Cache |
| **STOCK Act Kongres** | CongressInvests Public API | Bebas Biaya / Open Source | REST API `/api/v1/us/stocks/{t}/congress` |
| **Fundamental Emiten** | PostgreSQL Internal Database | Internal Self-Hosted | REST API `/api/v1/macro/stocks/browse` |

---

## 6. Panduan Menjalankan & Build Produksi

### Menjalankan Development Server:
```bash
cd frontend
npm install
npm run dev
```
Aplikasi aktif di `http://localhost:3000`.

### Build Produksi untuk Integrasi FastAPI:
```bash
cd frontend
npm run build
```
SvelteKit static adapter (`@sveltejs/adapter-static`) menghasilkan output di direktori `frontend/out/`. Direktori ini secara otomatis di-mount oleh server FastAPI di `backend/app/main.py` pada rute:
- `GET /` $\rightarrow$ `frontend/out/index.html`
- `GET /market-system` $\rightarrow$ `frontend/out/market-system/index.html`
- `GET /chat` $\rightarrow$ `frontend/out/chat/index.html`
- `GET /connect` $\rightarrow$ `frontend/out/connect/index.html`

---

## 7. Zero Client-Side Secret / API Key Security Invariant

Sesuai standar keamanan enterprise:
1. **Zero Trust Client:** DILARANG KERAS menyimpan, mengimpor, atau mengekspos API key pihak ketiga (seperti `OPENAI_API_KEY`, `FINNHUB_API_KEY`, `FRED_API_KEY`, `COINGECKO_API_KEY`, `GOLDAPI_KEY`, atau `WAHA_API_KEY`) di dalam kode sumber frontend SvelteKit maupun berkas `.env` client.
2. **Reverse Proxy Boundary:** Seluruh komunikasi data dengan kecerdasan buatan (LLM/Hermes/OpenAI) dan penyedia data pasar disalurkan secara eksklusif melalui layer backend FastAPI (`backend/app/services/` & `backend/app/routers/`).
3. **Frontend Ingress:** Frontend hanya mengonsumsi data teragregasi yang disanitasi melalui `apiClient.ts` dan WebSocket `/ws/market-stream` tanpa memerlukan kredensial penyedia data pihak ketiga di peramban.

---

## 8. Klarifikasi Arsitektur: Router (`src/routes/`) vs Controller (`src/controllers/`)

### Apakah Router dan Controller Merupakan Hal yang Sama?
**Tidak. Keduanya memiliki tanggung jawab arsitektural yang sepenuhnya berbeda.**

Di dalam pola desain **Model-View-Controller (MVC)** modern pada aplikasi berbasis web:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           LAPISAN FRONTEND SVELTEKIT                            │
├──────────────────────────────┬──────────────────────────────────────────────────┤
│ Router (`src/routes/`)       │ VIEW / ROUTING LAYER                             │
│                              │ Bertanggung jawab atas:                          │
│                              │ - Navigasi URL browser & deep-linking            │
│                              │ - Tata letak HTML/CSS (Page template & layout)   │
│                              │ - Perakitan komponen UI visual ke dalam halaman  │
├──────────────────────────────┼──────────────────────────────────────────────────┤
│ Controller                   │ CONTROLLER & ORCHESTRATION LAYER                 │
│ (`src/controllers/`)         │ Bertanggung jawab atas:                          │
│                              │ - State management reaktif (Svelte stores/runes) │
│                              │ - Siklus hidup WebSocket, event, & auto-reconnect│
│                              │ - Logika bisnis: debounce search, filter pasar   │
│                              │ - Sinkronisasi ACID ke IndexedDB Cache           │
│                              │ - Orkestrasi pemanggilan Service Layer (API)     │
└──────────────────────────────┴──────────────────────────────────────────────────┘
```

### 1. Peran Router Layer (`src/routes/`)
- Menggunakan konvensi *filesystem-based routing* milik SvelteKit (`+page.svelte`, `+layout.svelte`).
- Bertindak sebagai **View Shell** yang memetakan path URL browser (contoh: `/market-system`) ke struktur tampilan visual.
- Hanya bertugas menampilkan (*render*) elemen visual, menyusun grid UI (`MarketChartHero`, `StockCardGrid`), dan menangkap event interaksi pengguna (klik tombol, input form).
- **Aturan Ketat:** DILARANG menanamkan logika bisnis berat, pembukaan socket langsung, penanganan debounce manual, atau transaksi database IndexedDB langsung di dalam file `+page.svelte`.

### 2. Peran Controller Layer (`src/controllers/`)
- Ditulis dalam modul **Pure TypeScript** tanpa ketergantungan pada template HTML/DOM.
- Mengelola *single source of truth* untuk *state* aplikasi (misal: harga bursa aktif, status filter saham, sesi modal).
- Memisahkan *orchestration* dari *presentation*:
  - `marketStreamController.ts`: Mengelola siklus hidup WebSocket full-duplex, buffering tick 1-detik, kalkulasi variansi harga, dan transaksi penulisan atomik ke `clientCacheDB.ts`.
  - `stockGridController.ts`: Mengatur debounce input pencarian 300ms, filter multi-pasar (IDX, US, BTC, XAU), pagination, dan pemilihan emiten terpilih.
  - `chatController.ts`: Mengorkestrasi routing pertanyaan pengguna ke persona AI yang tepat (Makro, Saham, Konglomerat).
  - `wahaConnectController.ts`: Menangani polling status sesi WhatsApp Gateway dan siklus hidup QR code.

### 3. Diagram Aliran Data MVC (Topologi Frontend ke Backend)

```text
[Interaksi Pengguna / Browser Event]
                 │
                 ▼
     [Router: src/routes/]  <── Pemetaan URL & Layout Halaman (+page.svelte)
                 │
                 ▼
   [View Components: src/components/]  <── Komponen Visual (Chart, Cards, Search)
                 │
                 │ Memanggil action method / binding store reaktif
                 ▼
 [Controller: src/controllers/]  <── Otak Logika & State Orchestrator
                 ├── (1) Baca / Tulis Cache Atomik ──► [Model: src/models/clientCacheDB.ts]
                 │                                     (IndexedDB v2.0 ACID)
                 │
                 └── (2) Request Data / Stream ──────► [Service: src/services/apiClient.ts]
                                                               │
                                                               ▼
                                                  [Backend Gateway: FastAPI]
                                                  (/ws/market-stream & REST)
                                                               │
                                                               ▼
                                                  [PostgreSQL SSOT Database]
                                                  (`realtime_market_quotes`)
```

### 4. Manfaat Pemisahan Ini:
1. **Separation of Concerns (SoC):** Jika desain antarmuka atau CSS diubah (misalnya mengganti chart library atau menyusun ulang tata letak grid), kode logika WebSocket dan caching di Controller **tidak tersentuh sama sekali**.
2. **Reusability & Multi-Consumer:** Satu Controller dapat dikonsumsi oleh banyak komponen sekaligus. Sebagai contoh, `$marketTicks` dari `marketStreamController` digunakan bersamaan oleh `MarketChartHero.svelte` (menggambar kurva SVG), `Navbar.svelte` (running ticker), dan `StockCard.svelte` (update harga real-time).
3. **Testability:** Controller dapat diuji (*unit testing*) secara terisolasi tanpa perlu melakukan rendering DOM atau menjalankan browser headless.



