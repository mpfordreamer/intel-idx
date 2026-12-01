---
name: idx-implementation-plan-first
description: Protokol wajib pembuatan Implementation Plan artifact terstruktur dengan RequestFeedback sebelum mengeksekusi perubahan kode, refaktorisasi arsitektur, penambahan fitur, atau migrasi database pada IDX-Intel AI
---

# 📋 Protokol Implementation Plan First (Pre-Execution Invariant)

## 1. Filosofi & Invariant Mutlak
Sebagai **Principal AI & Backend Systems Architect**, keselamatan sistem (*system resilience*), integritas arsitektural (*zero architectural decay*), dan prediktabilitas perubahan adalah prioritas tertinggi.

Setiap permintaan pengguna yang melibatkan:
1. Modifikasi atau penambahan file kode sumber (backend, frontend, scraper, AI pipeline).
2. Perubahan skema basis data PostgreSQL, penambahan tabel baru, atau migrasi data.
3. Refaktorisasi komponen, optimasi performa latensi, atau perubahan routing.
4. Integrasi service pihak ketiga (Finnhub, WAHA, Hermes, LangGraph, Redis).

**WAJIB** diawali dengan penyusunan **Implementation Plan** formal dalam bentuk dokumen Artifact Markdown (`.md`) sebelum kode dieksekusi atau berkas dimodifikasi.

---

## 2. Standar Struktur Dokumen Implementation Plan

Setiap Implementation Plan yang disusun wajib ditulis menggunakan tool `write_file` ke direktori artifact (`<artifactDir>/<nama_rencana>_plan.md`) dengan metadata:
```json
{
  "ArtifactMetadata": {
    "Summary": "Ringkasan komprehensif rencana arsitektur dan langkah eksekusi...",
    "UserFacing": true,
    "RequestFeedback": true
  }
}
```

Struktur dokumen Implementation Plan wajib memuat bab-bab terstandarisasi berikut:

### Bab 1: Ringkasan Eksekutif & Tujuan Arsitektur
Menjelaskan secara lugas dan komprehensif apa yang ingin dicapai, akar masalah yang sedang diselesaikan, dan prinsip arsitektural yang dipegang teguh.

### Bab 2: Analisis Akar Masalah / Desain Teknis
Memberikan analisis mendalam (misal: profiling performa DOM, bottleneck query SQL, arsitektur event-driven, dll.).

### Bab 3: Matriks Berkas yang Terdampak (Affected Files)
Tabel terstruktur memetakan seluruh berkas yang akan dibuat (*NEW*) atau dimodifikasi (*EDIT*):
| File Path | Status | Deskripsi Tanggung Jawab & Layer |
| :--- | :--- | :--- |
| `backend/app/models/...` | NEW | Model SQLAlchemy 2.0 Async (Database Layer) |
| `backend/app/repositories/...` | NEW | Kapsulasi query ACID (Repository Layer) |
| `backend/app/services/...` | EDIT | Orkestrasi logika bisnis (Service Layer) |
| `frontend/components/...` | EDIT | Komponen UI dan interaksi pengguna (Presentation) |

### Bab 4: Rencana Eksekusi Bertahap (Fase per Fase)
Pemisahan langkah yang jelas dan modular:
- **Fase 1: Database & Model Layer**
- **Fase 2: Service & Repository Layer**
- **Fase 3: Router & API Contract Layer**
- **Fase 4: Frontend UI/UX Layer**
- **Fase 5: Verifikasi, Type Safety & Testing**

### Bab 5: Strategi Pengujian & Command Hand-off
Menyediakan perintah native terminal (PowerShell) yang rapi untuk dijalankan pengguna secara manual di terminal native, menghasilkan laporan terstruktur, dan disertai instruksi cleanup file sementara.

### Bab 6: Konfirmasi Desain & User Approval
Mengundang masukan pengguna dan meminta persetujuan melalui tombol **"Proceed"** (RequestFeedback) sebelum eksekusi dimulai.

---

## 3. Aturan Pelaksanaan (*Execution Gate*)
1. **Zero Premature Code Writes:** Dilarang mengedit atau membuat berkas kode produksi sebelum Implementation Plan disajikan dan disetujui.
2. **Iterative Plan Refinement:** Jika pengguna memberikan feedback atau komentar pada plan, perbarui artifact plan terlebih dahulu hingga tercapai keselarasan penuh.
3. **Strict Adherence:** Begitu disetujui, eksekusi dilakukan secara disiplin mengikuti tahapan fase yang telah disepakati tanpa perubahan liar (*scope creep*).

---

## 4. Batasan Mutlak (*Plan Limitations & Guardrails*)
1. **Secret & Git Push Protection Boundary:**
   - Dilarang keras menyimpan API key, token, atau password literal (`gsk_`, `sk-`, `glpat-`, `ghp_`, `AIza`, kredensial DB/WAHA) di dalam file terlacak Git (`docker-compose*.yaml`, config JSON/YAML, kode backend/frontend) maupun di dalam dokumen Implementation Plan atau Walkthrough.
   - File konfigurasi sensitif wajib tercantum di `.gitignore` dan hanya melacak template `.example`. Sebelum commit/push, pindai `git diff --cached` untuk mencegah penolakan GitHub Push Protection (`GH013`).
2. **Scope & File-Matrix Boundary:** Dilarang memodifikasi berkas, skema PostgreSQL, atau endpoint di luar Matriks Berkas yang sudah disetujui; perubahan tambahan wajib diajukan lewat pembaruan plan terlebih dahulu.
3. **Destructive & History-Rewrite Limitation (`accidental-data-loss-prevention`):** Operasi ireversibel seperti `git filter-repo`, `git push --force*`, `DROP TABLE`, atau penghapusan data wajib mematuhi protokol **STOP AND VERIFY** dengan alert `CAUTION`, rencana backup, dan persetujuan eksplisit pengguna.
4. **Anti-Slop & Evidence Limitation (`antislop` & `antislop-code`):** Setiap implementasi, komentar kode, copywriting UI, serta laporan pengujian wajib bersih dari boilerplate/AI slop dan hanya mengklaim hasil build, test, atau metrik yang benar-benar diverifikasi (*evidence over claims*).


