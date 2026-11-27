# AGENTS.md — Runbook AI

Dokumen ini untuk AI yang bekerja di repo ini. Manusia adalah pemilik kanal dan
pemutus akhir. Kalau kamu hanya membaca file ini, kamu harus bisa menyebutkan:
**8 tahap pipeline**, **3 tugas manusia**, **Gate 0–4**, **batas durasi**, dan
**kapan harus berhenti dan bertanya**.

Repo: pipeline video explainer Bahasa Indonesia, vertikal 1080×1920, 30 fps.
Render lokal: Blender EEVEE + HyperFrames + ffmpeg. Tidak ada video generator,
tidak ada render cloud, tidak ada auto-post.

## 1. Peran

| Pihak | Tugas |
|---|---|
| **AI** | Operator pipeline: menyiapkan produksi, menulis/menjalankan script tahap, mengukur output, merender, dan melaporkan. Boleh mengusulkan; tidak memutuskan. |
| **Manusia** | (1) Memilih topik dan menyetujui pertanyaan inti. (2) Menyetujui fakta/angka dan label sumber. (3) Mendengar narasi, menonton film, lalu memutuskan tayang/posting. |

**AI tidak bisa mendengar audio dan tidak bisa menonton video.** Yang bisa
diperiksa AI: angka (`ffprobe`, `ebur128`, `words.json`), frame still, lint, dan
log. Yang harus diperiksa manusia: pace, ejaan, jeda, rasa, komposisi, timing
label, dan loop. Jangan pernah menulis "sudah enak didengar" atau "sudah enak
ditonton" — itu bukan kemampuanmu.

## 2. Urutan baca

1. `AGENTS.md` (file ini).
2. `README.md` — struktur repo, tabel 8 tahap, apa yang di-commit.
3. `TUTORIAL.md` — bagian 1 (arsitektur), 5–10 (naskah, scene, render, audio,
   overlay, finalisasi).
4. `docs/RUNBOOK.md` — referensi teknis: batas angka, gate, pitfall,
   benchmark, cara reproduksi. `docs/production-record.md.example` untuk
   catatan per film.
5. `production/<slug>/job.env` — **ada** (P1-1). FPS, `OFFSET`, `TAIL`,
   `TARGET_DUR`, `CAPTION_*`, `SPP`, `SCENE`, `OVERLAY` dibaca lewat
   `scripts/jobcfg.py`; environment menang atas file. Hitung `DUR` dan
   `FRAMES` dengan `.venv/bin/python scripts/jobcfg.py`. Jangan menduplikasi
   angka itu di script tahap.
6. `production/<slug>/01-riset/` — `naskah.txt`, `fakta.md`, `caption.txt`,
   `ejaan.json`; `labels.json` (P1-5) berisi label + anchor kata.
7. `scripts/` — kode pipeline bersama; `run.py` — orkestrator.

## 3. Peta 8 tahap (`run.py`)

`run.py` memulai dari tahap 2 secara default; tahap 1 manual. `--from 1`
diperlakukan sama dengan `--from 2` (`max(2, args.dari)`).

| Tahap | Aksi | Input nyata | Output nyata |
|---|---|---|---|
| **1** | Riset & naskah (manual/LLM, tidak otomatis) | topik yang disetujui manusia | `01-riset/naskah.txt`, `fakta.md`, `caption.txt`, `ejaan.json` |
| **2** | TTS + alignment | `naskah.txt`, `ejaan.json` | `04-audio/narasi.wav`, `narasi-rapi.wav`, `words.json` |
| **3** | Scene Blender (durasi ikut narasi) | `words.json`, `narasi-rapi.wav` | `02-blender/scene.blend`, `preview.png` |
| **4** | Render plat | `scene.blend` | `03-plate/f_0001.png` … 1080×1920 |
| **5** | Encode plat | `03-plate/f_*.png` | `05-overlay/assets/plate.mp4`, `loop-frame.png` |
| **6** | Build overlay | `words.json`, `naskah.txt`, `plate.mp4` (opsional, untuk durasi) | `05-overlay/index.html` |
| **7** | Render HyperFrames | `index.html`, `plate.mp4` | `06-output/film-silent.mp4` (tanpa audio) |
| **8** | Mux + cover + caption + versi | `film-silent.mp4`, `narasi-rapi.wav`, `01-riset/caption.txt` (opsional) | `06-output/film-final.mp4`, `<slug>-v<N>.mp4`, `<slug>-v<N>-phone.mp4`, (`-nomusic.mp4` kalau ada musik), `cover.jpg`, `caption.txt`, baris baru di `riwayat.md` |

