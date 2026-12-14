# Plan Global Codex dengan Markdown Preview

## 1. Ringkasan dan tujuan

Tetapkan struktur implementation plan Antigravity sebagai preferensi global Codex ketika pengguna meminta plan atau memakai Plan Mode. Hasil utama berupa dokumen Markdown di editor utama IDE, dibuka dengan Markdown Preview.

Kriteria keberhasilan: aturan tersedia di `C:\Users\dewam\.codex\AGENTS.md`, plan mengikuti enam bagian, dan pilihan Approve/Review disajikan melalui percakapan setelah preview dibuka. Revisi memperbarui dokumen yang sama; isi lengkap plan berada dalam dokumen.

## 2. Analisis dan desain teknis

Folder `.antigravity` dan `.antigravity-ide` berisi ekstensi IDE. Contoh plan ditemukan dalam `.gemini\antigravity\brain`, termasuk 48 file `implementation_plan.md` dan plan khusus proyek. Contoh logging terstruktur menyediakan pola ringkasan, analisis masalah, matriks berkas, tahapan, dan verifikasi.

Codex memuat preferensi personal melalui `AGENTS.md` di Codex home. File global pada mesin ini kosong saat diperiksa. Instruksi proyek yang lebih spesifik tetap berlaku. Metadata artifact Antigravity tidak diperlukan untuk dokumen Markdown biasa.

Editor utama menampilkan isi plan melalui Markdown Preview. Percakapan menyediakan pilihan langkah berikutnya: Approve untuk meminta implementasi sesuai mode aktif, atau Review untuk memberikan catatan dan merevisi plan. Alur ini memakai kemampuan percakapan Codex.

## 3. Perubahan yang diusulkan

| Berkas | Perubahan | Tanggung jawab |
| --- | --- | --- |
| `C:\Users\dewam\.codex\AGENTS.md` | EDIT | Aturan global tentang isi, penyimpanan, tampilan, dan kompatibilitas mode. |
| `docs/plans/global-codex-markdown-plan.md` | NEW | Dokumen plan implementasi preferensi global ini. |

Setiap plan menggunakan enam bagian: ringkasan dan tujuan; analisis dan desain teknis; perubahan yang diusulkan; tahapan implementasi; pengujian dan verifikasi; keputusan, asumsi, dan risiko. Detail mengikuti kompleksitas tugas serta temuan repo.

Jika lokasi tidak ditentukan pengguna, simpan di `docs/plans/<nama-tugas>.md` dalam proyek aktif. Gunakan nama deskriptif dengan huruf kecil dan tanda hubung. Revisi tugas yang sama memperbarui file yang sama.

## 4. Tahapan implementasi

1. Periksa ulang instruksi global, siapkan aturan, dan pertahankan instruksi lain jika file sudah berubah.
2. Tulis aturan global dan verifikasi bahwa isi yang tersimpan sesuai dengan aturan yang disiapkan.
3. Buka dokumen ini di jendela VS Code aktif dan tampilkan Markdown Preview di editor utama.
4. Pada sesi Codex baru, periksa penerapan aturan di dua proyek berbeda.
5. Sajikan pilihan Approve/Review melalui percakapan setelah plan ditampilkan, dengan dokumen tetap terbuka di editor utama.

## 5. Pengujian dan verifikasi

Pemeriksaan lokal: baca ulang file global, cocokkan isi dengan aturan yang disiapkan, dan periksa enam bagian dokumen ini. Verifikasi tampilan preview jika kontrol IDE tersedia.

Hasil verifikasi implementasi:

- Isi file global cocok dengan aturan yang disiapkan dan sudah dimuat dalam sesi Codex ini.
- Dokumen ini memiliki enam bagian sesuai struktur yang ditetapkan.
- Isi dokumen hanya memuat plan; tautan aksi di dalam Markdown sudah dihapus.

Skenario sesi baru:

- Permintaan plan pada dua proyek berbeda menghasilkan struktur yang sama, dengan isi teknis dan perintah pengujian mengikuti masing-masing repo.
- Revisi plan memperbarui dokumen yang sama.
- Pilihan Approve/Review tampil hanya di percakapan; Markdown Preview tetap menampilkan dokumen.
- Review meminta catatan perubahan dan memperbarui plan sebelum implementasi. Tidak adanya jawaban tidak dihitung sebagai Approve.
- Instruksi proyek yang lebih spesifik tetap dihormati.
- Permintaan implementasi langsung tidak mendapatkan kewajiban persetujuan tambahan.
- Jika penulisan dilarang oleh mode aktif, Codex menjelaskan bahwa penyimpanan dokumen tertunda dan tidak mengklaim file sudah dibuat.

Pemeriksaan sesi baru merupakan verifikasi manual setelah instruksi dimuat; dokumen ini tidak mengklaim bahwa skenario tersebut sudah dijalankan.

## 6. Keputusan, asumsi, dan risiko

- Format wajib saat Plan Mode atau permintaan plan, sesuai pilihan pengguna.
- Dokumen Markdown menjadi hasil utama; percakapan memuat status singkat, tautan file, dan pilihan Approve/Review.
- Gunakan perintah eksplisit **Markdown: Open Preview** untuk menampilkan dokumen. Jika kontrol IDE tidak tersedia, berikan tautan file dan petunjuk membuka perintah tersebut dari Command Palette.
- Approve merupakan instruksi implementasi sesuai mode aktif. Review meminta revisi plan berdasarkan catatan pengguna.
- Batasan mode dan format respons wajib tetap diikuti. Plan Mode yang melarang penulisan file tidak dapat menghasilkan artifact baru sampai penulisan diizinkan.
- Aturan berlaku pada semua proyek yang memakai Codex home ini. Perangkat lain memerlukan salinan aturan yang sama.
