# 📋 Master API Whitelist — IDX-Intel AI & Global Markets

> **Arsitektur Baku:** Controller - Service - Repository Pattern  
> **Prinsip Utama:** *Zero-Logic* pada Controller, skema ganda (*Dual Schema Output*: JSON bersih + `social_text` siap siar WhatsApp/Telegram), perutean mandiri `AUTO_HERMES`, dan *multi-user session scalability*.

---

## 🏛️ 1. Invarian Arsitektur & Aturan Sistem

1. **Router / Controller Layer (`app/routers/`):**
   - Murni pendefinisian rute HTTP (`@router.get` / `@router.post`).
   - Dilarang keras ada kalkulasi matematis, pengondisian bisnis, perulangan pemfilteran data, atau pemanggilan SQL/ORM langsung.
   - Panggilan didelegasikan 1 baris ke fungsi Service terkait (`return await service.method(...)`).
2. **Service Layer (`app/services/`):**
   - Menjadi boundary logika bisnis terpadu: `IDXStockService`, `USStockService`, `CryptoIntelligenceService`, `XAUService`, `MacroService`, `ChatAgentService`, dan `SectorIntelligenceService`.
3. **Format Rekomendasi Baku (Non-Teknikal):**
   - Format headline: `🎯 Rekomendasi : <KELAS_BERSIH>` (contoh: `🎯 Rekomendasi : STRONG BUY AKUMULASI`, `🎯 Rekomendasi : BUY`, `🎯 Rekomendasi : HOLD WATCH`, `🎯 Rekomendasi : AVOID`).
   - Teks klasifikasi tidak menggunakan garis bawah (contoh: `KONGLO MOVE`, bukan `KONGLO_MOVE`).
4. **Format Output Ganda (*Dual Schema Output*):**
   - Setiap endpoint menghasilkan data JSON terstruktur untuk konsumsi aplikasi web/mobile.
   - Setiap endpoint menyediakan atribut `social_text` (dan alias `formatted_social_text`) yang siap dikirim langsung ke WhatsApp atau Telegram.

---

## 🚀 2. Taksonomi Endpoint Kanonikal

### 🇮🇩 1. Saham & Sektor Indonesia (`/api/v1/idx`)