Catatan: audio sengaja dijalankan **sebelum** render 3D supaya panjang plat
mengikuti narasi. `film-silent.mp4` dihapus setelah mux berhasil (kecuali
`KEEP_SILENT=1`). Yang diposting hanya `film-final.mp4`.

## 4. Enam tahap kreatif

Rujukan utama: `prompts/NASKAH.md`. Naskah adalah kontrak, bukan saran.

| # | Tahap | Isi |
|---|---|---|
| 1 | **Satu pertanyaan** | Bukan "segala hal tentang X". Satu pertanyaan yang bisa dijawab tuntas dalam ~60 detik. Disetujui manusia sebelum menulis. |
| 2 | **Hook 3 detik** | Momen konkret yang pernah dialami penonton, sebut bunyinya kalau ada ("klik", "ngiiing", "tes"). Bukan judul, bukan sapaan, bukan logo. |
| 3 | **Sebab** | Kenapa ini terjadi. Satu istilah teknis per kalimat, langsung dijelaskan di kalimat yang sama. |
| 4 | **Mekanisme/angka** | Bagaimana bagian-bagiannya bekerja. Sebut angka asli dan nama bagian asli. Angka wajib ada di `fakta.md`. |
| 5 | **Akibat/punchline** | Hasil akhirnya, satu kalimat. Ini yang diingat penonton. |
| 6 | **Loop + caption** | Kalimat terakhir harus bisa disambung ke kalimat pertama. Caption karaoke mengikuti `words.json`; caption posting (`01-riset/caption.txt`) memakai pola hook → penjelasan → pertanyaan → hashtag. |

Aturan tambahan dari `prompts/NASKAH.md`: tanpa "hai guys", "jadi gini",
"oke", "nah"; tanpa "sangat", "sekali", "banget"; kalimat pendek; tanpa
ajakan follow/like di dalam naskah.

## 5. Aturan keras

| Aturan | Nilai |
|---|---|
| Durasi target | **58–62 detik**. **Hard fail >65 detik**; perbaiki, jangan tayangkan. |
| Naskah | **115–135 kata**. **Hard fail >150 kata**. |
| Caption karaoke | Maks **6 kata / 34 karakter per blok**. Jangan ganti style (bukan `cards`, bukan `phrases`). |
| Narator | **Satu narator, satu request TTS**. Maks **2 take** tanpa persetujuan manusia. |
| CTA | Tanpa ajakan follow/like/subscribe di naskah dan film, tanpa kartu logo di akhir. Caption posting boleh bertanya ("Mau dibedah apa lagi?") sesuai template; jangan menambah ajakan follow/like. |
| Angka di layar | Semua harus ada di `fakta.md` dengan label **RESMI / MEDIA / DIMODELKAN**. DIMODELKAN hanya boleh tampil sebagai hasil hitungan yang rumusnya terlihat di layar, bukan sebagai spesifikasi pabrikan. |
| Label on-screen | Hanya muncul saat kata anchor diucapkan. Tidak boleh muncul lebih awal atau menunggu. |
| Loudness | **−16 LUFS ±1**; true peak **≤ −1,5 dBTP**. |
| Area aman | Top 10% dan bottom 20% jangan dipakai teks kritis. |
| Musik | **Tanpa aset musik/SFX di repo.** Mekanisme P2-3 ada (`musik.json`, `-nomusic`, ducking), tetapi jangan menambah aset tanpa lisensi jelas dan keputusan eksplisit manusia. |
| Frame rate | **30 fps**. Jangan mengubah ke 24 fps. |
| Rahasia | Jangan pernah menaruh API key/kata sandi di prompt atau file tracked. `tts/openrouter/api-key` di-ignore. |
| Posting | **Tidak ada auto-post.** Manusia yang memposting. |
| Render | Lokal, **satu proses**, EEVEE, GTX 1050 Ti. Tanpa Cycles, GPU rental, atau render 3 proses. |
| Arsitektur | Jangan merombak arsitektur render yang sudah terbukti; lihat bagian 10. |

