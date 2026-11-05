# 📋 Master API Whitelist: XAU & Crypto Services

> **Scope:** Whitelist khusus layanan Emas Fisik (`/api/v1/xau`) dan Kripto / WhaleAlpha Screener (`/api/v1/crypto`).  
> **Arsitektur:** Controller - Service - Repository Pattern dengan Zero-Logic Router & Dual Schema Output (`JSON` + `social_text`).

---

## 🟡 1. Emas Fisik & Logam Mulia (`/api/v1/xau`)

Layanan riset makro institusional untuk Emas Spot Dunia (XAU/USD), korelasi imbal hasil riil TIPS 10-Tahun AS, devisa bank sentral, lantai biaya AISC tambang, instrumen ETF Wall Street, serta emiten tambang domestik BEI.

### Daftar Endpoint Terdaftar:

| Method | Endpoint | Query / Body Params | Deskripsi & Fungsi | Service Boundary | Response Schema |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/xau` | - | **All-in-One Gold Intelligence**: Harga spot XAU/USD, 4 pendorong makro (TIPS 10Y real yield, DXY, devisa emas bank sentral, lantai biaya AISC), proksi ETF US (`$GLD`, `$IAU`), saham tambang BEI (`ANTM`, `BRMS`, `MDKA`), dan `social_text` siap siar WhatsApp. | `XAUService.get_gold_intelligence()` | `XAUUSDFundamentalData` |
| `GET` | `/api/v1/xau/news` | - | **Bullion News Stream**: Feed berita real-time pergerakan emas dunia, akumulasi devisa bank sentral, dan sentimen lelang US Treasury. | `XAUService.get_news()` | `dict[str, list[SectorNewsItem]]` |
| `GET` | `/api/v1/xau/forensics` | `context` (str, opt), `engine` (str, opt: 'hermes'/'langgraph') | **Cross-Asset Macro Synthesis**: Analisis forensik makro mendalam menggunakan Dual-Engine Architecture (Hermes deep cognitive dossier vs LangGraph fast deterministic). | `EngineOrchestrator.execute_xau_forensics()` | `MacroForensicSynthesisResponse` |
| `GET` | `/api/v1/xau/analysis` | `engine` (str, opt), `agent` (str, opt) | **Engine Selector Alias**: Alias cepat pemilih mesin analisa forensik emas ('hermes' atau 'langgraph'). | `EngineOrchestrator.execute_xau_forensics()` | `MacroForensicSynthesisResponse` |
| `POST` | `/api/v1/xau/broadcast` | `channel` (str, default: 'all'), `target` (str, opt) | **Multi-Channel Dispatcher**: Siaran laporan emas langsung ke WhatsApp, Telegram, Discord, atau Website. | `BroadcastService.broadcast_multichannel()` | `BroadcastMultichannelResponse` |
| `POST` | `/api/v1/macro/analyze` | `focus_theme` (str), `include_commodities` (bool), `include_yield_curve` (bool), `engine` (str) | **Sintesis Makro Terpadu**: Analisis on-demand yield curve 2Y/10Y, TIPS real yield, DXY, dan 12 komoditas via Hermes AI (:8642). | `MacroService.analyze_macro_stance()` | `MacroAnalyzeResponse` |
| `GET` | `/api/v1/macro/regime` | - | **Rezim Makro 4-Kuadran**: Model All-Weather (Reflation, Overheat, Stagflation, Deflation) dan matriks alokasi aset institusional. | `MacroService.get_macro_regime()` | `MacroRegimeResponse` |

---

## 🪙 2. Crypto Intelligence & WhaleAlpha Screener (`/api/v1/crypto`)

Layanan pelacakan on-chain smart money (*WhaleAlpha*), kurva performa hedge fund institusi, sinyal eksekusi swap besar real-time, serta siklus Bitcoin Halving ke-4 dan arus modal ETF Spot Wall Street.

### Daftar Endpoint Terdaftar:

| Method | Endpoint | Query / Body Params | Deskripsi & Fungsi | Service Boundary | Response Schema |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/crypto/screener` | `min_win_rate` (float: 75.0), `max_drawdown` (float: 10.0), `chain` (str, opt), `strategy` (str, opt), `search` (str, opt), `anti_wash_trading` (bool: true) | **WhaleAlpha Institutional Screener**: Penyaringan dompet whale institusi dengan kontrol risiko ketat (Win Rate $\ge 75\%$, Max Drawdown $\le 10\%$, Multi-chain: ETH, SOL, ARB, BASE), Alpha Score (0-100), dan verifikasi anti-wash trading. | `CryptoScreenerService.get_screener_whales()` | `CryptoScreenerResponse` |
| `GET` | `/api/v1/crypto/screener/{whale_id}` | `whale_id` (str, required) | **Deep Whale Dossier**: Rasio finansial hedge-fund (Sharpe > 2.5, Sortino, Calmar), kurva ekuitas 90-hari vs benchmark BTC & ETH, underwater drawdown dari ATH, 12-month PnL heatmap (Jan-Des), dan closed trades lengkap dengan Tx Hash. | `CryptoScreenerService.get_whale_detail()` | `WhaleDetailResponse` |
| `GET` | `/api/v1/crypto/signals` | - | **Live Whale Signals Stream**: Real-time institutional BUY/SELL signals stream across active chains (deteksi eksekusi swap besar nominal $\ge \$100\text{k}$). | `CryptoScreenerService.get_live_signals()` | `list[LiveWhaleSignal]` |
| `GET` | `/api/v1/crypto/btc` | - | **All-in-One Bitcoin Intelligence**: Siklus Halving ke-4 (fase & sisa hari), aliran dana harian ETF Spot Wall Street ($IBIT, $FBTC), likuiditas M2 dunia, level teknikal Pivot S/R SMC, dan `social_text`. | `CryptoIntelligenceService.get_bitcoin_intelligence()` | `BitcoinFundamentalData` |
| `GET` | `/api/v1/crypto/btc/news` | - | **Crypto News Stream**: Real-time Bitcoin, crypto market, dan ETF inflow news feed. | `CryptoIntelligenceService.get_news()` | `dict[str, list[SectorNewsItem]]` |
| `GET` | `/api/v1/crypto/btc/forensics` | `context` (str, opt), `engine` (str, opt: 'hermes'/'langgraph') | **Dual-Engine Macro Forensics**: Analisis siklus likuiditas makro untuk Bitcoin (BTC/USD) via Hermes atau LangGraph. | `EngineOrchestrator.execute_btc_forensics()` | `MacroForensicSynthesisResponse` |
| `GET` | `/api/v1/crypto/btc/analysis` | `engine` (str, opt), `agent` (str, opt) | **Engine Selector Alias**: Alias cepat pemilih mesin analisa forensik Bitcoin ('hermes' atau 'langgraph'). | `EngineOrchestrator.execute_btc_forensics()` | `MacroForensicSynthesisResponse` |
| `POST` | `/api/v1/crypto/screener/broadcast` | `channel` (str, default: 'all'), `target` (str, opt), `whale_id` (str, opt), `chain` (str, opt) | **WhaleAlpha Radar Multi-Channel Broadcast**: Siaran ringkasan radar institusional whale ke WhatsApp, Telegram, Discord, dan Website. | `BroadcastService.broadcast_multichannel()` | `BroadcastMultichannelResponse` |
| `POST` | `/api/v1/crypto/signals/broadcast` | `channel` (str, default: 'all'), `target` (str, opt), `min_amount_usd` (float: 100000.0) | **Big Whale Transaction Alert Broadcast**: Siaran alert instan on-demand untuk transaksi besar whale $\ge \$100\text{k}$. (Juga dijalankan otomatis via Cron setiap 5 menit). | `BroadcastService.broadcast_multichannel()` | `BroadcastMultichannelResponse` |
| `POST` | `/api/v1/crypto/btc/broadcast` | `channel` (str, default: 'all'), `target` (str, opt) | **Multi-Channel Dispatcher**: Siaran laporan siklus Bitcoin langsung ke WhatsApp, Telegram, Discord, atau Website. | `BroadcastService.broadcast_multichannel()` | `BroadcastMultichannelResponse` |
| `POST` | `/api/v1/crypto/analyze` | `symbol` (str), `timeframe` (str), `include_whale_flows` (bool), `include_derivatives` (bool), `engine` (str) | **Multi-Token Forensic Analyzer**: Analisis multi-dimensi token kripto apapun (WhaleAlpha, ETF Wall Street, derivatif, SMC) via Hermes AI. | `CryptoService.analyze_crypto_token()` | `CryptoAnalyzeResponse` |
| `GET` | `/api/v1/crypto/council/arguments` | `symbol` (str: 'BTC'), `catalyst` (str) | **15 Meja Spesialis Dewan Kripto**: Argumen mandiri 15 spesialis dipimpin Grand Master Vance dan bar distribusi konsensus suara. | `TradingCouncilService.get_crypto_council_arguments()` | `CryptoCouncilArgumentsResponse` |
| `POST` | `/api/v1/crypto/council/debate` | `symbol` (str), `catalyst` (str), `timeframe` (str), `engine` (str) | **Debat Kripto Hermes :8642**: Putusan resmi Grand Master Vance, volatilitas dollar 2-fase, dan playbook eksekusi SMC. | `TradingCouncilService.conduct_crypto_debate()` | `CryptoCouncilDebateResponse` |
| `GET` | `/api/v1/crypto/macro-transmission` | - | **Matriks Transmisi Makro-Kripto**: Sensitivitas historis volatilitas BTC terhadap kejutan data AS (CPI, NFP, Suku Bunga Fed) & 3-Tier Outcome. | `CryptoService.get_macro_to_crypto_transmission()` | `MacroTransmissionResponse` |