| Method | Endpoint | Fungsi | Service Boundary |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/idx/indices` | Tabel benchmark global untuk view IHSG; returns calendar/session, SMA50/200, provenance dan coverage | `MarketOverviewService.get_indices_overview(...)` |
| `GET` | `/api/v1/idx/stocks/movers` | Top10 gainers/losers dari eligible snapshot common stocks IDX, bukan grid pagination; coverage partial dilabel | `MarketOverviewService.get_stock_movers("idx", ...)` |
| `GET` | `/api/v1/idx/sectors` | Status rekomendasi, stance, skor, dan katalis 11 sektor resmi BEI | `SectorIntelligenceService.get_latest_recommendations("idx")` |
| `GET` | `/api/v1/idx/stocks/{ticker}` | **All-in-One**: Profil emiten, kepemilikan konglomerat, skor Piotroski F-Score (0-9), Altman Z-Score, Buffett Moat, Lynch GARP, dan `social_text` | `IDXStockService.get_stock_detail(ticker)` |
| `GET` | `/api/v1/idx/stocks` | Pencarian multi-kriteria 955 emiten (`?q=...`), pohon konglomerasi (`?view=conglomerates`), atau statistik pasar (`?view=stats`) | `IDXStockService.search_stocks(query, view, limit)` |
| `GET` | `/api/v1/idx/news` | Feed berita keterbukaan informasi dan aksi korporasi bursa domestik | `IDXStockService.get_news()` |
| `GET` | `/api/v1/idx/broker-analysis` | Standalone Broker Analysis Suite (`activity`, `transaction`, `stock`) dengan 4-Quadrant Scatter & Bandar Detector | `BrokerAnalysisService.get_analysis(...)` |
| `POST` | `/api/v1/idx/broker-analysis/import` | Impor snapshot CSV/JSON Broker Summary ke PostgreSQL | `BrokerAnalysisService.import_user_snapshot(...)` |
| `POST` | `/api/v1/idx/broker-analysis/save` | Simpan bookmark & catatan snapshot Broker Summary ke PostgreSQL | `BrokerAnalysisService.save_snapshot_bookmark(...)` |
| `GET` | `/api/v1/idx/broker-analysis/saved` | Daftar seluruh snapshot Broker Summary tersimpan | `BrokerAnalysisService.list_saved_snapshots()` |
| `GET` | `/api/v1/idx/broker-analysis/export` | Unduh snapshot Broker Summary dalam format CSV atau JSON | `BrokerAnalysisService.export_snapshot(...)` |

---

### 🇺🇸 2. Saham Amerika & Wall Street (`/api/v1/us`)

| Method | Endpoint | Fungsi | Service Boundary |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/us/indices` | Benchmark global untuk view US; menggunakan service/cache yang sama dengan IDX indices | `MarketOverviewService.get_indices_overview(...)` |
| `GET` | `/api/v1/us/stocks/movers` | Top10 gainers/losers dari snapshot yang dicocokkan ke CSV S&P 500 lokal; bukan seluruh saham US | `MarketOverviewService.get_stock_movers("us", ...)` |
| `GET` | `/api/v1/us/sectors` | Rekomendasi sektor bursa Wall Street & benchmark ETF (Mega-Tech, Semis, S&P 500) | `SectorIntelligenceService.get_latest_recommendations("sp500")` |
| `GET` | `/api/v1/us/stocks/{ticker}` | **All-in-One**: Valuasi Wall Street (Forward P/E, PEG ratio, FCF yield, Buffett Moat, Lynch GARP, S&P 500 metadata) dan `social_text` | `USStockService.get_stock_detail(ticker)` |
| `GET` | `/api/v1/us/stocks` | Pencarian multi-kriteria 503 saham konstituen S&P 500 (`?q=...`, `?sector=...`) dari `backend/rag/us.csv` | `USStockService.search_stocks(query, sector, limit)` |
| `GET` | `/api/v1/us/news` | Feed berita pasar Wall Street, earnings release, dan sentimen sektor | `USStockService.get_news()` |

---

### 🌍 3. Makro Global & Komoditas Dunia (`/api/v1/macro`)