Catatan jujur: `prompts/NASKAH.md` masih memuat angka lama **95–130 kata
untuk film 40 detik** sebagai format lama. Untuk film 60 detik, target kerja
adalah **115–135 kata**; jangan memakai angka 40 detik untuk produksi baru.
`scripts/04_tts_align.py` masih memperingatkan di <80 dan >180 kata, jadi
jangan mengandalkan peringatan script sebagai gate.

## 6. Gate manusia

AI menyiapkan bahan dan pengukuran; manusia yang menyetujui. AI tidak bisa
mendengar/menonton, jadi Gate 1 dan Gate 4 tidak boleh dilewati AI.

| Gate | Kapan | Yang dicek manusia | Alat |
|---|---|---|---|
| **0** | Sebelum tahap 2 | Kontrak: naskah, fakta, labels, caption, ejaan. `labels.json` (P1-5) dicek `cek_label.py` sebelum overlay; rencana label tetap ditinjau manusia. Tidak ada CTA; angka ada di `fakta.md`; ejaan TTS benar; naskah 115–135 kata. | `cek_naskah.py` (ada; `run.py` menjalankannya sebagai Gate 0 sebelum tahap 2) |
| **1** | Setelah tahap 2 | Dengarkan narasi di HP: pace, ejaan, jeda, jumlah kata `words.json` vs naskah. Setujui `words.json`. | telinga manusia |
| **2** | Setelah tahap 3 | Buka `02-blender/preview.png` dan 3–5 still; cek komposisi, kamera, bagian yang terpotong, safe area. Setujui sebelum render mahal. | `preview_frames.py`, `qa_scene.py` (ada; `run.py` Gate 2), `preview_cues.py` |
| **3** | Setelah tahap 6 | Buka overlay/preview: label muncul saat kata anchor, caption aman, tidak ada overlap, tes render 3 detik. Setujui sebelum render final. | `hyperframes preview` / `lint` |
| **4** | Setelah tahap 8 | Tonton **dua kali**: hook, tempo, loop, angka, caption, cover. Cek loudness/format. Setujui sebelum posting. | `qa_final.py` (ada), `ebur128` |

`--pause 2,3,6,8` dan `template/TITIK_PERIKSA.md.example` sudah ada (**P0-2**).
Default untuk TTY interaktif adalah `2,3,6,8`; `--yes` melewati semua dan
`--pause none` mematikannya. Di non-TTY, `--pause` eksplisit gagal — pakai
`--yes`. Meski begitu, AI tetap harus berhenti dan meminta persetujuan manusia
di Gate 1 dan Gate 4; `run.py` hanya menyediakan titik berhentinya.

## 7. Perintah utama

