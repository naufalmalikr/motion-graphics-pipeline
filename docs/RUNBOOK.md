# RUNBOOK — referensi teknis pipeline

Dokumen ini untuk manusia yang menjalankan, memeriksa, atau memperbaiki
pipeline. [`AGENTS.md`](../AGENTS.md) adalah pintu masuk AI (peran, gate,
larangan); [`TUTORIAL.md`](../TUTORIAL.md) adalah panduan langkah demi langkah.
RUNBOOK ini ringkas: prinsip, peta file, batas angka, gate, jebakan yang sudah
terbukti, benchmark terukur, dan cara reproduksi film RGB.

Semua path relatif terhadap root repo, kecuali ditulis lain.

## 1. Prinsip

| Prinsip | Konsekuensi praktis |
|---|---|
| **Deterministik** | Gambar berasal dari kode scene + data, bukan video generator. Input yang sama (scene, `job.env`, `words.json`, versi tool) menghasilkan frame yang sama. Versi Blender/HyperFrames tetap dicatat karena bisa menggeser piksel. |
| **Satu proses** | Render plat satu proses Blender/EEVEE. Jangan menjalankan dua render paralel di GTX 1050 Ti 4 GB. Tanpa Cycles, GPU rental, atau render cloud. |
| **Audio dulu** | Tahap 2 (TTS + alignment) sebelum tahap 3–4. Durasi scene dan plat dihitung dari `words.json`, bukan ditebak. |
| **Plat dan overlay dipisah** | Salah caption cukup render ulang overlay (detik), bukan Blender (jam). |
| **Gate manusia** | AI mengukur angka, still, dan log. Manusia mendengar, menonton, dan memutuskan. Gate 1 dan Gate 4 tidak boleh dilewati AI. |
| **Satu sumber angka** | `job.env` + `words.json`, dibaca lewat `scripts/jobcfg.py`. Jangan menulis ulang FPS/durasi/frame di script tahap. |
| **Tanpa auto-post** | Yang diposting hanya file final yang sudah disetujui manusia. Pipeline tidak menyentuh akun/platform. |
| **Tanpa CTA di film** | Tidak ada ajakan follow/like/subscribe di naskah atau film. Caption posting boleh bertanya sesuai template. |

## 2. Peta 8 tahap

`run.py` mulai dari tahap 2 secara default; tahap 1 manual. `--from 1`
diperlakukan sama dengan `--from 2`.

| Tahap | Aksi | Input nyata | Output nyata | Gate / alat |
|---|---|---|---|---|
| **1** | Riset & naskah (manual/LLM) | topik yang disetujui manusia | `01-riset/naskah.txt`, `fakta.md`, `caption.txt`, `ejaan.json` | **Gate 0** — `cek_naskah.py` |
| **2** | TTS + alignment | `naskah.txt`, `ejaan.json` | `04-audio/narasi.wav`, `narasi-rapi.wav`, `words.json`, `script.json` (ditulis default; `--no-script-json` untuk melewati) | **Gate 1** — telinga manusia |
| **3** | Scene Blender | `words.json`, `narasi-rapi.wav` | `02-blender/scene.blend`, `preview.png` | **Gate 2** — `qa_scene.py`, `preview_cues.py` |
| **4** | Render plat | `scene.blend` | `03-plate/f_0001.png` … `f_1804.png`, `manifest.json` | `qa_frames.py` sebelum encode |
| **5** | Encode plat | `03-plate/f_*.png` | `05-overlay/assets/plate.mp4`, `loop-frame.png` | — |
| **6** | Build overlay | `words.json`, `naskah.txt`, `labels.json`, `plate.mp4`, `musik.json` (opsional) | `05-overlay/index.html` | **Gate 3** — `cek_label.py`, `hyperframes lint/preview` |
| **7** | Render HyperFrames | `index.html`, `plate.mp4` | `06-output/film-silent.mp4` (tanpa audio) | — |
| **8** | Mux + cover + caption + versi | `film-silent.mp4`, `narasi-rapi.wav`, `caption.txt` | `film-final.mp4`, `<slug>-vN.mp4`, `<slug>-vN-phone.mp4`, `cover.jpg`, `caption.txt`, `qa/loudness.txt`, baris `riwayat.md` | **Gate 4** — `qa_final.py`, `ebur128` |