---

### ⏱️ 3. Otomasi Cron Job 5 Menit (Autonomous Whale Monitor)

Sistem menjalankan pemantauan transaksi on-chain otomatis di latar belakang melalui APScheduler:

- **Schedule ID:** `whale_big_transactions_monitor`
- **Interval:** Cron setiap 5 menit (`minute='*/5'`)
- **Fungsi Runner:** `scheduled_whale_big_transactions_monitor()` -> `CryptoScreenerService.detect_and_dispatch_new_big_whale_transactions(min_amount_usd=100000.0)`
- **Deduplikasi (Zero-Spam):** Menggunakan Redis Set `cache:whale:signals:dispatched_ids` (TTL 48 jam). Transaksi yang sama dilarang disiarkan dua kali.
- **Saluran Otomatis:** WhatsApp (WAHA), Telegram Bot API, Discord Webhook, dan Website Feed (PostgreSQL Audit Trail).

---

## 🛡️ 4. Isolasi Grup Siaran & Dynamic Multichannel Routing Registry

Untuk menjaga segmentasi komunitas, mencegah *cross-domain noise*, serta memungkinkan penambahan target siaran (multi-group) tanpa batas:

### Matriks Perutean Grup & Kanal:
| Domain Siaran | WhatsApp Group Key | Target ID Default | Telegram Key | Discord Webhook Key |
| :--- | :--- | :--- | :--- | :--- |
| **Crypto & Whales** | `BROADCAST_CHAT_ID_CRYPTO` | *Dedicated Crypto Group* (`120363xxxxxx@g.us`) | `TELEGRAM_CHAT_ID_CRYPTO` | `DISCORD_WEBHOOK_URL_CRYPTO` |
| **Emas Fisik (XAU)** | `BROADCAST_CHAT_ID_XAU` | *Dedicated Gold Group* (`120363xxxxxx@g.us`) | `TELEGRAM_CHAT_ID_GOLD` | `DISCORD_WEBHOOK_URL_GOLD` |
| **Komoditas Global** | `BROADCAST_CHAT_ID_COMMODITY` | *Dedicated Commodity Group* (`120363xxxxxx@g.us`) | `TELEGRAM_CHAT_ID_MACRO` | `DISCORD_WEBHOOK_URL_MACRO` |
| **Ternak Saham News** | `BROADCAST_CHAT_ID_TERNAK_NEWS` | `120363410893963015@g.us` | `TELEGRAM_CHAT_ID_MACRO` | `DISCORD_WEBHOOK_URL_MACRO` |
| **IDX (Saham Indo)** | `BROADCAST_CHAT_ID` | `120363413148121187@g.us` | `TELEGRAM_CHAT_ID_IDX` | `DISCORD_WEBHOOK_URL_IDX` |
| **US (Wall Street)** | `BROADCAST_CHAT_ID_SP500` | `120363433329604841@g.us` | `TELEGRAM_CHAT_ID_US` | `DISCORD_WEBHOOK_URL_SP500` |

