# Plan Peningkatan Beban Render

**Status:** draft, menunggu keputusan manusia
**Tanggal:** 28 November 2026
**Dasar angka:** `docs/benchmark-render-gpu.md`
**Batasan:** AGENTS.md §5 — arsitektur render tidak dirombak, satu proses, lokal, EEVEE, GTX 1050 Ti.

---

## 0. Masalah yang diselesaikan

Render plat 1.801 frame butuh ~58 menit. GPU 99% hanya ~74% dari setiap frame; sisanya GPU menganggur sambil CPU mengerjakan compositor dan PNG. Grafik GPU di GNOME Resources bergerigi karena VRAM dialokasikan lalu dilepas tiap frame (1,3 GB ↔ 60 MB).

Ini **bukan** bug, dan tidak bisa dibuat rata tanpa merombak arsitektur. Yang bisa dilakukan: memperkecil total kerja per frame, dan mengukur ulang agar angka di runbook tidak menyesatkan.

**Bukan tujuan plan ini:** membuat GPU 100% terus-menerus. Itu mustahil dengan compositor + PNG di CPU dan raster EEVEE sebagai bottleneck.

## 1. Keputusan yang perlu diambil manusia

| # | Pertanyaan | Default usulan |
|---|---|---|
| D1 | Turunkan default `SPP` dari 16 ke 12 untuk produksi baru? | **Ya**, dengan tinjauan still per produksi |
| D2 | Turunkan glare `HIGH` → `MEDIUM`? | **Belum** — perlu perbandingan still side-by-side dulu |
| D3 | Aktifkan `use_persistent_data`? | **Ya** |

D1 dan D2 mengubah gambar. AI tidak boleh memutuskan; hanya menyiapkan still dan angka.

Ditolak berdasarkan pengukuran (jangan diusulkan lagi tanpa data baru): compositor GPU (§3.3 benchmark) dan kompresi PNG 15→6 (§3.1 benchmark — file 2,9× lebih besar demi 97 ms).

---

## 2. R-1. Tambah kunci `GLARE_QUALITY` dan `PERSISTENT_DATA` di `job.env`

**File:** `scripts/jobcfg.py`, `scripts/scene_kit.py`, `template/job.env.example`, `docs/RUNBOOK.md`

Sekarang glare dan persistent data ditanam di `scene_kit.setup_render()` (`glare=True`, `quality='HIGH'`, `use_persistent_data` tidak pernah diset). Produksi tidak bisa memilih tanpa mengedit kode bersama — melanggar prinsip "satu sumber angka".

- `DEFAULTS["GLARE_QUALITY"] = "HIGH"`, `DEFAULTS["PERSISTENT_DATA"] = "1"`.
- `INT_KEYS`/string sesuai tipe; validasi nilai glare ∈ {LOW, MEDIUM, HIGH}.
- `setup_render()` membaca keduanya dari konfigurasi, bukan parameter hardcode.
- `PLATE_GLARE`/`PLATE_PERSISTENT` sebagai override environment, pola sama dengan `PLATE_SAMPLES`.

**Acceptance:** dua produksi dengan `GLARE_QUALITY` berbeda menghasilkan nilai node yang benar di `scene.blend`; `qa_scene.py --dump` bisa menampilkannya.

**Risiko:** rendah. Tidak mengubah gambar kecuali kunci diubah.

## 3. R-2. Catat setelan render di manifest dan `qa_scene`

**File:** `scripts/02_render_plate.sh`, `scripts/qa_scene.py`

Manifest sudah mencatat `samples`, tetapi tidak `glare_quality`, `persistent_data`, `compression`. `--resume` bisa melompati frame yang dirender dengan setelan berbeda tanpa terdeteksi.

- Tambah `glare_quality`, `persistent_data`, `png_compression` ke `manifest.json`.
- Masukkan ketiganya ke perbandingan `manifest_matches()`.
- `qa_scene.py` memperingatkan bila scene di `.blend` tidak cocok dengan `job.env`.

**Acceptance:** mengubah `GLARE_QUALITY` lalu `--resume` menolak melompati frame (atau meminta konfirmasi), bukan diam-diam mencampur plate.

**Risiko:** rendah, tetapi `--resume` pada produksi lama akan menolak sekali (manifest lama tidak punya kunci). Beri pesan jelas, jangan `--force` otomatis.

## 4. R-3. Benchmark 10 frame sebelum render penuh

**File:** `scripts/bench_plate.py` (baru), `run.py`, `docs/RUNBOOK.md`

Runbook menyebut "ukur 10 frame pertama di mesin lain" tetapi tidak ada alatnya. Angka 2–3 dtk/frame di TUTORIAL.md berasal dari 16 samples di mesin ini dan akan menyesatkan kalau SPP berubah.

