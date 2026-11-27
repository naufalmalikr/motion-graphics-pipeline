# Riwayat versi produksi

Satu baris = satu finalisasi. Ditulis otomatis oleh
`scripts/06_finalize.sh` lewat `scripts/riwayat.py`; jangan menghapus baris
lama. Versi dipatok lewat `VERSION` di `job.env` (finalisasi ulang
memperbarui baris yang sama), atau naik otomatis dari versi terakhir + 1.

- **Durasi** dan **Kata** diukur, bukan ditaksir.
- **Skor juri** diisi dari `06-output/juri/juri-v<N>.json` terbaru
  (rata-rata konten / teknis + putusan); kosong kalau belum dinilai.
- **Output** adalah file di `06-output/` yang dihasilkan versi itu.
- `RIWAYAT_CATATAN` mengisi kolom **Perubahan** saat finalisasi
  (default: `finalisasi`).

| Versi | Tanggal | Durasi | Kata | Perubahan | Skor juri | Output | Catatan |
|---:|---|---:|---:|---|---|---|---|
| 1 | 2026-11-27 | 60,13 dtk | 124 | finalisasi ulang P0-7 (loudnorm dua pass) |  | film-final.mp4, kenapa-layar-rgb-printer-cmy-v1.mp4, kenapa-layar-rgb-printer-cmy-v1-phone.mp4, cover.jpg, caption.txt | I=-16.2 LUFS, TP=-1.9 dBTP; phone 720x1280 |
| 2 | 2026-11-27 | 60,13 dtk | 124 | caption 300 px, topbar 54 px (P0-8 disetujui manusia) | K 8,0 / T 8,0 · PERBAIKI (juri-v1; narator belum dinilai) | film-final.mp4, kenapa-layar-rgb-printer-cmy-v2.mp4, kenapa-layar-rgb-printer-cmy-v2-phone.mp4, cover.jpg, caption.txt | I=-16.2 LUFS, TP=-1.9 dBTP; music: tidak; phone 720x1280; colour WARN 64.7 (overlay) |