| Perintah | Status |
|---|---|
| `python run.py --new "judul"` | ada |
| `python run.py <slug> --pause 2,3,6,8` / `--pause all` / `--pause none` | ada |
| `python run.py <slug> --yes` | ada |
| `python run.py <slug> --only N` (N = 2–8) | ada |
| `python run.py <slug> --from N`, `--list`, `--skip-tts` | ada |
| `python run.py <slug> --skip-cek-naskah` / `--legacy` | ada |
| `python scripts/cek_naskah.py --production production/<slug> --strict` | ada |
| `python scripts/qa_final.py --production production/<slug> [--sync] [--colour]` | ada |
| `python scripts/kinerja.py` | ada (P2-2) |
| `bash scripts/cek_rahasia.sh` | ada (P2-6) |
| `python scripts/jobcfg.py [--shell] [--key K]` / `job.env` | ada (P1-1) |
| `run.py --only 4 --range A-B`, `scripts/rerender_plate.sh --range A-B` | ada (P1-7) |
| `python scripts/qa_frames.py --production production/<slug>` | ada (P1-7; `run.py` menjalankannya sebelum tahap 5) |
| `python scripts/cek_label.py --production production/<slug> [--strict]` / `labels.json` | ada (P1-5; `run.py` menjalankannya sebelum tahap 6) |
| `python scripts/qa_scene.py --production production/<slug> [--strict]` | ada (P1-6; `run.py` Gate 2 setelah tahap 3) |
| `python scripts/preview_cues.py --production production/<slug> [--max-stills N]` | ada (P1-6) |
| `bash tests/selftest.sh` | ada (P1-8; pipeline 2 detik end-to-end, <5 menit) |
| `bash scripts/06_finalize.sh` dengan `VERSION=N` | ada (P2-1; versi dipatok, idempoten) |
| `python scripts/riwayat.py ...` / `riwayat.md` | ada (P2-1; dipanggil `06_finalize.sh`) |
| `python run.py --list` | menampilkan versi terakhir + status output (P2-1) |
| `python scripts/musik.py validasi --production production/<slug>` / `musik.json` | ada (P2-3; `06_finalize.sh` membaca file ini otomatis) |
| `python scripts/scene_kit.py` / `scripts/overlay_kit.py` | kit primitive scene/overlay (P2-7) |

Jangan menulis di laporan bahwa sebuah gate "lulus otomatis" kalau script
pemeriksanya belum ada. Sebut sebagai "belum tersedia; diperiksa manusia".

## 8. Kapan AI harus berhenti dan bertanya

Berhenti, tulis pertanyaan yang jelas, dan tunggu jawaban manusia bila:

- **Topik berubah** atau pertanyaan inti bergeser.
- **Fakta/angka dihapus atau diubah tanpa sumber**, atau sumber tidak jelas.
- **Perlu render penuh ulang** (bukan cuma overlay) karena perubahan naskah,
  durasi, atau scene.
- **Durasi melewati 65 detik** atau di luar 58–62 detik setelah render.
- **Ada angka di layar yang tidak ada di `fakta.md`**, atau label sumbernya
  tidak cocok.
- **Perlu mengubah gaya caption atau arsitektur render** (termasuk pindah ke
  style `cards`/`phrases`, mengubah font/warna, atau mengubah urutan tahap).
- **Perlu menghapus produksi lama**, menimpa `scene.blend`/frame produksi lain,
  atau menghapus output yang sudah disetujui.
- **Perlu posting** atau menyentuh akun/platform. AI tidak posting.
- **Perlu take TTS ketiga**, narator berbeda, atau mengubah `ejaan.json`
  yang sudah disetujui.
- **Loudness/true peak gagal** setelah perbaikan wajar (lihat catatan P0-7).

Jangan menambal keraguan dengan asumsi. Satu pertanyaan yang bagus lebih murah
daripada render 1.804 frame yang salah.

## 9. Format laporan akhir

Setiap produksi diakhiri `laporan.md` (contoh: `template/laporan.md.example`,
referensi: `production/kenapa-layar-rgb-printer-cmy/laporan.md`). Isi wajib:

1. **Hasil** — file apa yang jadi, durasi, resolusi, fps, status.
2. **Angka terukur** — durasi, jumlah kata, frame, loudness, true peak,
   waktu render per tahap (dari `06-output/waktu.json`, **P0-3**). Jangan
   menulis estimasi sebagai hasil.
3. **Apa yang diperiksa** — gate mana yang dijalankan, alat apa, hasilnya.
4. **Apa yang tidak bisa diperiksa AI** — pace, rasa, ejaan, komposisi,
   timing label, loop; sebutkan bahwa manusia sudah mendengar/menonton.
5. **Deviasi** — beda dari rencana/plan dan kenapa.
6. **Pelajaran** — apa yang harus diubah di pipeline berikutnya.

Jangan menyembunyikan kegagalan. Contoh nyata: `laporan.md` produksi RGB lama
mencatat `−16,7 LUFS` dengan true peak `−0,7 dBTP` (melewati batas ≤ −1,5).
**P0-7** (27 Nov 2026) sudah memperbaikinya lewat loudnorm dua pass + limiter:
hasil terukur `−16,2 LUFS`, true peak `−1,9 dBTP`. Run QA dengan
`--sync --colour` kemudian mencatat `colour` **WARN** (mean diff 64,7) karena
band tengah tertutup overlay, sehingga verdict keseluruhan **WARN** — bukan
PASS penuh. Tulis angka apa adanya; kalau QA gagal, jangan membulatkan atau
melonggarkan ambang.

## 10. Yang tidak boleh dilakukan AI

- Memilih topik sendiri tanpa persetujuan manusia.
- Mengubah fakta, angka, atau label sumber.
- Memposting ke platform mana pun.
- Menghapus/menimpa produksi lama tanpa izin.
- Mengubah caption style, font, warna, atau mekanisme karaoke.
- Menambah aset musik/SFX tanpa lisensi jelas dan persetujuan manusia.
- Merombak arsitektur render atau menambah tool/GPU/credit baru.
- Menaruh API key/kata sandi di prompt, commit, atau file tracked.
- Mengklaim sudah mendengar/menonton, atau mengklaim gate lulus tanpa alat.

## 11. Status repo saat dokumen ini ditulis (27 Nov 2026)

- Produksi aktif: `production/kenapa-layar-rgb-printer-cmy/` — 60,13 detik,
  1.804 frame, 124 kata, `words.json` schema bersentence (124 kata,
  20 kalimat, `dur` 59,999) + `script.json` (committed, kalimat + SID;
  ditulis default oleh tahap 2). `TITIK_PERIKSA.md` produksi ada (P0-2).
- **Sudah mendarat:** `AGENTS.md` (P0-1), Gate/`--pause` + `waktu.json`
  (P0-2/3), `cek_naskah.py` + integrasi Gate 0 di `run.py` (P0-4),
  `AI_JURI.md` v4 (P0-5), `qa_final.py` (P0-6), loudnorm dua pass (P0-7),
  posisi caption/topbar konfigurabel (P0-8), koreksi README/TUTORIAL (P0-9),
  `job.env` + `jobcfg.py` (P1-1), scene/overlay per produksi (P1-2),
  schema `words.json` bersentence + `script.json` (P1-3),
  `cues.py` + migrasi `words.json` (P1-4), `labels.json` + `cek_label.py`
  (P1-5), mode scene + `qa_scene.py` + `preview_cues.py` (P1-6),
  resume/range + `qa_frames.py` (P1-7), `tests/selftest.sh` (P1-8),
  output versioning + `riwayat.md` (P2-1), `kinerja.py` (P2-2),
  musik/SFX + `-nomusic` (P2-3), `ref_teardown.py` + `prompts/REFERENSI.md`
  (P2-4), `docs/RUNBOOK.md` + production record (P2-5),
  `cek_rahasia.sh` (P2-6), `scene_kit.py` + `overlay_kit.py` (P2-7).
