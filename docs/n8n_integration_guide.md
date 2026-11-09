# 🔌 Panduan Integrasi Standalone n8n Workflow Automation

## 1. Ikhtisar Arsitektur

Layanan **n8n** dirancang dengan arsitektur **Decoupled Standalone Stack** untuk mengotomatisasi alur kerja bursa, sinkronisasi data makro ekonomi, dan integrasi WhatsApp (WAHA) secara mandiri.

- **Berkas Orkestrasi:** `docker-compose.n8n.yml`
- **Container Name:** `n8n`
- **Port Web UI:** `5678` (`http://localhost:5678`)
- **Persistensi Data:** Volume `n8n_data` (SQLite bawaan mandiri)
- **Komunikasi Host Gateway:** Menggunakan `host.docker.internal` untuk memanggil endpoint layanan IDX-Intel.

```mermaid
flowchart LR
    N8N["n8n Engine (:5678)<br/>(Container: n8n)"]
    GATEWAY["host.docker.internal"]
    BACKEND["FastAPI Backend (:8045)"]
    WAHA["WAHA WhatsApp (:3002)"]
    HERMES["Hermes Agent (:8642)"]
    POSTGRES[("PostgreSQL (:5432)")]

    N8N --> GATEWAY
    GATEWAY --> BACKEND
    GATEWAY --> WAHA
    GATEWAY --> HERMES
    GATEWAY --> POSTGRES
```

---

## 2. Katalog Endpoint Layanan Target (via Gateway)

Dari dalam canvas node n8n (HTTP Request Node), gunakan URL target berikut:

| Layanan Target | Host Port | URL dari Dalam Node n8n | Deskripsi & Contoh Penggunaan |
| :--- | :--- | :--- | :--- |
| **FastAPI Backend** | `8045` | `http://host.docker.internal:8045` | Endpoint sinkronisasi makro, hot news, dan emiten bursa.<br>• `GET /api/v1/macro/hot-news`<br>• `POST /api/v1/macro/calendar/sync`<br>• `GET /api/v1/macro/council-sentiment` |
| **WAHA (WhatsApp Gateway)** | `3002` | `http://host.docker.internal:3002` | Mengirim pesan teks, gambar, atau alert bursa ke nomor WhatsApp anggota VIP.<br>• `POST /api/sendText`<br>Payload: `{"chatId": "628xxx@c.us", "text": "Pesan", "session": "Ternak-Automation"}` |
| **Hermes AI Agent** | `8642` | `http://host.docker.internal:8642` | Analisis sentimen live thinking dan inferensi pasar.<br>• `POST /v1/chat/completions` (OpenAI-compatible) |
| **PostgreSQL Database** | `5432` | Host: `host.docker.internal`<br>Port: `5432`<br>DB: `idx_intel_db`<br>User: `idx_intel` | Akses query langsung ke data pasar (Node Postgres n8n). |

---

## 3. Contoh Workflow Siap Pakai di n8n

### Skenario A: Scheduled Daily Morning Market Briefing (08:30 WIB)
1. **Schedule Trigger Node:** Set cron trigger setiap hari Senin–Jumat jam `08:30` (Timezone: `Asia/Jakarta`).
2. **HTTP Request Node (Fetch Hot News):**
   - Method: `GET`
   - URL: `http://host.docker.internal:8045/api/v1/macro/hot-news`
3. **Code / Transform Node:** Format data berita dan ringkasan AI menjadi teks pesan WhatsApp yang rapi (bold headline, bullet points).
4. **HTTP Request Node (Send WhatsApp via WAHA):**
   - Method: `POST`
   - URL: `http://host.docker.internal:3002/api/sendText`
   - Headers: `Content-Type: application/json`
   - Body JSON:
     ```json
     {
       "session": "Ternak-Automation",
       "chatId": "6281234567890@c.us",
       "text": "{{ $json.formatted_message }}"
     }
     ```

### Skenario B: Auto-Sync Kalender Ekonomi Berkala (Tiap 4 Jam)
1. **Schedule Trigger Node:** Interval tiap 4 jam.
2. **HTTP Request Node:**
   - Method: `POST`
   - URL: `http://host.docker.internal:8045/api/v1/macro/calendar/sync`
3. **IF Node:** Periksa status respons. Jika `status == "SUCCESS"`, log ke console. Jika gagal, kirim notifikasi alert ke admin via WAHA.

---

## 4. Manajemen Siklus Hidup (CLI Commands)

Jalankan perintah ini di terminal PowerShell pada direktori root proyek:

```powershell
# Menyalakan stack n8n
docker compose -p n8n -f docker-compose.n8n.yml up -d

# Memeriksa status dan log kontainer
docker ps --filter "name=^n8n$"
docker logs n8n -f

# Menghentikan stack n8n (data volume tetap aman tersimpan)
docker compose -p n8n -f docker-compose.n8n.yml down

# Merestart layanan n8n
docker compose -p n8n -f docker-compose.n8n.yml restart
```

