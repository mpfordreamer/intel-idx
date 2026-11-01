# Product Requirements Document (PRD): Structured Entity Dossier RAG for IDX Emiten
**Document Version:** 1.0.0  
**Status:** DRAFT (Architecture Review)  
**Target Platform:** IDX-Intel AI / Ternak-AI Engine  
**Author:** Principal AI & Backend Systems Architect  

---

## 1. Executive Summary & Problem Statement

### 1.1 The Problem with Naive Vector RAG for IDX Stocks
Dalam domain analisis pasar modal Indonesia (Bursa Efek Indonesia / BEI), pendekatan *Naive Vector RAG* (mengubah dokumen PDF/teks keterbukaan informasi menjadi embedding vektor di Chroma/Pinecone lalu melakukan semantic search) memiliki kelemahan fatal:
1. **Halusinasi Afiliasi Konglomerat**: Model sering keliru membedakan entitas dalam satu grup konglomerasi yang memiliki kemiripan nama dan bisnis (misalnya tertukar antara `$BRPT` Barito Pacific, `$BREN` Barito Renewables, dan `$CUAN` Petrindo Jaya Kreasi).
2. **Latensi & Beban Komputasi**: Panggilan Embedding API dan kalkulasi jarak vektor (cosine similarity) menambah latensi 50–250ms per dokumen, menghambat transmisi alert real-time.
3. **Ketiadaan Data Finansial Keras**: Vektor semantik tidak dapat memberikan jaminan rasio utang (*Debt to Equity Ratio / DER*), persentase kepemilikan PSP (*Pemegang Saham Pengendali*), maupun status aksi korporasi terakhir secara terstruktur.

### 1.2 The Solution: Structured Entity Dossier RAG (Knowledge Graph / Entity Memory)
Membangun **Structured Entity Dossier RAG**:
- Basis data relasional PostgreSQL (`emiten_profiles`) yang menyimpan data profil terverifikasi dari seluruh emiten BEI (fokus awal: Top 200 Emiten Strategis & Konglomerasi).
- Dilengkapi in-memory Redis caching (`dossier:{TICKER}`, TTL 7 hari) dengan waktu akses **< 2 milidetik**.
- Saat berita bursa masuk untuk suatu emiten, sistem secara deterministik menyuntikkan *Entity Dossier* ke dalam prompt LLM, sehingga analisis AI selalu berpijak pada data faktual tanpa menebak-nebak siapa pemiliknya dan apa risiko fundamentalnya.

---

## 2. System Architecture & Context Flow

```mermaid
flowchart TD
    A[Scraped Corporate Action Document] --> B[Ingestion Node]
    B --> C{Check Redis: dossier:TICKER}
    C -->|Hit < 1ms| D[Inject Structured Entity Dossier]
    C -->|Miss| E[Query PostgreSQL: emiten_profiles]
    E --> F[Cache to Redis TTL 7 Hari]
    F --> D
    D --> G[LangGraph AI Classification & Recommendation Node]
    G --> H[Deterministic Objective Rating Engine]
    H --> I[WAHA Clean WhatsApp Alert Dispatch]
```

### Karakteristik Utama:
- **Zero Embedding Cost**: $0 biaya token untuk proses *retrieval*.
- **Microsecond Latency**: Query dilakukan langsung menggunakan *Primary Key Index* (`ticker`).
- **100% Deterministic Ownership**: Afiliasi konglomerat (Barito, Salim, Astra, Djarum, Sinar Mas, Bakrie, Saratoga, Medco, Harum, dll.) dipetakan secara eksplisit.

---

## 3. Database Schema Specification: `emiten_profiles`

Tabel ini akan dibuat di PostgreSQL menggunakan SQLAlchemy 2.0 Async (`asyncpg`) dan dikelola melalui migrasi Alembic.

### 3.1 Field Specifications

| Column Name | Data Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `ticker` | `VARCHAR(10)` | `PRIMARY KEY` | Kode saham BEI 4 huruf (contoh: `BREN`, `BBCA`, `MEDC`). |
| `company_name` | `VARCHAR(250)` | `NOT NULL` | Nama resmi perusahaan tercatat di BEI. |
| `konglomerat_group` | `VARCHAR(100)` | `INDEXED, NULLABLE` | Nama grup konglomerat utama (contoh: `Barito Group / Prajogo Pangestu`, `Salim Group`, `Astra International`, `Djarum / Hartono`, `Panigoro / Medco`). |
| `sector` | `VARCHAR(100)` | `INDEXED, NOT NULL` | 1 dari 11 Sektor Resmi BEI (contoh: `Energy`, `Financials`, `Basic Materials`, `Utilities`). |
| `sub_sector` | `VARCHAR(150)` | `NOT NULL` | Sub-sektor spesifik (contoh: `Geothermal Power Generation`, `Oil & Gas E&P`). |
| `kbli_code` | `VARCHAR(10)` | `NULLABLE` | Kode Klasifikasi Baku Lapangan Usaha Indonesia (KBLI) utama perseroan. |
| `market_cap_tier` | `VARCHAR(30)` | `NOT NULL` | Klasifikasi kapitalisasi pasar: `TIER_1_BIG_CAP` (>50T), `TIER_2_MID_CAP` (10T–50T), `TIER_3_SMALL_CAP` (<10T). |
| `der_ratio` | `NUMERIC(6,2)` | `NULLABLE` | Rasio Utang terhadap Modal (*Debt to Equity Ratio*) terakhir. |
| `controlling_shareholder` | `VARCHAR(250)` | `NULLABLE` | Nama entitas atau individu Pemegang Saham Pengendali (PSP). |
| `controlling_percentage` | `NUMERIC(5,2)` | `NULLABLE` | Persentase kepemilikan saham oleh PSP (contoh: `64.67`). |
| `is_syariah` | `BOOLEAN` | `DEFAULT FALSE` | Status keikutsertaan dalam Daftar Efek Syariah (DES) OJK. |
| `last_corporate_action` | `VARCHAR(250)` | `NULLABLE` | Rangkuman singkat aksi korporasi besar terakhir perseroan. |
| `business_summary` | `TEXT` | `NULLABLE` | Deskripsi ringkas 2–3 kalimat model bisnis dan lini pendapatan inti. |
| `updated_at` | `TIMESTAMP WITH TZ` | `DEFAULT NOW()` | Waktu pembaruan profil terakhir. |