Catatan:

- `film-silent.mp4` dihapus setelah mux berhasil (kecuali `KEEP_SILENT=1`).
- `waktu.json` ditulis `run.py` setiap kali satu tahap selesai atau satu
  titik periksa ditutup; `finished_at` baru terisi di akhir. Sejak perbaikan
  akumulatif, isinya **gabungan lintas run**: tahap/checkpoint dengan nomor
  sama diganti hasil terbaru, nomor lain dipertahankan, dan
  `total_machine_seconds` menjumlahkan semua tahap yang tercatat. Jadi
  `--only N` tidak menghapus catatan tahap sebelumnya.
- Output bertipe `<slug>-vN.mp4` adalah hardlink dari `film-final.mp4` (tanpa
  re-encode). Versi phone 720×1280, H.264 CRF 23, AAC 128k, `+faststart`.
- `-nomusic.mp4` hanya dibuat kalau ada **music bed** di
  `05-overlay/musik.json`; isinya narasi + SFX. Tanpa `musik.json` (seperti
  RGB) atau kalau isinya hanya SFX, file itu tidak dibuat dan itu bukan
  kegagalan. Master `-nomusic` diukur sendiri ke `qa/loudness-nomusic.txt`.

## 3. Batas angka

| Item | Target | Hard fail / catatan | Sumber aturan |
|---|---|---|---|
| Durasi final | **58–62 detik** | **>65 detik = FAIL**. 62–65 = WARN, bukan PASS aman. | `AGENTS.md`, `qa_final.py` |
| Naskah | **115–135 kata** | **>150 kata = FAIL**. 100–114 atau 136–140 = WARN. | `AGENTS.md`, `cek_naskah.py` |
| Caption karaoke | maks **6 kata / 34 karakter per blok** | Tidak ada gate otomatis khusus jumlah; dicek saat build dan Gate 3. | `overlay_engine.py`, `job.env` |
| Loudness | **−16 LUFS ±1** | QA final: di luar ±1 = FAIL. Finalisasi (`06_finalize.sh`) lebih ketat: ±0,5 LU. | `qa_final.py`, `06_finalize.sh` |
| True peak | **≤ −1,5 dBTP** | Di atas −1,5 = FAIL. | `qa_final.py` |
| Frame rate | **30 fps** | Selain 30/1 = FAIL. | `qa_final.py` |
| Resolusi | **1080×1920** | Selain itu = FAIL. | `qa_final.py` |
| Safe area | top 10% = 192 px; bottom 20% = 384 px | Teks kritis jangan di area UI platform. | `AGENTS.md`, `overlay_engine.py` (dipakai `overlay_kit`) |
| Exception caption | `CAPTION_BOTTOM=300`, `TOPBAR_TOP=54` | **Masih di dalam area UI** (caption 15,6% dari bawah; topbar 2,8% dari atas). Ini kompromi yang disetujui manusia 27 Nov 2026, bukan klaim aman. | `job.env`, `laporan.md` RGB |
| Musik | opsional, opt-in lewat `05-overlay/musik.json` | Tanpa file itu tidak ada musik; RGB tidak punya. `music.gain_db` maks **−18 dB**; aset audio tidak di-commit; anchor SFX yang hilang = gagal keras. Jangan menambah musik tanpa keputusan manusia. | `scripts/musik.py`, `AGENTS.md` |
| Narator | satu suara, satu request TTS | Maks 2 take tanpa persetujuan manusia. | `AGENTS.md` |

Catatan safe area: headline produksi RGB memakai `top` 135–145 px, jadi
headline itu sendiri juga masuk top 10%; menaikkan topbar saja tidak
menyelesaikannya. Caption 300 px dan topbar 54 px adalah exception yang
disetujui, bukan bukti seluruh teks sudah di luar area UI.