- Render 10 frame tersebar (bukan 10 frame pertama: frame 1 kena kompilasi shader ~46 dtk).
- Laporkan dtk/frame median, duty GPU, VRAM puncak, dan estimasi total.
- Bandingkan dengan anggaran di runbook; kalau >1,5× anggaran, berhenti dan tanya manusia.
- Tanpa GPU sampling: cukup median waktu antar file PNG.

**Acceptance:** `python scripts/bench_plate.py --production <slug>` selesai <60 dtk dan mencetak estimasi total yang cocok dengan render nyata ±10%.

**Risiko:** rendah. Alat baru, tidak menyentuh produksi.

## 5. R-4. Perbarui angka anggaran di dokumen

**File:** `TUTORIAL.md` (§ benchmark), `docs/RUNBOOK.md` (§ anggaran waktu)

Angka sekarang: "2–3 dtk/frame; 1.804 frame ≈ 60–90 menit; frame pertama ~46 dtk". Terukur: **1,94 dtk/frame** untuk scene ini di 16 samples, 58 menit untuk 1.801 frame. Angka lama tidak salah untuk scene lain, tetapi tidak menyebut bahwa 26% waktu adalah CPU tail.

- Tulis dekomposisi fase (raster / glare / PNG) supaya operator tahu ke mana waktu pergi.
- Tulis bahwa duty GPU ~60–74% adalah normal.
- Tulis bahwa grafik bergerigi di monitor GPU bukan indikasi masalah.

**Acceptance:** operator baru bisa menjelaskan kenapa GPU tidak 100% tanpa bertanya.

**Risiko:** nol.

## 6. R-5. (Opsional, perlu persetujuan) Tinjauan still glare MEDIUM dan SPP 12

**File:** tidak ada perubahan kode; artefak di `06-output/qa/`

- Render 5 frame terang (mis. 600, 720, 840, 960, 1080) dengan empat kombinasi: `SPP16+HIGH` (baseline), `SPP12+HIGH`, `SPP16+MEDIUM`, `SPP12+MEDIUM`.
- Buat side-by-side dan diff yang diperbesar di area emissive dan tepi geometri.
- Manusia memutuskan kombinasi mana yang masih diterima. Kalau setuju, ubah `SPP` dan `GLARE_QUALITY` di `job.env`.

**Acceptance:** keputusan tertulis di `laporan.md` produksi berikutnya.

**Risiko:** gambar berubah. Jangan dilakukan pada produksi yang sudah disetujui.

---

## 7. Yang sengaja tidak dilakukan

| Usulan | Alasan ditolak |
|---|---|
| Compositor GPU | Terukur 0% manfaat, +98 MB VRAM. |
| Render ke tmpfs | Terukur lebih lambat (1.858 vs 1.867 ms) — tidak menolong. |
| PNG `compression` 15 → 6 | Hemat 97 ms tetapi file 2,9× lebih besar (2,05 → 5,94 MB), +7 GB total. |
| Render paralel / 2 proses | Dilarang AGENTS.md §5. |
| Pindah ke Cycles / GPU rental | Dilarang. |
| Render EXR lalu compositing terpisah | Merombak arsitektur. Bisa dipertimbangkan sebagai plan terpisah, bukan bagian ini. |
| Mengurangi resolusi | Melanggar kontrak 1080×1920. |

## 8. Urutan pengerjaan

1. R-4 (dokumen) — nol risiko, bisa langsung.
2. R-2 (manifest) — mencegah plate campuran.
3. R-1 (kunci `job.env`) — setelah R-2, supaya kunci baru langsung tercatat.
4. R-3 (benchmark tool) — memakai kunci dari R-1.
5. R-5 — hanya kalau manusia ingin mengejar 7% tambahan.

R-1 sampai R-4 tidak mengubah gambar sama sekali. R-5 satu-satunya yang mengubah visual. Penurunan default `SPP` (D1) juga mengubah visual, dan tidak boleh dilakukan sebelum R-5 membuktikan hasilnya diterima.

## 9. Definition of Done

- `job.env` punya `GLARE_QUALITY` dan `PERSISTENT_DATA`; `scene.blend` mengikutinya.
- `manifest.json` mencatat kelima setelan; `--resume` menolak plate campuran.
- `bench_plate.py` mencetak estimasi total; selisih vs render nyata ≤10%.
- TUTORIAL/RUNBOOK memuat dekomposisi fase dan penjelasan duty GPU.
- `tests/selftest.sh` tetap lulus.
- Tidak ada perubahan visual pada produksi yang sudah disetujui.
