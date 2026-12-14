# Perbaikan Chart IDX, US, dan USD/IDR

## 1. Ringkasan dan tujuan

Perbaiki regresi commit `e69056f`: chart ketat melewati sumber alternatif, sementara
panel yang dikomentari masih mengambil riwayat melalui circuit breaker yang sama.
Chart IHSG, SPX, dan USD/IDR harus menggunakan data sumber yang valid, mempertahankan
data saat pembaruan gagal, serta menampilkan pesan yang mudah dipahami.

## 2. Analisis dan desain teknis

Gunakan cache segar, Yahoo jika circuit mengizinkan, sumber alternatif yang sesuai,
cache terverifikasi berstatus stale, kemudian status tidak tersedia. Gunakan
CNBC/Stooq untuk benchmark dan Frankfurter untuk kurs referensi harian USD/IDR.
Validasi tanggal, simbol, harga, serta OHLC; jangan membentuk OHLC atau volume sintetis.

## 3. Perubahan yang diusulkan

| Komponen | Perubahan |
| --- | --- |
| Halaman market-system | Hentikan pemanggilan panel tersembunyi ketika halaman dimuat dan diperbarui. |
| Layanan market-data | Tambahkan sumber alternatif tervalidasi, pemeriksaan circuit setelah pacing, dan pemulihan cache benchmark/FX. |
| Layanan chart dan komponen hero | Gabungkan request identik, pertahankan chart yang sama saat pembaruan gagal, dan tampilkan sumber sebenarnya. |
| Terjemahan | Tambahkan pesan pembatasan penyedia, kurs referensi harian, dan data intraday tidak tersedia. |

Endpoint dan struktur respons tetap menggunakan field sumber, status, reason, serta
timestamp yang tersedia. Panel yang dikomentari dan opsi Volume tetap tersembunyi.

## 4. Tahapan implementasi

1. Hentikan request panel yang tidak ditampilkan.
2. Tambahkan sumber alternatif benchmark dan kurs harian ke jalur ketat.
3. Perbaiki pemulihan cache serta penanganan respons frontend.
4. Jalankan regresi offline, pemeriksaan Svelte, dan build produksi.
5. Commit perbaikan ke production dan siapkan verifikasi manual server.

## 5. Pengujian dan verifikasi

Gunakan regresi backend sementara di direktori temp, termasuk skenario 403/429,
circuit terbuka, sumber alternatif, payload tidak valid, timeout, cache stale,
dan penggabungan request. Gunakan pemeriksaan frontend offline untuk respons
terlambat, pergantian instrumen, pesan sumber, serta request panel tersembunyi.

Jalankan `npm.cmd run check` dan `npm.cmd run build` dari frontend. Hapus berkas
pengujian sementara setelah selesai. Jangan menambahkan folder tes ke production.
Verifikasi server dilakukan manual setelah pull dan restart backend.

## 6. Keputusan, asumsi, dan risiko

Perbaikan terarah dilakukan di production. Kurs referensi harian tidak disamarkan
sebagai harga menit/jam. Penyedia dapat sama-sama gagal; tampilkan cache valid atau
status tidak tersedia. Cache benchmark/USD-IDR bertahan 24 jam dengan kesegaran
lima menit. Riwayat Git dan kredensial lokal tidak diubah. Hasil pengujian selesai
dilaporkan terpisah dari verifikasi langsung server yang belum dilakukan.