Catatan naskah: `cek_naskah.py` hanya hard fail di >150 kata. Rentang 141–150
masih diberi status `ok` oleh script, tetapi tetap di luar target 115–135;
jangan menganggapnya lolos tanpa keputusan manusia.

Turunan yang dipakai untuk film RGB (dihitung dari angka terukur, bukan
ditaksir): 124 kata / 60,133 dtk = **2,06 kata/dtk**; 267 suku kata / 60,133
dtk = **4,44 suku kata/dtk**. Rubrik juri memakai patokan 4,0–4,6 suku kata/dtk,
tetapi itu patokan penilaian, bukan hard fail pipeline.

## 4. Gate 0–4 dan alatnya

| Gate | Kapan | Alat nyata | Yang harus dilakukan manusia |
|---|---|---|---|
| **0** | Sebelum tahap 2 | `scripts/cek_naskah.py` dijalankan `run.py`; checklist `TITIK_PERIKSA.md` | Setujui topik/pertanyaan inti, fakta/angka, label sumber, caption, ejaan. Baca WARN, jangan hanya lihat verdict. |
| **1** | Setelah tahap 2 | Telinga manusia; `ffprobe` + `words.json` untuk angka | Dengarkan di HP: pace, ejaan, jeda. Bandingkan jumlah kata dan akhir kata terakhir dengan durasi audio. Setujui `words.json`. |
| **2** | Setelah tahap 3 | `qa_scene.py` (otomatis), `preview_cues.py`, `preview_frames.py` | Buka `preview.png` + 3–5 still. Cek komposisi, kamera, bagian terpotong, safe area. Setujui sebelum render mahal. |
| **3** | Setelah tahap 6 | `cek_label.py --strict` sebelum build overlay; `hyperframes lint/preview` | Buka overlay. Cek label muncul saat kata anchor, caption tidak overlap, dan tes render 3 detik. |
| **4** | Setelah tahap 8 | `qa_final.py`, `ebur128` | Tonton dua kali: hook, tempo, loop, angka, caption, cover. Cek loudness/format. Setujui sebelum posting. |

### Exit code alat QA

| Alat | Exit 0 | Exit 1 | Exit 2 |
|---|---|---|---|
| `cek_naskah.py` | PASS (WARN tetap 0) | ada FAIL | — |
| `qa_scene.py` | lulus | defect kritis (atau WARN dengan `--strict`) | Blender/dump gagal |
| `cek_label.py` | lulus | ada FAIL | — |
| `qa_frames.py` | selesai (suspect boleh ada; `run.py` memblokir critical) | input frame tidak ada | — |
| `qa_final.py` | PASS, PASS (partial), atau WARN | FAIL | — |

`qa_final.py` **tidak** menjalankan `--sync` dan `--colour` secara default.
Verdict tanpa salah satunya adalah **PASS (partial)**: sinkron kata dan/atau
warna belum diperiksa. Tulis "belum diperiksa", bukan "lulus".

## 5. Benchmark terukur

Jangan mencampur skala. Konteks hardware: laptop **GTX 1050 Ti 4 GB, Blender
4.5.16 LTS, EEVEE, 16 samples**; Node 26.13.1 dan HyperFrames 0.9.100 saat
dicek 27 Nov 2026. Angka di bawah hanya yang punya sumber file/log.