| Method | Endpoint | Fungsi | Service Boundary |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/macro/forex` | Sepuluh pasangan forex: quote/daily history Yahoo, returns, sparkline30d dan range52w; source snapshot, bukan streaming tick | `MarketOverviewService.get_forex_overview(...)` |
| `GET` | `/api/v1/macro/overview` | **Dashboard Terpadu**: Emas Spot, Bitcoin, 12 harga komoditas fisik dunia, dan Top Gainers/Losers dalam JSON dan `social_text` | `MacroService.get_overview(session)` |
| `GET` | `/api/v1/macro/commodities/{key}` | Analisis mendalam 1 komoditas spesifik (`tin`, `gold`, `crude_oil`, `copper`, dll.) beserta berita pendukungnya | `MacroService.get_commodity_detail(key)` |
| `GET` | `/api/v1/macro/news` | Feed berita makroekonomi global (The Fed, CPI, DXY, tarif Trump, energi) | `MacroService.get_news()` |

---

### 🪙 4. Crypto Intelligence & WhaleAlpha Screener (`/api/v1/crypto`)

| Method | Endpoint | Query / Path Params | Deskripsi & Fungsi | Service Boundary | Output Schema |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/crypto/screener` | `min_win_rate` (float: 75.0), `max_drawdown` (float: 10.0), `chain` (str, opt), `strategy` (str, opt), `search` (str, opt), `anti_wash_trading` (bool: true) | **WhaleAlpha Institutional Screener**: Menyaring dompet whale institusi dengan kontrol risiko ketat (Win Rate $\ge 75\%$, Max Drawdown $\le 10\%$, Multi-chain: ETH, SOL, ARB, BASE), Alpha Score (0-100), dan verifikasi anti-wash trading. | `CryptoScreenerService.get_screener_whales()` | `CryptoScreenerResponse` |
| `GET` | `/api/v1/crypto/screener/{whale_id}` | `whale_id` (str, required) | **Deep Whale Dossier**: Rasio finansial hedge-fund (Sharpe > 2.5, Sortino, Calmar), kurva ekuitas 90-hari vs benchmark BTC & ETH, underwater drawdown dari ATH, 12-month PnL heatmap (Jan-Des), dan closed trades lengkap dengan Tx Hash. | `CryptoScreenerService.get_whale_detail()` | `WhaleDetailResponse` |
| `GET` | `/api/v1/crypto/signals` | - | **Live Whale Signals Stream**: Real-time institutional BUY/SELL signals stream across active chains (deteksi eksekusi swap besar nominal $\ge \$100\text{k}$). | `CryptoScreenerService.get_live_signals()` | `list[LiveWhaleSignal]` |
| `GET` | `/api/v1/crypto/btc` | - | **All-in-One Bitcoin Intelligence**: Siklus Halving ke-4 (fase & sisa hari), aliran dana harian ETF Spot Wall Street ($IBIT, $FBTC), likuiditas M2 dunia, level teknikal Pivot S/R SMC, dan `social_text`. | `CryptoIntelligenceService.get_bitcoin_intelligence()` | `BitcoinFundamentalData` (Dual Schema + `social_text`) |
| `GET` | `/api/v1/crypto/btc/news` | - | Real-time Bitcoin, crypto market, and ETF inflow news feed. | `CryptoIntelligenceService.get_news()` | `dict[str, list[SectorNewsItem]]` |
| `GET` | `/api/v1/crypto/btc/forensics` | `context` (str, opt), `engine` (str, opt: 'hermes'/'langgraph') | Deep Bitcoin macro forensic synthesis via Dual-Engine Architecture (Hermes cognitive agent vs LangGraph deterministic). | `EngineOrchestrator.execute_btc_forensics()` | `MacroForensicSynthesisResponse` |
| `GET` | `/api/v1/crypto/btc/analysis` | `engine` (str, opt), `agent` (str, opt) | Fast selector alias for Bitcoin forensics engine. | `EngineOrchestrator.execute_btc_forensics()` | `MacroForensicSynthesisResponse` |
| `POST` | `/api/v1/crypto/screener/broadcast` | `channel` (str, default 'all'), `target` (str, opt), `whale_id` (str, opt), `chain` (str, opt) | **WhaleAlpha Radar Multi-Channel Broadcast**: Siaran ringkasan radar institusional whale ke WhatsApp, Telegram, Discord, dan Website. | `BroadcastService.broadcast_multichannel()` | `BroadcastMultichannelResponse` |
| `POST` | `/api/v1/crypto/signals/broadcast` | `channel` (str, default 'all'), `target` (str, opt), `min_amount_usd` (float: 100000.0) | **Big Whale Transaction Alert Broadcast**: Siaran alert instan on-demand untuk transaksi besar whale $\ge \$100\text{k}$. (Juga dijalankan otomatis via Cron setiap 5 menit). | `BroadcastService.broadcast_multichannel()` | `BroadcastMultichannelResponse` |
| `POST` | `/api/v1/crypto/btc/broadcast` | `channel` (str, default 'all'), `target` (str, opt) | Multi-channel broadcast dispatch for Bitcoin cycle report (WhatsApp, Telegram, Discord, Web). | `BroadcastService.broadcast_multichannel()` | `BroadcastMultichannelResponse` |

---

### 🟡 5. Emas Fisik & Logam Mulia (`/api/v1/xau`)