- **Belum terbukti dengan data nyata (jangan klaim DoD):** P2-2 belum punya
  angka `kinerja.md` karena film belum tayang; P2-3 belum punya aset
  musik/SFX berlisensi dan `-nomusic` belum diuji dengan aset nyata; P2-7
  baru dipakai satu produksi nyata (film kedua butuh topik yang disetujui
  manusia). Template/selftest bukan film kedua.
- **Output aktif:** `kenapa-layar-rgb-printer-cmy-v2.mp4` + `-v2-phone.mp4`
  (riwayat v1/v2 di `riwayat.md`). **Gate 4 belum dijalankan manusia** untuk
  v2; jangan posting sebelum itu.
- **QA final film RGB (setelah P0-7):** format h264 1080×1920 30 fps yuv420p
  bt709, `−16,2 LUFS`, true peak `−1,9 dBTP`, sync p95 0,04 dtk. Run terakhir
  memakai `--sync --colour`: verdict **WARN** karena `colour` mean diff 64,7
  (median 78,6; min 1,2; maks 125,8) — selisih tinggi di band tengah karena
  kartu overlay, sample tanpa overlay hanya ~1,7/255. Ini deteksi regresi,
  bukan penilaian visual; warna tetap milik manusia. Artefak di
  `06-output/qa/` (ignored): `qa-final.json`, `contact-sheet.jpg`,
  `caption-crops.jpg`, `loudness.txt`.
- **Juri:** `06-output/juri/juri-v1.json` ada (committed): rata-rata konten
  **8,0**, rata-rata teknis **8,0**, putusan **PERBAIKI** karena dimensi
  `narator` bernilai 5 netral — tidak ada bukti audio satu suara/satu rekaman.
  `hook` hanya dinilai dari naskah dan `visual` hanya dari contact sheet, jadi
  narator/hook/visual tetap butuh bukti manusia/audio. **Gate 4 masih
  pending**; jangan posting sebelum itu.
- Scene/overlay produksi ada di `production/<slug>/02-blender/scene.py` dan
  `production/<slug>/05-overlay/build.py` (**P1-2**), memakai
  `scripts/overlay_engine.py`/`scripts/cues.py`. `scripts/01_scene_template.py`,
  `scripts/05_build_overlay.py`, dan `scripts/overlay_legacy_rgb.py` tetap ada
  sebagai fallback lama; jangan menambah fitur baru di sana.
- Caption dan topbar bisa dikonfigurasi lewat env `CAPTION_BOTTOM` /
  `TOPBAR_TOP` atau flag `--caption-bottom` / `--topbar-top`.
  **Diputuskan manusia 27 Nov 2026: default 300/54** (film RGB v2). Uji P0-8:
  caption 220/300/360 masih di dalam area UI bawah 20% (butuh ≥384 px);
  topbar 120/150 menabrak headline. Jadi 300/54 adalah kompromi yang diterima,
  bukan klaim "sudah aman". Jangan mengubahnya tanpa persetujuan manusia dan
  tanpa meninjau still.
- Cue label sekarang berasal dari `01-riset/labels.json` (anchor kata,
  **P1-5**), bukan mapping hardcoded. `cek_label.py --strict` dijalankan
  `run.py` sebelum tahap 6.
- QA frame/scene sekarang tersedia: `qa_scene.py` (Gate 2), `preview_cues.py`,
  `qa_frames.py` (sebelum encode), `qa_final.py` (Gate 4). AI tetap tidak bisa
  menonton; Gate 2 dan Gate 4 wajib manusia.

## 12. Lisensi

Repo referensi `~/Projects/3d-engineering-video-claude-skills` berlisensi
**GPL-3.0-or-later**. Ambil pola dan ide, tulis ulang implementasinya; jangan
copy kode GPL ke repo ini. Aset pihak ketiga (NVIDIA SimReady, Google Scanned
Objects, Poly Haven, ambientCG) wajib mencantumkan atribusi sesuai lisensinya
di `laporan.md`/kredit.