| Item | Angka | Sumber | Status |
|---|---:|---|---|
| Durasi film RGB | 60,133 dtk | `qa-final.json` / `ffprobe` | terukur |
| Frame | 1.804 | `qa-final.json` | terukur |
| Format | h264 1080×1920 30/1 yuv420p bt709/bt709/bt709; AAC 48 kHz mono | `qa-final.json` | terukur |
| Ukuran file | 20.117.513 byte (≈20,1 MB desimal) | `qa-final.json` | terukur |
| Loudness | I −16,2 LUFS, TP −1,9 dBTP, LRA 2,4 LU | `qa/loudness.txt`, `qa-final.json` | terukur |
| Sync kata | 123 kata dibandingkan; median 0,0; p95 0,04; maks 0,12 dtk | `qa-final.json` (`--sync`) | terukur |
| Scan frame | 1.804 frame; 0 suspect | `06-output/qa/scan.json` | terukur |
| Scene RGB | 84 objek, 63 mesh, 16 material, 7 kamera, 4 lampu, 321 keyframe; 0 lompatan/HUD/flash | `qa-scene.json` | terukur |
| Kamera | step terbesar 0,001624 (cam_wide, frame 1688) | `qa-scene.json` | terukur |
| Caption | band `[60,1440,1020,1760]`; bbox y 1505–1620 (bottom 300 px); 0 suspect | `qa-final.json` | terukur |
| Warna final vs plat | mean diff 64,7; median 78,6; min 1,2; maks 125,8 | `qa-final.json` | **WARN** — band tengah tertutup overlay; sample tanpa overlay ~1,7/255 |
| Scene build (satu run tahap 3) | 3,06 dtk mesin; 0 dtk manusia | `06-output/waktu.json` | terukur, satu tahap |
| Render plat | 1.804 frame; catatan ~2–3 dtk/frame → 60–90 menit | `laporan.md` §Catatan render; `README.md` | catatan manusia, bukan `waktu.json` |
| Encode plat | belum diukur | — | belum diukur |
| Build overlay | belum diukur | — | belum diukur |
| Render HyperFrames 60 dtk | belum diukur | — | belum diukur |
| Finalisasi | belum diukur | — | belum diukur |
| Full pipeline 60 dtk | belum diukur | `waktu.json` hanya punya catatan tahap yang pernah dijalankan `run.py` | belum diukur |
| HyperFrames film lama 495 frame | 28,5 dtk | `README.md` | terukur, skala lain |

`waktu.json` produksi RGB saat ini berisi satu tahap (3,06 dtk) karena
`run.py` terakhir hanya menjalankan tahap 3; `checkpoints` kosong dan
`total_human_seconds` 0. Sejak perbaikan akumulatif, menjalankan tahap lain
lewat `run.py` akan **menambahkan** catatan, bukan mengganti tahap 3.
Itu berarti tidak ada titik periksa pada run itu, **bukan** berarti tidak ada
kerja manusia.

## 6. Reproduksi film RGB dalam satu halaman

### Prasyarat

- Blender 4.5 LTS (4.5.16 diuji; 5.3 juga diuji), FFmpeg/ffprobe (6.x diuji;
  8.0.1 di mesin ini), Node 22+, `npx`, Python 3.11+, `.venv` dengan
  `requirements.txt`.
- GPU EEVEE 4 GB; render satu proses.
- Untuk TTS dari nol: API key OpenRouter di `tts/openrouter/api-key` atau
  `OPENROUTER_API_KEY`. Jangan menaruh key di file tracked.
- Media produksi RGB (plat/audio) boleh berupa symlink read-only; output baru
  tetap ditulis di folder produksi.

### Perintah

```bash
cd production/kenapa-layar-rgb-printer-cmy

# Angka kontrak: DUR 60.133, FRAMES 1804 (dari words.json + TAIL 0.134)
../../.venv/bin/python ../../scripts/jobcfg.py --key DUR
../../.venv/bin/python ../../scripts/jobcfg.py --key FRAMES

# Kalau audio belum ada: tahap 2 dulu (butuh key TTS)
# ../../.venv/bin/python ../../scripts/04_tts_align.py --engine openrouter

# Tahap 3: scene.blend + preview.png (mode build default)
blender -b --python 02-blender/scene.py
../../.venv/bin/python ../../scripts/qa_scene.py --production .

# Tahap 4: render 1.804 frame (pakai --force kalau hash scene berubah)
bash ../../scripts/02_render_plate.sh --resume --force
../../.venv/bin/python ../../scripts/qa_frames.py --production .

# Tahap 5: frame -> plate.mp4 + loop-frame.png
bash ../../scripts/03_encode_plate.sh

# Tahap 6: cek label lalu build overlay produksi
../../.venv/bin/python ../../scripts/cek_label.py --production . --strict
../../.venv/bin/python 05-overlay/build.py
# Fallback lama hanya kalau produksi belum punya 05-overlay/build.py:
# ../../.venv/bin/python ../../scripts/05_build_overlay.py

# Tahap 7: render HyperFrames dari folder overlay (path aset relatif)
(cd 05-overlay && npx hyperframes lint . && \
  npx hyperframes render -o ../06-output/film-silent.mp4)

# Tahap 8: mux + loudnorm + cover + caption + versi
# Ganti N; jangan menimpa versi yang sudah disetujui.
VERSION=3 bash ../../scripts/06_finalize.sh

# QA final (Gate 4) dari root repo; jalankan --sync dan --colour
cd ../..
.venv/bin/python scripts/qa_final.py \
  --production production/kenapa-layar-rgb-printer-cmy --sync --colour
# Tanpa --colour/--sync, verdict PASS (partial): ada check yang dilewati.
```