---

## 4. Entity Dossier Prompt Injection Template

Saat berita bursa diproses, teks berikut disuntikkan langsung di awal prompt LLM pada `recommendation_node`:

```text
[DOSSIER RESMI EMITEN BEI: ${ticker.upper()}]
- Perusahaan: {company_name}
- Afiliasi Konglomerat: {konglomerat_group or 'Independen / Non-Konglomerasi'}
- Sektor & Sub-Sektor: {sector} — {sub_sector}
- Struktur Kepemilikan (PSP): {controlling_shareholder} ({controlling_percentage}%)
- Profil Risiko Finansial (DER): {der_ratio}x (Kategori: {market_cap_tier})
- Lini Bisnis Inti: {business_summary}
- Rekam Jejak Terakhir: {last_corporate_action}
[GUNAKAN INFORMASI DI ATAS SEBAGAI FAKTA MUTLAK DALAM MENGANALISIS AKSI KORPORASI]
```

---

## 5. Scope & Initial Dataset (Seed Top 200 Emiten)

Prioritas seeding dataset tahap awal mencakup **Top 200 Saham BEI**, meliputi:
1. **Jejaring Konglomerasi Top 20**:
   - Barito Group: `$BRPT`, `$BREN`, `$CUAN`, `$TPIA`, `$PTRO`.
   - Salim Group: `$INDF`, `$ICBP`, `$AMMN`, `$BUMI`, `$BRMS`, `$DNET`, `$LSIP`.
   - Astra Group: `$ASII`, `$UNTR`, `$AALI`, `$AUTO`.
   - Djarum Group: `$BBCA`, `$TOWR`, `$BELI`.
   - Sinar Mas Group: `$INKP`, `$TKIM`, `$BSDE`, `$SMMA`.
   - Bakrie Group: `$BUMI`, `$BRMS`, `$ENRG`, `$VKTR`, `$BNBR`.
   - Medco Group: `$MEDC`, `$AMMN`.
   - Harum Energy Group: `$HRUM`.
   - Saratoga Group: `$SRTG`, `$MDKA`, `$MBMA`, `$ADRO`.
   - Adaro Energy Group: `$ADRO`, `$AADI`.
   - Panin Group: `$PNBN`, `$PNIN`, `$PNDL`.
   - Lippo Group: `$LPKR`, `$LPCK`, `$MLPL`, `$MPPA`, `$SILO`.
2. **BUMN & Bluechips Terbesar**:
   - Big-4 Perbankan: `$BBRI`, `$BMRI`, `$BBCA`, `$BBNI`.
   - Energi & Tambang: `$ANTM`, `$PGAS`, `$PTBA`, `$INCO`.
   - Telekomunikasi: `$TLKM`, `$ISAT`, `$EXCL`.

---

## 6. Integrasi dengan Skill & Tooling Backend

### 6.1 `EmitenDossierRepository`
- Lokasi: `app/repositories/emiten_repository.py`
- Operasi:
  - `get_by_ticker(ticker: str) -> EmitenProfile | None`
  - `upsert_profile(profile_data: dict) -> None`
  - `get_top_konglo_emitens() -> list[EmitenProfile]`

### 6.2 `EmitenDossierService`
- Lokasi: `app/services/emiten_service.py`
- Fitur caching:
  - Ambil dari Redis key `dossier:{ticker}`.
  - Jika cache miss, baca dari database PostgreSQL dan simpan ke Redis (TTL = 7 hari).

---

## 7. Kriteria Keberhasilan (Acceptance Criteria)

1. **Akurasi Afiliasi**: 100% berita emiten konglomerat (misal `$BREN`, `$CUAN`, `$MEDC`) mengidentifikasi grup pemilik secara tepat tanpa halusinasi.
2. **Latensi RAG**: Overhead pengambilan profil emiten berada di bawah **2 milidetik** per transaksi.
3. **Efisiensi Token**: Biaya token untuk *retrieval* adalah **nol** (tanpa Embedding API).
4. **Zero Breaking Changes**: Pipeline scraping dan alert WhatsApp yang sudah berjalan tetap berfungsi normal jika emiten belum terdaftar di tabel `emiten_profiles` (fallback elegan).