### Invarian Multi-Target & Zero Cross-Domain Leakage:
1. **Multi-Target per Channel:** Setiap platform dapat menampung array dari banyak grup WhatsApp, channel Telegram, maupun webhook Discord sekaligus (disiarkan paralel via `asyncio.gather`).
2. **Zero Cross-Domain Leakage:** Siaran alert Crypto, XAU, dan Commodity **DILARANG KERAS** masuk ke grup `Ternak Saham Community`, `Intel IDX AI`, maupun `Intel US AI`.
3. **Konfigurasi Terpadu via `BROADCAST_CHANNELS_CONFIG` di `.env`:**
   ```bash
   BROADCAST_CHANNELS_CONFIG='{
     "xau": {
       "whatsapp": ["120363xxxxxx@g.us", "120363yyyyyy@g.us"],
       "telegram": ["-1001234567890"],
       "discord": ["https://discord.com/api/webhooks/..."]
     },
     "commodity": {
       "whatsapp": ["120363zzzzzz@g.us"]
     },
     "crypto": {
       "whatsapp": ["120363aaaaaa@g.us"]
     }
   }'
   ```

---

## 📱 5. Visual Dashboard, QR Scanner & Live Configurator

Kelola tautan WhatsApp Web dan atur seluruh tujuan grup siaran langsung melalui browser:

1. **Buka Visual Dashboard:**
   Akses browser ke: **[http://localhost:8045/api/v1/broadcast/config/view](http://localhost:8045/api/v1/broadcast/config/view)**
   *(Atau view QR saja di [http://localhost:8045/api/v1/waha/qr/view](http://localhost:8045/api/v1/waha/qr/view))*.
2. **Tautkan WhatsApp via QR:**
   Jika status `SCAN_QR_CODE`, buka WhatsApp di HP > **Perangkat Tertaut** > **Tautkan Perangkat** > Pindai QR di layar. Halaman otomatis refresh setiap 6 detik.
3. **Pilih Grup Aktif:**
   Panel kanan menampilkan seluruh grup WhatsApp yang terdeteksi dengan tombol **📋 Salin ID**.
4. **Atur & Simpan Konfigurasi:**
   Isi form grup WhatsApp (bisa multi-grup dengan koma), Telegram, dan Discord untuk setiap kategori. Klik **💾 Simpan Semua Konfigurasi**. Pengaturan langsung aktif seketika tanpa perlu restart kontainer!
5. **Uji Siaran:**
   Klik tombol **🚀 Test Send** pada kategori yang ingin diuji untuk melihat hasil responnya secara instan.

---

## 🏛️ 6. 15 AI Specialist Trading Council & Macro Endpoints (`/api/v1/macro/council/*` & `/api/v1/xau/council/*`)

Layanan dewan trading institusional berbasis 15 AI Specialist Desks yang dipimpin oleh **Grand Master Vance (50-Yr Master Trader)** untuk analisis fundamental komprehensif bagi trader Spot Gold (XAU/USD) dan Makroekonomi Dunia.

### Matriks Endpoint Dewan Trading:

| Method | Endpoint | Query / Body Params | Fungsi & Tujuan Utama | Mesin & Sumber Data | Response Schema |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/macro/calendar`<br>*(Alias: `/api/v1/xau/calendar`)* | `country` (USD, EUR, GBP, dll.), `impact` (1-3), `date_from`, `date_to`, `date_exact`, `category`, `query` | **Kalender Berita Ekonomi 2+ Tahun**: Jadwal rilis berita global (masa lalu, hari ini, mendatang hingga akhir 2027) lengkap dengan strip navigator mingguan (Ekonomi, Earnings, Dividen, IPO). | Data Masa Lalu: AI Prompt Cache (<10ms).<br>Data Terkini: TradingView News Scraper. | `EconomicCalendarResponse` |
| `GET` | `/api/v1/macro/council/arguments`<br>*(Alias: `/api/v1/xau/council/arguments`)* | `catalyst` (str, default: NFP), `event_date` (str, opt) | **15 Meja Spesialis & Bar Suara Konsensus**: Menampilkan 15 sudut pandang independen (Macro Hawk, Geopolitik, SMC, Cadangan PBoC, COT, dll.), conviction rate (70-96%), dampak Pips, dan bar konsensus voting dewan. | 15 Desks Model + Korelasi Breaking News TradingView. | `CouncilArgumentsResponse` |
| `POST` | `/api/v1/macro/council/what-if`<br>*(Alias: `/api/v1/xau/council/what-if`)* | `catalyst` (str), `previous` (str), `consensus` (str), `unit` (str) | **Simulasi Skenario 3-Tier What-If**: Memetakan 3 kemungkinan hasil rilis data (Tier 1: Hot Surprise, Tier 2: In-Line Choppy, Tier 3: Cool Miss) ke dalam target rentang Pips dan taktik Order Flow SMC. | Institutional Quant Volatility Engine (Pips & SMC). | `WhatIfMatrixResponse` |
| `POST` | `/api/v1/macro/council/debate`<br>*(Alias: `/api/v1/xau/council/debate`)* | `catalyst`, `news_time`, `previous`, `consensus`, `yield_dxy`, `geopolitics`, `trader_notes` | **Putusan Resmi Dewan & Grand Master Vance**: Deliberasi mendalam menghasilkan rekomendasi terstruktur (`🎯 Rekomendasi : <KELAS>`), volatilitas 2-fase Pips (Knee-Jerk 0-15m vs Absorption 15m-4h), dan taktik SMC. | **Hermes Agent Gateway (:8642)** dengan Calibrated Simulation Fallback. | `CouncilDebateResponse` |
| `POST` | `/api/v1/macro/council/vault/analyze`<br>*(Alias: `/api/v1/xau/council/vault/analyze`)* | `news_name`, `tier`, `actual`, `forecast`, `previous` | **Analisis Parsial Single-News di Vault**: Mengukur bias arah dan estimasi dampak pips awal dari 1 berita secara terisolasi sebelum digabungkan ke klaster multi-news. | Rule-based Vault Analytics. | `SingleNewsVaultResponse` |
| `POST` | `/api/v1/macro/council/cascade`<br>*(Alias: `/api/v1/xau/council/cascade`)* | `news_items` (list of news), `yield_dxy`, `geopolitics` | **Arbitrase Konflik Multi-News Simultan**: Menyelesaikan benturan arah ketika 2 hingga 4 berita berdampak tinggi rilis bersamaan (split-data) menggunakan hierarki makro Vance. | **Hermes Agent Gateway (:8642)** dengan Calibrated Simulation Fallback. | `CascadeDebateResponse` |

---

## 🔒 7. Prinsip Invarian & Zero-Logic Routing

1. **Router Layer (`app/routers/crypto.py` & `app/routers/xau.py`):**
   - Menjalankan Zero-Logic: Murni validasi request model, pemanggilan service 1 baris, dan penanganan HTTP Exception.
2. **Dual Schema Output:**
   - Seluruh endpoint analitik (`/api/v1/xau` dan `/api/v1/crypto/btc`) menghasilkan payload JSON lengkap sekaligus atribut `social_text` siap siar format WhatsApp / Telegram.
3. **Format Rekomendasi Baku:**
   - Format headline rekomendasi investasi: `🎯 Rekomendasi : <KELAS_BERSIH>` (contoh: `BUY`, `STRONG BUY AKUMULASI`, `HOLD WATCH`, `AVOID`) tanpa tag teknikal atau underscore.