Alternatif orkestrasi (untuk reproduksi teknis; gate manusia tetap harus
dijalankan):

```bash
python run.py kenapa-layar-rgb-printer-cmy --from 5 --yes   # plate sudah ada
python run.py kenapa-layar-rgb-printer-cmy --from 2 --yes   # dari TTS
```

### Output yang harus ada

`06-output/film-final.mp4`, `<slug>-vN.mp4`, `<slug>-vN-phone.mp4`,
`cover.jpg`, `caption.txt`, `qa/loudness.txt`, dan baris baru di `riwayat.md`.
`waktu.json` ditulis kalau memakai `run.py`. Kalau produksi punya music bed,
tambahkan `<slug>-vN-nomusic.mp4` dan `qa/loudness-nomusic.txt`. RGB tidak
punya `musik.json`, jadi dua file itu memang tidak ada — itu bukan kegagalan.

### QA yang diharapkan

Format/loudness/sync PASS; scan frame 0 suspect; scene QA PASS; caption crops
tidak suspect. `colour` hanya boleh ditulis PASS kalau `--colour` benar-benar
dijalankan dan hasilnya bukan WARN/FAIL. Run 27 Nov 2026 memakai
`--sync --colour` dan mendapat **WARN** pada `colour` (mean diff 64,7; maks
125,8) karena band tengah tertutup overlay — catat WARN apa adanya, bukan
PASS penuh.

## 7. Jebakan yang sudah terbukti

### 7.1 Schema `words.json` lama vs baru

- Schema lama: list `[{word, start, end}, ...]`.
- Schema baru: objek `{dur, offset, tail, sentences, words}`; tiap kata punya
  `sid`.
- `align_captions.muat_words()` mengembalikan `(kata, meta)` untuk kedua
  schema. Jangan mengoper seluruh objek baru ke `token_transkrip()`; fungsi itu
  butuh **list kata**. Gejalanya `TypeError`/index error saat sync.
- `cues.Cues` bisa membaca schema lama hanya kalau ada `script.json` untuk
  menurunkan SID. Tanpa itu, cue gagal dengan pesan jelas. Untuk produksi baru,
  pakai schema baru + `sentences`; jangan memakai fallback diam-diam.
- Jangan mengedit `words.json` tangan. Jalankan ulang TTS/alignment.

### 7.2 HyperFrames lewat `npx`

- Render dari folder `05-overlay/`, bukan root repo, supaya `assets/plate.mp4`
  dan `assets/vendor/gsap.min.js` resolve.
- `run.py` memakai binary `hyperframes` kalau ada di PATH; kalau tidak, `npx
  hyperframes`. Di mesin ini `npx hyperframes --version` = 0.9.100, sedangkan
  laporan lama memakai 0.9.38. Catat versinya di laporan.
- `npx` bisa mengunduh versi lain kalau tidak dipin. Cek versi sebelum render;
  jangan menganggap hasil 0.9.38 identik dengan 0.9.100.
- Peringatan `lint` soal `nested_structure_needs_subcomposition` dan
  `timeline_track_too_dense` bersifat advisory; error lint tetap harus
  diperbaiki.

### 7.3 `ffmpeg loudnorm` jatuh ke mode Dynamic