| Method | Endpoint | Query / Path Params | Deskripsi & Fungsi | Service Boundary | Output Schema |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/xau` | - | **All-in-One Gold Intelligence**: Harga spot XAU/USD, 4 pendorong makro (TIPS 10Y real yield, DXY, devisa emas bank sentral, lantai biaya AISC), proksi ETF US (`$GLD`, `$IAU`), saham tambang BEI (`ANTM`, `BRMS`, `MDKA`), dan `social_text` siap siar WhatsApp. | `XAUService.get_gold_intelligence()` | `XAUUSDFundamentalData` (Dual Schema + `social_text`) |
| `GET` | `/api/v1/xau/news` | - | Real-time bullion and precious metals news headlines feed. | `XAUService.get_news()` | `dict[str, list[SectorNewsItem]]` |
| `GET` | `/api/v1/xau/forensics` | `context` (str, opt), `engine` (str, opt: 'hermes'/'langgraph') | Deep cross-asset macro synthesis via Dual-Engine Architecture (Hermes deep dossier vs LangGraph deterministic). | `EngineOrchestrator.execute_xau_forensics()` | `MacroForensicSynthesisResponse` |
| `GET` | `/api/v1/xau/analysis` | `engine` (str, opt), `agent` (str, opt) | Fast selector alias for Gold forensics engine. | `EngineOrchestrator.execute_xau_forensics()` | `MacroForensicSynthesisResponse` |
| `POST` | `/api/v1/xau/broadcast` | `channel` (str, default 'all'), `target` (str, opt) | Multi-channel broadcast dispatch (WhatsApp, Telegram, Discord, Web). | `BroadcastService.broadcast_multichannel()` | `BroadcastMultichannelResponse` |

---

### 🤖 6. AI Multi-Persona dengan AUTO_HERMES & Memori (`/api/v1/ai`)

| Method | Endpoint | Fungsi | Service Boundary |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/ai/chat` | Konsultasi pasar modal multi-persona dengan perutean otomatis (`persona="AUTO_HERMES"`), memori percakapan berulang (Redis + PostgreSQL context learning memory), prompt 9-pilar, dan antislop filter | `ChatAgentService.handle_chat_request(request)` |
| `GET` | `/api/v1/ai/personas` | Katalog persona ahli AI (Warren Buffett, Peter Lynch, Jerome Powell, The Fed Desk, Trader Veteran 30 Tahun, Trader Ahli SMC, Customer Service, dan AUTO_HERMES) | `ChatAgentService.get_available_personas()` |

---

### ⚙️ 7. Operasional Sistem, Pindai QR WAHA, Multi-Channel Config & Webhook

