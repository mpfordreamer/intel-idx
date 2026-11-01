---
name: idx-manual-testing-workflow
description: Protokol pengujian manual terminal, pembuatan skrip verifikasi terstruktur, penyajian perintah eksekusi langsung di chat, pelaporan hasil ke terminal, dan pembersihan skrip pasca-uji pada IDX-Intel AI
---

# 🧪 IDX-Intel AI: Protokol Pengujian Manual di Terminal & Command Hand-off

Skill ini menetapkan standar arsitektur dan operasional baku bagi agen AI saat menangani kebutuhan pengujian modul, verifikasi API, validasi integrasi jaringan (WAHA, DB, Redis, Telegram, Discord), maupun audit cache bursa pada project IDX-Intel AI.

---

## 1. Prinsip Utama: Manual Terminal Execution & No Blind Sandbox Hanging

1. **Dilarang Menjalankan Test Integrasi Berat di Background Sandbox:**
   - Operasi yang melibatkan probe jaringan live (seperti WAHA WhatsApp socket, Telegram Bot API, Discord Webhooks, atau koneksi multi-container) **DILARANG** dijalankan sebagai background task tanpa pengawasan langsung, karena keterbatasan isolasi sandbox Windows dapat menyebabkan proses timeout/menggantung.
2. **Command Hand-off ke Terminal Pengguna:**
   - Agen **WAJIB** menyajikan perintah eksekusi pengujian secara jelas, eksplisit, dan siap di-*copy-paste* langsung di chat/walkthrough agar pengguna dapat menjalankannya di terminal native (PowerShell/CMD/Bash).
3. **Hasil Wajib Dicetak Lengkap ke Terminal:**
   - Skrip pengujian yang dibuat harus mencetak hasil diagnosis terstruktur (*formatted console report*) secara real-time langsung ke terminal pengguna.

---

## 2. Alur Kerja Baku Pengujian (5-Step Protocol)

Setiap permintaan pengujian fitur atau verifikasi fungsional wajib melalui 5 tahapan terstruktur berikut:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 1. IMPLEMENTATION PLAN (Artifact Rencana Kerja & Feedback)                  │
├─────────────────────────────────────────────────────────────────────────────┤
│ 2. SCRIPT AUTHORING (Buat skrip mandiri dengan output terminal terstruktur) │
├─────────────────────────────────────────────────────────────────────────────┤
│ 3. DOCKER SYNC (Pastikan container telah direstart bila ada ubahan kode)    │
├─────────────────────────────────────────────────────────────────────────────┤
│ 4. COMMAND HAND-OFF (Sajikan perintah run & walkthrough di chat)            │
├─────────────────────────────────────────────────────────────────────────────┤
│ 5. FILE CLEANUP (Sajikan perintah penghapusan file sementara)               │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Langkah 1: Buat Implementation Plan
- Susun dokumen rencana pengujian (sebagai Markdown Artifact) yang merinci:
  - Apa yang akan diuji (komponen cache, OpenAPI purity, endpoint broadcast, dll.).
  - Ekspektasi keberhasilan (kriteria lulus / *Definition of Done*).
  - Skrip pengujian yang akan dibuat.

### Langkah 2: Buat Skrip Pengujian Sementara (`backend/tests/test_....py`)
- Skrip pengujian harus mandiri (*self-contained*), cepat, dan memiliki batas waktu timeout wajar (maksimal 3-5 detik per request jaringan).
- **Standar Format Output Terminal:**
  - Banner pembuka judul pengujian.
  - Penanda tahapan terstruktur: `[1/N] 🔍 <NAMA TAHAP>`.
  - Tag status eksplisit: `[PASS]`, `[FAIL]`, `[INFO]`, `[WARN]`.
  - Ringkasan statistik di akhir pengujian.

Contoh pola skrip:
```python
def print_banner(text: str):
    print("\n" + "=" * 76 + f"\n  {text}\n" + "=" * 76)

def print_step(step_num: int, title: str):
    print(f"\n[{step_num}/5] 🔍 {title}\n" + "-" * 76)

# Dalam eksekusi:
print("  [PASS] Endpoint /api/v1/broadcast/whatsapp responded 200 OK")
print("  [INFO] Target: 6285183071646@c.us | Delivered: True")
```

### Langkah 3: Sinkronisasi Docker Container
- Jika ada perubahan kode backend (`app/routers/`, `app/services/`, `app/config.py`, dll.), agen wajib menginstruksikan atau mengeksekusi restart container backend sebelum pengujian:
  ```powershell
  docker compose restart backend
  ```

### Langkah 4: Penyajian Perintah di Chat (Command Hand-off)
- Agen memberikan satu blok perintah bersih yang langsung dapat disalin oleh pengguna:
  ```powershell
  python backend/tests/test_nama_fitur.py
  ```
- Jelaskan secara ringkas parameter atau target yang sedang diuji (contoh: nomor tujuan WhatsApp, skema JSON, dll.).

### Langkah 5: Pembersihan File Sementara (Cleanup Command)
- Sesuai aturan mutlak *Testing & File Cleanup Rule*, setiap skrip yang dibuat HANYA untuk kebutuhan pengujian WAJIB dihapus setelah proses selesai.
- Agen wajib menyertakan perintah cleanup di chat:
  ```powershell
  Remove-Item -Path "backend\tests\test_nama_fitur.py" -Force
  ```

---

## 3. Checklist Kepatuhan Agen

Saat user meminta pengujian:
- [ ] Apakah Implementation Plan telah dibuat dan diajukan?
- [ ] Apakah skrip pengujian mencetak output berwarna/terstruktur ke terminal?
- [ ] Apakah perintah `python backend/tests/...` telah disajikan di chat?
- [ ] Apakah perintah pembersihan `Remove-Item ...` telah disediakan?
- [ ] Apakah tidak ada background task menggantung di sandbox?

