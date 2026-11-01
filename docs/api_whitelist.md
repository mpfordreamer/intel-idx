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
| `GET` | `/api/v1/idx/sectors` | Status rekomendasi, stance, skor, dan katalis 11 sektor resmi BEI | `SectorIntelligenceService.get_latest_recommendations("idx")` |
| `GET` | `/api/v1/idx/stocks/{ticker}` | **All-in-One**: Profil emiten, kepemilikan konglomerat, skor Piotroski F-Score (0-9), Altman Z-Score, Buffett Moat, Lynch GARP, dan `social_text` | `IDXStockService.get_stock_detail(ticker)` |
| `GET` | `/api/v1/idx/stocks` | Pencarian multi-kriteria 955 emiten (`?q=...`), pohon konglomerasi (`?view=conglomerates`), atau statistik pasar (`?view=stats`) | `IDXStockService.search_stocks(query, view, limit)` |
| `GET` | `/api/v1/idx/news` | Feed berita keterbukaan informasi dan aksi korporasi bursa domestik | `IDXStockService.get_news()` |

---

### 🇺🇸 2. Saham Amerika & Wall Street (`/api/v1/us`)

| Method | Endpoint | Fungsi | Service Boundary |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/us/sectors` | Rekomendasi sektor bursa Wall Street & benchmark ETF (Mega-Tech, Semis, S&P 500) | `SectorIntelligenceService.get_latest_recommendations("sp500")` |
| `GET` | `/api/v1/us/stocks/{ticker}` | **All-in-One**: Valuasi Wall Street (Forward P/E, PEG ratio, FCF yield, Buffett Moat, Lynch GARP, S&P 500 metadata) dan `social_text` | `USStockService.get_stock_detail(ticker)` |
| `GET` | `/api/v1/us/stocks` | Pencarian multi-kriteria 503 saham konstituen S&P 500 (`?q=...`, `?sector=...`) dari `backend/rag/us.csv` | `USStockService.search_stocks(query, sector, limit)` |
| `GET` | `/api/v1/us/news` | Feed berita pasar Wall Street, earnings release, dan sentimen sektor | `USStockService.get_news()` |

---

### 🌍 3. Makro Global & Komoditas Dunia (`/api/v1/macro`)

| Method | Endpoint | Fungsi | Service Boundary |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/macro/overview` | **Dashboard Terpadu**: Emas Spot, Bitcoin, 12 harga komoditas fisik dunia, dan Top Gainers/Losers dalam JSON dan `social_text` | `MacroService.get_overview(session)` |
| `GET` | `/api/v1/macro/commodities/{key}` | Analisis mendalam 1 komoditas spesifik (`tin`, `gold`, `crude_oil`, `copper`, dll.) beserta berita pendukungnya | `MacroService.get_commodity_detail(key)` |
| `GET` | `/api/v1/macro/news` | Feed berita makroekonomi global (The Fed, CPI, DXY, tarif Trump, energi) | `MacroService.get_news()` |

---

### 🟠 4. Bitcoin Intelligence (`/api/v1/btc`)

| Method | Endpoint | Fungsi | Service Boundary |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/btc` | **All-in-One**: Siklus Halving ke-4 (fase & sisa hari), aliran Spot ETF Wall Street ($IBIT, $FBTC), likuiditas M2 dunia, level teknikal Pivot S/R SMC, dan `social_text` | `CryptoIntelligenceService.get_bitcoin_intelligence()` |
| `GET` | `/api/v1/btc/news` | Feed berita pasar Bitcoin, regulasi crypto, dan arus likuiditas institusi | `CryptoIntelligenceService.get_news()` |

---

### 🟡 5. Emas Fisik & Logam Mulia (`/api/v1/xau`)

| Method | Endpoint | Fungsi | Service Boundary |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/xau` | **All-in-One**: Harga Emas Spot (XAU/USD), 4 pendorong makro (TIPS 10Y real yield, DXY, cadangan bank sentral, lantai biaya AISC), rekomendasi ETF Emas US (skema flat sederhana: `$GLD`, `$IAU`, `$GDX`), saham tambang BEI (`ANTM`, `BRMS`, `MDKA`), dan `social_text` | `XAUService.get_gold_intelligence()` |
| `GET` | `/api/v1/xau/news` | Feed berita pergerakan emas dunia, akumulasi devisa bank sentral, dan lelang US Treasury | `XAUService.get_news()` |

---

### 🤖 6. AI Multi-Persona dengan AUTO_HERMES & Memori (`/api/v1/ai`)

| Method | Endpoint | Fungsi | Service Boundary |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/ai/chat` | Konsultasi pasar modal multi-persona dengan perutean otomatis (`persona="AUTO_HERMES"`), memori percakapan berulang (Redis + PostgreSQL context learning memory), prompt 9-pilar, dan antislop filter | `ChatAgentService.handle_chat_request(request)` |
| `GET` | `/api/v1/ai/personas` | Katalog persona ahli AI (Warren Buffett, Peter Lynch, Jerome Powell, The Fed Desk, Trader Veteran 30 Tahun, Trader Ahli SMC, Customer Service, dan AUTO_HERMES) | `ChatAgentService.get_available_personas()` |

---

### ⚙️ 7. Operasional Sistem, Pindai QR WAHA & Webhook

| Method | Endpoint | Fungsi | Keterangan |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/waha/{session_id}/qr` | Pindai QR Code WhatsApp multi-user langsung dari menu *Perangkat Tertaut* WhatsApp | Mengembalikan data URI gambar QR Code untuk frontend UI |
| `GET` | `/api/v1/waha/{session_id}/status` | Cek status koneksi sesi WhatsApp (`WORKING`, `SCAN_QR_CODE`, `OFFLINE`) | Skalabilitas multi-tenant / multi-session |
| `POST` | `/api/v1/monitor` | Pemicu manual pengumpulan berita dan pipeline AI (dilindungi `X-Api-Key`) | Memproses aksi korporasi baru |
| `GET` | `/api/v1/events` | Histori 50 event bursa teranalisis terbaru | Digunakan pada dashboard web demo |
| `POST` | `/webhook/waha` | Webhook penerima pesan masuk interaktif dari kontainer WAHA (`/cek`, `/summary`) | Integrasi WhatsApp bot |
| `GET` | `/health` & `/metrics` | Liveness probe aktif PostgreSQL (`SELECT 1`) dan metrik sistem | Kubernetes & Docker healthcheck |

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