| Method | Endpoint | Fungsi | Keterangan |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/broadcast/config/view` | **Visual Broadcast Configurator & QR Dashboard** | Buka di browser untuk memindai QR, melihat grup terdeteksi, & mengedit multi-grup XAU/Commodity/Crypto/Saham |
| `GET` | `/api/v1/broadcast/config` | Mengambil status koneksi WAHA, daftar grup aktif, dan mapping target broadcast saat ini | Output JSON terstruktur |
| `POST` | `/api/v1/broadcast/config` | Memperbarui mapping routing broadcast secara dinamis (tanpa perlu restart kontainer) | Disimpan persisten di Redis & disk cache |
| `POST` | `/api/v1/macro/commodities/broadcast` | Siaran intelijen 12 komoditas fisik dunia ke grup khusus Komoditas | Terisolasi mutlak dari grup Ternak Saham |
| `GET` | `/api/v1/waha/qr` | Pindai QR Code WhatsApp multi-user langsung dari menu *Perangkat Tertaut* WhatsApp | Mengembalikan data URI gambar QR Code untuk frontend UI |
| `GET` | `/api/v1/waha/qr/view` | Visual QR Scanner HTML page dengan auto-refresh setiap 6 detik | Buka langsung di browser untuk menautkan perangkat WhatsApp |
| `GET` | `/api/v1/waha/status` | Cek status koneksi sesi WhatsApp (`WORKING`, `SCAN_QR_CODE`, `OFFLINE`) | Skalabilitas multi-tenant / multi-session |
| `GET` | `/api/v1/waha/chats` | Daftar seluruh chat & grup WhatsApp aktif beserta Group ID (`@g.us`) | Memudahkan penemuan Group ID untuk disalin ke konfigurasi |
| `POST` | `/api/v1/monitor` | Pemicu manual pengumpulan berita dan pipeline AI (dilindungi `X-Api-Key`) | Memproses aksi korporasi baru |
| `GET` | `/api/v1/events` | Histori 50 event bursa teranalisis terbaru | Digunakan pada dashboard web demo |
| `POST` | `/webhook/waha` | Webhook penerima pesan masuk interaktif dari kontainer WAHA (`/cek`, `/summary`) | Integrasi WhatsApp bot |
| `GET` | `/health` & `/metrics` | Liveness probe aktif PostgreSQL (`SELECT 1`) dan metrik sistem | Kubernetes & Docker healthcheck |

---

### ⚡ 8. Real-Time Streaming (WebSocket) & Multi-Timeframe Chart

| Method | Endpoint | Protokol | Fungsi & Spesifikasi |
| :--- | :--- | :--- | :--- |
| `WS` | `/ws/market-stream` | Full Duplex WebSocket (RFC 6455) | Siaran tick data real-time setiap **1 detik** untuk IHSG, S&P 500, BTC, dan XAU. Mendukung subscription `{"action": "subscribe", "assets": [...]}` dan heartbeat `ping/pong`. |
| `GET` | `/api/v1/macro/charts/{ticker}` | REST (HTTP JSON) | Chart multi-timeframe; optional `market=index|forex|idx|us` dan `strict_data=true` menolak generated/baseline data. Strict response menambah `volume_points` bertimestamp yang tidak bergantung pada kelengkapan OHLC; volume nullable dan `volume_kind/unit/source` membedakan shares, base asset, contracts dan unavailable. |
| `GET` | `/api/v1/macro/barometer` | REST (HTTP JSON) | Snapshot real-time 4 aset barometer langsung dari PostgreSQL `realtime_market_quotes`. |
| `GET` | `/api/v1/macro/advisor/rl-metrics` | REST (HTTP JSON) | Dashboard metrik evaluasi Hybrid RL (Brier Score, Rank IC, Sortino, Max DD, Rule Lift, Status Shrinkage Hedge). |

---

### 8a. Kontrak panel performance, movers dan indikator Volume

- Lima endpoint panel di atas menerima `force_refresh` boolean; stock panel menjadi milik router IDX/US, bukan endpoint baru dalam Macro. Literal `/stocks/movers` didaftarkan sebelum wildcard ticker. Existing routes tetap tersedia.
- Overview memakai envelope `rows`, sedangkan movers memakai `market/gainers/losers`. Metadata `source/fetched_at/as_of/availability/error/coverage` disertakan; `availability` adalah `available|partial|stale|unavailable`. Cache tidak memperbarui source timestamp saat data lama disajikan. Baris menyertakan timezone sumber yang tervalidasi atau null; waktu tampilan tidak mengubah kalender perhitungan exchange.
- Quote, daily history, return, OHLC, volume, range52W dan ranking tidak memakai hardcoded/dummy values. Symbol/name/precision adalah registry instrumen, bukan seed harga. Missing period/volume berbeda dari nol.
- Forex berasal dari Yahoo Finance chart v8, melalui existing backend HTTP client/cache/pacing. Harga terakhir memakai metadata provider; returns memakai actual daily-session baselines, sparkline memakai 30 hari kalender. Snapshot/cache server 300 detik bukan feed forex tick-by-tick atau jaminan tanpa delay/SLA. Restriction/429 menghasilkan stale/unavailable, bukan request spam atau numeric fallback.
- IDX ranking mengikuti received common-stock snapshot dan menyatakan coverage bila truncated. US ranking hanya memakai symbols CSV S&P500 lokal yang benar-benar matched; tidak menjamin CSV adalah constituent resmi paling mutakhir. Maksimal10 setiap arah dan maksimal20 selected-symbol histories; tidak padding jika data kurang.
- Valid request dengan data source gagal dapat mengembalikan200 berlabel unavailable/partial. Invalid query422, unexpected internal error500; CSV US missing/empty503, tanpa fallback seluruh US. Authentication/rate policy existing tetap berlaku.
- UI Volume adalah toggle optional default OFF seperti RSI/BB, memakai histogram pada sub-pane/y-scale terpisah dengan X/time yang sama dengan harga. Klik/Enter/Space selalu toggle, termasuk saat loading/unavailable; action ini tidak memulai provider request. ON menampilkan histogram asli atau pesan loading/error/unavailable, OFF menghapus pane. Volume hanya dirender sekali pada primary chart column, termasuk saat ada right-panel. Shares/base asset/contracts tidak dicampur. Price Binance pada strict chart tetap berquote USDT, tanpa konversi fiat USD. PAXG volume dilabel unit base asset, bukan ounce emas; Yahoo FX/index tidak diberi unit/tick volume secara tebakan. Volume unavailable tidak diganti dengan market cap, `volume_24h` atau jumlah WebSocket pesan.
- Strict response menambah `volume_points: [{time, volume, end_time?, source_bar_count?}]`, independent dari OHLC: close-only price tidak dibuatkan candles palsu dan tetap mempertahankan volume sumber bertimestamp. `time` adalah epoch seconds sumber; finite nonnegative `volume` mempertahankan zero, missing/invalid tetap null. Agregasi memakai volume dari final price-candle groups; close-only memakai observasi line-price sebenarnya. Unit/source metadata tetap authoritative, timestamp yang tidak cocok tidak diinterpolasi, dan VWMA tetap memerlukan OHLC candles dengan volume lengkap.
- Strict client cache memakai namespace `real-v2` dan menyimpan candles/volume_points/source/volume metadata tanpa IndexedDB migration atau penghapusan user data. Old API response tanpa field baru boleh fallback ke genuine candle volume; explicit empty `volume_points: []` tidak ditimpa fallback. Genuine flat data tetap valid. Agregasi contiguous OHLCV mempertahankan interval coverage dan missing values; sampled bars tidak diklaim sebagai total interval.
- Unit/negative fixtures dan manual API/UI command hand-off berada dalam implementation plan; belum merupakan klaim live-provider availability atau hasil runtime.

### 🌐 9. Katalog Sumber Data Terbuka (Open-Source / Free Data Provenance)

| Provider / Platform | Endpoint Sumber Data | Ticker yang Dilayani | Kebijakan Biaya / Limit | Keterangan |
| :--- | :--- | :--- | :--- | :--- |
| **Binance Public Stream & REST** | `wss://stream.binance.com:9443/ws/btcusdt@ticker`<br>`https://api.binance.com/api/v3/ticker/price` | `BTC` (Bitcoin) | **100% Gratis** (Zero Auth, No Key) | Update sub-detik / 1 detik tanpa rate limit ketat |
| **Yahoo Finance Rapid v8** | `https://query1.finance.yahoo.com/v8/finance/chart/{SYMBOL}` | `^JKSE` (IHSG), `GC=F` (Gold), `^GSPC` (SPX), `{TICKER}.JK` (BEI) | **100% Gratis** (Open Public Rapid API) | Resolusi tick 1m intraday hingga 1y |
| **Finnhub Community Tier** | `https://finnhub.io/api/v1/quote?symbol={SYMBOL}` | Saham Wall Street (NVDA, AAPL, MSFT, dll.) | **100% Gratis** (Whitelisted 30 req/s) | Kuota komunitas resmi dengan Redis caching |

---

## 📑 3. Format Contoh Output Ganda (Dual Schema)

Setiap panggilan API menghasilkan JSON terstruktur serta teks siap siar:

```json
{
  "status": "success",
  "ticker": "BBCA",
  "company_name": "PT Bank Central Asia Tbk",
  "price": 10250,
  "recommendation": "BUY",
  "valuation": {
    "fair_value": 11500,
    "margin_of_safety_pct": 10.8,
    "pe_ratio": 22.4,
    "pbv_ratio": 4.65,
    "roe_pct": 21.8,
    "piotroski_f_score": 8,
    "altman_zone": "SAFE_ZONE"
  },
  "expert_analysis": {
    "buffett_moat": "WIDE_MOAT",
    "lynch_category": "STALWART",
    "peg_ratio": 1.75
  },
  "social_text": "📊 *BEDAH FUNDAMENTAL: $BBCA*\n🎯 Rekomendasi : BUY\n• Harga: Rp 10.250 | Fair Value: Rp 11.500 (Diskon 10.8%)\n• Skor Piotroski: 8/9 | Moat: WIDE MOAT\n• Katalis: Pertumbuhan CASA konsisten di atas 80%..."
}
```