`06_finalize.sh` memakai loudnorm dua pass + `alimiter`. Kalau true peak sumber
sudah di atas target (narasi RGB: measured TP −0,01 dBTP), loudnorm tidak bisa
benar-benar linear dan ffmpeg memakai **Dynamic**. Skrip lalu mencoba ulang
dengan limiter lebih ketat: percobaan 1 limiter 0,84, percobaan 2 limiter 0,79
plus koreksi volume 0,30 dB — hasil RGB: −16,2 LUFS, TP −1,9 dBTP,
`mode=Dynamic` (tercatat di `qa/loudness.txt`). Kalau masih gagal, skrip exit 1
— jangan melonggarkan ambang atau menulis PASS.

Catatan beda ambang: `06_finalize.sh` memakai toleransi **±0,5 LU** supaya
master masuk target sebelum ditulis, sedangkan `qa_final.py` memakai **±1,0
LU** sesuai `AGENTS.md`. Film di −16,9 LUFS lolos `qa_final.py` tetapi akan
ditolak saat finalisasi; jangan menganggap itu kontradiksi — finalisasi lebih
ketat, bukan lebih longgar.

### 7.4 Blender hash berubah → `--force`

`--resume` hanya melompati frame kalau `scene_sha256`, jumlah frame, fps, dan
samples di `03-plate/manifest.json` cocok, dan `partial` bukan true. Menyimpan
ulang `scene.blend` bisa mengubah hash walau isi scene sama. Di TTY skrip minta
konfirmasi; di non-TTY ia berhenti. Pakai `--force` hanya setelah yakin scene
memang tidak berubah; frame lama diarsipkan ke `03-plate.old/`, bukan dihapus.
`--clean-old --force` adalah satu-satunya jalan menghapus.

### 7.5 `--resume` tidak memeriksa isi frame

Manifest memeriksa scene dan metadata, bukan piksel. Frame yang ada tetapi
rusak tetap dianggap "sudah ada". Karena itu jalankan `qa_frames.py` sebelum
encode dan lihat `scan.json`/crop suspect. Sejak P1-7 diperketat,
`qa_frames.py` memeriksa **setiap** frame untuk near-black
(`dark_ratio >= 0.98` dan `mean <= 16`), termasuk rangkaian frame hitam yang
seragam dengan tetangganya; near-black = `critical` dan memblokir encode,
sedangkan perbedaan tetangga = `advisory` dan hanya diperingatkan. Untuk
memperbaiki rentang tertentu, pakai `rerender_plate.sh --range A-B`; script
itu merender ulang control frame A−1 dan B+1 dan memberi exit 2 kalau scene
berubah di luar rentang.

### 7.6 File sementara dan `.venv` symlink

- `06_finalize.sh` menulis `.film-final.tmp.mp4` dan `.loudnorm-*.log`; `trap`
  menghapusnya saat keluar. Kalau proses dibunuh keras, periksa file
  tersembunyi di `06-output/` sebelum commit.
- `02_render_plate.sh` menulis `manifest.json.tmp.$$`; `qa_frames.py` memakai
  cache `03-plate/.qa-cache.json`. Keduanya bukan output yang di-commit.
- Di worktree, `.venv` sering berupa symlink ke `.venv` repo utama. Git
  menampilkannya sebagai `?? .venv` karena pola `.venv/` hanya cocok untuk
  direktori. Jangan `git add .venv`; jalankan `./.venv/bin/python` seperti biasa.
- `.DS_Store` sudah di-ignore di root; kalau muncul di folder lain, jangan
  commit. Cek `git status --short --ignored` sebelum commit.
- Memanggil `.venv/bin/python` lewat path relatif berisi `..` (mis.
  `../../.venv/bin/python` dari folder produksi) memunculkan
  `RuntimeWarning: Unexpected value in sys.prefix` di Python 3.14 (mesin ini).
  Itu peringatan path yang tidak dinormalisasi, bukan kegagalan; script tetap
  jalan. Kalau ingin senyap, panggil dengan path absolut atau dari root repo.

