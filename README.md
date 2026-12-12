# IDX-Intel AI — Enterprise Corporate Action Intelligence Bot

Autonomous AI Agent Backend for IDX Corporate Action Intelligence & WhatsApp Alerting, built with **Python 3.11+**, **FastAPI**, **SQLAlchemy 2.0 (Async)**, **LangGraph (StateGraph)**, **Redis**, and **WAHA (WhatsApp HTTP API)**.

## Architectural Highlights
- **Strict 3-Category Classification**:
  - `BACKDOOR_LISTING`: Injeksi aset baru, perubahan kegiatan usaha drastis, reverse takeover.
  - `KONGLO_MOVE`: Akumulasi oleh Top 200 Konglomerat (Salim, Barito/Prajogo Pangestu, Bakrie, Djarum, Agung Sedayu, Panin, Chandra Asri, dll.), crossing pasar negosiasi jumbo, akuisisi PSP > 5%.
  - `IRRELEVANT`: Berita rutin tanpa pembeli konglo (dividen biasa, laporan keuangan, UMA biasa). *(Aturan Ketat: tidak memuat kriteria di atas = IRRELEVANT)*.
- **Top 200 Konglomerat Recommendation Engine**:
  - `STRONG_BUY_AKUMULASI`: Wajib apabila Top 200 Konglomerat / tokoh besar terdeteksi dalam corporate action strategis.
  - `BUY`: Aksi korporasi positif oleh investor institusi umum.
  - `HOLD_WATCH` / `AVOID`.
- **Deduplication Strategy**:
  - SHA-256 deterministic hash (`ticker + event_type + publication_date + title`) saved in PostgreSQL ACID transaction.
- **Interactive WhatsApp Commands**:
  - `/cek <TICKER>`: Cek laporan aksi korporasi terakhir emiten.
  - `/summary`: Ringkasan 5 aksi korporasi strategis terbaru.
  - `/subscribe <TICKER>` / `/unsubscribe <TICKER>`.
  - Equipped with **Rate Limiter (Throttling)** & **Redis Cache (5–10 min TTL)**.

## Getting Started

For production Docker deployments, configure `POSTGRES_PASSWORD` and any required
gateway credentials in the ignored `.dockerenv` file. PostgreSQL receives its password
directly from that file; no shared password is bundled in Compose.

### 1. Installation
```bash
pip install -e .
```

### 2. Run Database Migrations
```bash
alembic upgrade head
```

### 3. Run FastAPI Server
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8002 --reload
```

### 4. Verification
The `production` branch excludes test suites. Run maintained regression tests from
`develop` or `dev-mahesta`; production retains the frontend `check` and `build` commands.

## Documentation & Developer Integration
- **[Official API Whitelist & Developer Integration Guide](file:///c:/Users/dewam/Dokumen/Project%20AI%20and%20Website/Ternak-AI/Invest-Automation/docs/api_whitelist.md)**: Katalog lengkap seluruh endpoint REST API, level hak akses (Public, Protected, Operational), format request/response, dan contoh curl.
- **[Enterprise Architectural Audit & System Analysis](file:///c:/Users/dewam/Dokumen/Project%20AI%20and%20Website/Ternak-AI/Invest-Automation/docs/system_architecture_audit.md)**: Analisis mendalam sistem (Rating 1 - 100) oleh Principal AI & Backend Systems Architect.
- **[Product Requirements Document (PRD v2.2.0)](file:///c:/Users/dewam/Dokumen/Project%20AI%20and%20Website/Ternak-AI/Invest-Automation/docs/PRD.md)**: Spesifikasi multi-market, multi-horizon, dan dedicated WA groups.
- **[Structured Entity Dossier RAG (PRD-RAG)](file:///c:/Users/dewam/Dokumen/Project%20AI%20and%20Website/Ternak-AI/Invest-Automation/docs/PRD-RAG.md)**: Spesifikasi memori profil emiten BEI & Redis microsecond cache.
- **[Database Schema Documentation](file:///c:/Users/dewam/Dokumen/Project%20AI%20and%20Website/Ternak-AI/Invest-Automation/docs/table.md)**: Skema PostgreSQL relasional (`corporate_events`, `users`, `user_subscriptions`, `alert_logs`, `emiten_profiles`).

## AI Router & Model Configuration (`default` / `bifrost` / `9router`)

Sistem mendukung 3 mode routing AI yang dapat diganti oleh programmer untuk **`/gold-analysis` (XAU)** dan **`/ihsg` (IDX)** tanpa mengubah kode inti:

1. **`default` (Aktif Saat Ini):** Memakai link & chain bawaan (`Hermes Gateway :8642` -> failover `LLMFactory` 3-tier Google AI Studio Gemini, Groq, dan Local Qwen).
2. **`bifrost`:** Merutekan request ke Bifrost Gateway (`BIFROST_BASE_URL` / `OPENAI_BASE_URL`, `BIFROST_API_KEY`, dan `LLM_MODEL_NAME`) dengan failover aman ke chain `default` jika gateway tidak terjangkau.
3. **`9router`:** Merutekan request ke 9Router Gateway (`NINE_ROUTER_BASE_URL`, `NINE_ROUTER_API_KEY`, `NINE_ROUTER_MODEL`) dengan failover aman ke chain `default`.

### Cara Mengganti Router atau Model lewat `.env`
Buka file `.env` pada root proyek, lalu ubah variabel berikut sesuai kebutuhan:

```env
# Pilih salah satu: default | bifrost | 9router
AI_ROUTER_MODE=default
XAU_AI_ROUTER_MODE=default
IHSG_AI_ROUTER_MODE=default

# Konfigurasi model & endpoint Bifrost
BIFROST_BASE_URL=http://43.156.248.9:8080/v1
BIFROST_API_KEY=<BIFROST_API_KEY_ANDA>
LLM_MODEL_NAME=gemini/gemini-3.5-flash

# Konfigurasi model & endpoint 9Router
NINE_ROUTER_BASE_URL=http://127.0.0.1:20128/v1
NINE_ROUTER_API_KEY=<NINE_ROUTER_API_KEY_ANDA>
NINE_ROUTER_MODEL=gemini-2.5-flash

# Konfigurasi model chain default (LLMFactory)
GEMINI_MODEL=gemini-3.8-flash
GROQ_MODEL=openai/gpt-oss-120b
LOCAL_QWEN_MODEL=qwen2.5:7b
```

Setelah menyimpan `.env`, jalankan restart container backend agar konfigurasi baru aktif:

```powershell
docker compose restart backend worker
```

### Cara Override Per-Request lewat API Query Parameter
Untuk menguji router tertentu tanpa mengubah `.env`, tambahkan parameter query `?router=` pada endpoint XAU (`/gold-analysis`) maupun IDX (`/ihsg`):
- `GET /api/v1/xau/forensics?router=bifrost`
- `GET /api/v1/xau/forensics?router=9router`
- `GET /api/v1/xau/council/arguments?catalyst=CPI&router=bifrost`
- `GET /api/v1/idx/stocks/BBCA/forensics?router=bifrost`
- `GET /api/v1/idx/ihsg/top-down?router=bifrost`