### 7.7 Arti `--production` tidak seragam

- `scripts/qa_scene.py` dan `scripts/qa_frames.py` me-resolve `--production`
  terhadap **cwd**, jadi `--production .` dari folder produksi benar.
- `scripts/cek_label.py` dan `qa_final.py` memakai `prodpaths.production_root()`:
  argumen non-absolut dicoba terhadap root repo lebih dulu, lalu jatuh ke cwd.
  `--production .` dari folder produksi berhasil karena fallback cwd.
- `scripts/overlay_engine.py` (dipakai `05-overlay/build.py` dan
  `scripts/05_build_overlay.py`) me-resolve argumen non-absolut terhadap
  **root repo saja**. Jangan pakai `--production .` dari folder produksi;
  jalankan tanpa `--production` dari folder produksi, atau pakai
  `--production production/<slug>` dari root repo.
- Cara paling aman: jalankan dari folder produksi tanpa `--production` (script
  mencari sendiri), atau dari root repo dengan
  `--production production/<slug>`. Jangan mencampur keduanya.

### 7.8 Label dan caption

- Label on-screen berasal dari `01-riset/labels.json` + kata anchor, bukan detik
  hardcoded. `cek_label.py --strict` dijalankan sebelum tahap 6; anchor yang
  tidak ditemukan = FAIL, bukan label diam-diam salah.
- Caption memakai `words.json` dan `overlay_engine.buat_chunks` (6 kata/34
  karakter). `qa_final.py` memeriksa keberadaan/posisi caption di band, bukan
  jumlah kata per blok. Jumlah kata tetap dicek manusia di Gate 3.
- `overlay_engine.laporkan_safe_area()` hanya mencetak info; ia bukan gate.
  Caption 300 px masih di dalam 20% bawah (384 px).

### 7.9 Musik dan SFX opt-in

- Tidak ada musik kalau `05-overlay/musik.json` tidak ada. RGB tidak punya
  file itu; jangan menambah musik tanpa keputusan manusia.
- Aset musik/SFX ada di `05-overlay/assets/music/` dan `assets/sfx/` dan
  **tidak di-commit** (lisensi). Jangan `git add` file audio.
- `sfx[].anchor` diselesaikan lewat `scripts/cues.py`; anchor yang hilang
  **gagal keras**, bukan diabaikan. Jangan menambal dengan detik hardcoded.
- Finalisasi mencampur musik + SFX, lalu mengukur loudness pada campuran itu.
  `-nomusic` hanya dibuat kalau ada music bed dan hasilnya diukur sendiri ke
  `qa/loudness-nomusic.txt`. Kalau `-nomusic` identik dengan master, skrip
  berhenti dengan ERROR.

## 8. Kalau X rusak, cek Y

| Gejala | Cek dulu |
|---|---|
| Durasi film beda dari `job.env` | `jobcfg.py --key DUR/FRAMES`; `words.json` (`dur`, `offset`, `tail`); jumlah frame plat; `ffprobe` film. Jangan menambal dengan asumsi. |
| Naskah lolos kata tapi estimasi durasi aneh | `cek_naskah.py --json`; pace 2,05 kata/dtk hanya estimasi. Durasi final tetap dari `ffprobe`. |
| Caption telat/awal | `words.json` + `script.json`/`sentences`; anchor di `labels.json`; `cek_label.py --strict`; waktu di `index.html`. |
| Caption terpotong/mentok tepi | `qa-final.json` → `caption_crops`; `CAPTION_BOTTOM`; band `[60,1440,1020,1760]`; still manusia. |
| Loudness gagal | `qa/loudness.txt`: measured TP sumber, mode (Linear/Dynamic), limiter, hasil. Jangan longgarkan target. |
| True peak > −1,5 dBTP | Cek retry limiter 0.79 + volume di log; kalau tetap gagal, perbaiki sumber, bukan menaikkan ambang. |
| Frame hitam/suspect | `qa_frames.py`, `06-output/qa/scan.json`, crop `frame-suspect-*.jpg`; lalu `rerender_plate.sh --range`. |
| `--resume` melompati frame rusak | Manifest hanya cek keberadaan; jalankan `qa_frames.py` dan render ulang rentang. |
| `--resume` menolak jalan | Hash scene berubah; cek still, lalu `--force` (arsip) atau `--range`. |
| Overlay hitam total | `tl.seek(0)` di akhir script, `paused: true`, `npx hyperframes lint .`. |
| HyperFrames tidak ditemukan | `node --version`, `npx --no-install hyperframes --version`, PATH; `run.py` hanya fallback ke `npx`. |
| Film tidak ada suara | Pastikan membuka `film-final.mp4`, bukan `film-silent.mp4` (file senyap dihapus setelah mux). |
| Sync kata gagal | `qa_final.py --sync`; schema `words.json`; `align_captions.muat_words`; jangan oper dict ke `token_transkrip`. |
| Label tidak muncul | `cek_label.py --strict`; SID/kata anchor; `labels.json`; jangan menambah detik hardcoded. |
| Versi output tertimpa | `VERSION` di `job.env`/environment; `riwayat.md` versi terakhir. Jangan menimpa versi yang disetujui. |
| Phone tidak dibuat | Log `06_finalize.sh`; ffmpeg `scale=720:1280`; cek ruang disk. |
| `?? .venv` di git status | Symlink worktree; jangan commit. Jalankan Python dari `.venv/bin/python`. |
| Ada temuan `cek_rahasia.sh` | Hapus key dari file tracked; pindahkan ke `tts/openrouter/api-key` atau environment. |
| Script bilang "folder produksi tidak ditemukan" | cwd salah atau `--production` relatif ke root repo. Jalankan dari `production/<slug>/`, atau pakai `--production production/<slug>` dari root. |
| Musik/SFX tidak terdengar | `05-overlay/musik.json`, file di `assets/music/`/`assets/sfx/`, anchor SFX (`cues.py`), dan `qa/loudness-nomusic.txt`. Tanpa music bed, `-nomusic` memang tidak dibuat. |

## 9. Verifikasi cepat

```bash
# Lint naskah (Gate 0)
.venv/bin/python scripts/cek_naskah.py --production production/<slug>

# Scene (Gate 2)
.venv/bin/python scripts/qa_scene.py --production production/<slug>

# Label (sebelum overlay)
.venv/bin/python scripts/cek_label.py --production production/<slug> --strict

# Frame plat (sebelum encode)
.venv/bin/python scripts/qa_frames.py --production production/<slug>

# Musik/SFX (opsional; --allow-missing untuk cek schema tanpa aset)
.venv/bin/python scripts/musik.py validasi --production production/<slug>

# Final (Gate 4): jalankan --sync dan --colour sekaligus
.venv/bin/python scripts/qa_final.py --production production/<slug> --sync --colour

# Selftest end-to-end 2 detik di folder temp
bash tests/selftest.sh

# Rahasia (wajib bersih sebelum commit)
bash scripts/cek_rahasia.sh
```

## 10. Yang tidak diklaim

- AI tidak bisa mendengar audio dan tidak bisa menonton video. Pace, ejaan,
  jeda, komposisi, timing label, rasa, dan loop adalah penilaian manusia.
- Contact sheet dan crop adalah still, bukan playback. `qa_final.py` hanya
  mengukur kontainer, loudness, posisi caption, dan (kalau `--sync`) selisih
  kata hasil ASR.
- `colour` run terakhir **WARN** (mean diff 64,7; band tengah tertutup
  overlay); jangan menulisnya PASS. Warna final tetap penilaian manusia, bukan
  bukti otomatis bahwa plat berubah.
- Waktu render per tahap selain scene build belum tercatat di `waktu.json`;
  angka render plat di laporan adalah catatan manusia, bukan hasil stopwatch
  pipeline.
- Skor juri adalah penilaian dari data teks/still, bukan kebenaran. Manusia
  tetap memutuskan tayang.
- Referensi pihak ketiga berlisensi GPL hanya dipakai sebagai pola; kode dan
  teks di repo ini ditulis ulang, bukan disalin.
