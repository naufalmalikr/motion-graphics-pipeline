# RUNBOOK — referensi teknis

Untuk AI operator. Aturan operasi: `AGENTS.md`. Langkah per tahap: `TUTORIAL.md`. Semua path relatif root repo. `python` = `.venv/bin/python`.

## 1. Prinsip

| Prinsip | Konsekuensi |
|---|---|
| **Deterministik** | Frame dari kode scene + data, bukan video generator. Input sama → frame sama; versi Blender/HyperFrames tetap dicatat. |
| **Satu proses** | Satu render Blender/EEVEE di GTX 1050 Ti 4 GB. Tanpa Cycles, GPU rental, atau render paralel. |
| **Audio dulu** | Tahap 2 sebelum 3–4. Durasi scene/plat dari `words.json`, bukan tebakan. |
| **Plat dan overlay dipisah** | Salah caption → render ulang overlay (detik), bukan Blender (jam). |
| **Gate manusia** | AI mengukur angka, still, dan log. Manusia mendengar, menonton, memutuskan. |
| **Satu sumber angka** | `job.env` + `words.json` lewat `scripts/jobcfg.py`; jangan hardcode FPS/durasi/frame. |
| **Tanpa auto-post** | Hanya file final yang disetujui manusia yang diposting. |
| **Tanpa CTA di film** | Tanpa follow/like/subscribe di naskah/film; caption posting boleh bertanya. |
| **Model open source** | Benda utama dari CC0/CC BY/Public Domain; cache lokal + checksum, bukan render cloud. Kredit masuk caption. |

## 2. Alur data

```mermaid
flowchart LR
  J["job.env"] --> C["jobcfg.py"]
  W["words.json + script.json"] --> C
  C --> S["scene.py"]
  C --> O["build.py"]
  W --> S
  W --> O
  A["storyboard.md"] -->|acuan menulis| S
  P["plate.mp4"] --> O
  L["labels.json"] --> O
  O --> H["index.html"]
  H --> V["film-silent.mp4"]
  N["narration-clean.wav"] --> M["06_finalize.sh"]
  V --> M
  M --> F["film-final.mp4 + versi"]
```

| Tahap | Input | Output | Cek |
|---|---|---|---|
| 1 | topik disetujui | `01-research/narration.txt`, `facts.md`, `storyboard.md` (beat detail), `caption.txt`, `spelling.json`, `labels.json` | `check_narration.py`, `check_storyboard.py` |
| 2 | naskah, ejaan | `narration.wav`, `narration-clean.wav`, `words.json`, `script.json` | Gate 1 |
| 3 | `words.json`, audio | `scene.blend` (frame_end = N+1), `preview.png` | `qa_scene.py`, `preview_cues.py` |
| 4 | `scene.blend` (render N+1) | `03-plate/f_*.png` (1..N+1; N+1 guard), `manifest.json` | `qa_frames.py`, `check_loop.py` |
| 5 | frame PNG | `plate.mp4` (N frame; guard N+1 tidak diencode) | `check_loop.py` |
| 6 | `words.json`, naskah, plate, labels, musik opsional | `index.html` | `check_labels.py`, `hyperframes lint` |
| 7 | `index.html`, plate | `film-silent.mp4` | — |
| 8 | `film-silent.mp4`, audio, caption | `film-final.mp4`, versi, phone, `cover.jpg`, `caption.txt`, `history.md` | `qa_final.py` |

`film-silent.mp4` dihapus setelah mux (kecuali `KEEP_SILENT=1`). Versi utama adalah hardlink tanpa re-encode; phone 720×1280 H.264 CRF 23, AAC 128k, `+faststart`. `-nomusic.mp4` hanya dibuat bila ada music bed.

## 3. Batas angka

| Item | Target | Gagal / catatan |
|---|---|---|
| Durasi final | **58–62 dtk** | **>65 dtk = FAIL**. 62–65 = WARN, bukan PASS. |
| Naskah | **150–158 kata** | **>165 = FAIL**; 140–149 dan 159–165 = WARN di `check_narration.py` tetapi tetap di luar target. |
| Caption karaoke | maks **6 kata / 34 karakter** | Dicek saat build dan Gate 3, bukan gate angka terpisah. |
| Loudness | **−16 LUFS ±1** | `qa_final.py` ±1 LU; `06_finalize.sh` lebih ketat ±0,5 LU. |
| True peak | **≤ −1,5 dBTP** | Di atas batas = FAIL; perbaiki sumber, jangan naikkan ambang. |
| Frame rate | **30 fps** | Selain 30/1 = FAIL. |
| Resolusi | **1080×1920** | Selain itu = FAIL. |
| Safe area | top 10% = 192 px; bottom 20% = 384 px | Teks kritis jangan di area UI platform. |
| Caption default | `CAPTION_BOTTOM=300` | Caption masih di area UI (15,6% dari bawah). Exception disetujui manusia, bukan safe-area penuh. |
| Audio | default: tanpa musik, SFX label + punchline (`SFX_DEFAULT=1`); musik opt-in | `music.gain_db` maks **−18 dB**; aset tidak di-commit; anchor SFX hilang = gagal keras. |
| Narator | satu suara, satu request | Maks 2 take tanpa persetujuan. |

Catatan: `check_narration.py` hard fail kata >165 dan estimasi durasi >65 dtk; `--strict` juga menggagalkan CTA/pembuka/angka tanpa sumber. Kontrak tetap 150–158 kata dan 58–62 dtk; jangan memakai ambang script sebagai izin. Pace target ~154 WPM (edge-tts `--rate +15%`).

## 4. Gate dan exit code

| Gate | Alat | Manusia |
|---|---|---|
| 0 | `check_narration.py`, `check_storyboard.py`, `CHECKPOINTS.md` | Setujui topik, fakta, rencana adegan detail, rencana label, caption, ejaan. Untuk setiap beat, pastikan sudah terbayang: benda, gerakan, ilustrasi, bagian yang bergerak, kamera, dan objek sekitar. Baca WARN, bukan hanya verdict. `check_labels.py` menyusul sebelum tahap 6. |
| 1 | telinga + `ffprobe` + `words.json` | Dengar di HP; cek pace, ejaan, jeda; setujui `words.json`. |
| 2 | `qa_scene.py`, `preview_cues.py`, `preview_frames.py` | Buka `preview.png` + 3–5 still; cek komposisi, kamera, crop, safe area. Baca `seam`: frame 1 vs N+1 harus sama, kecepatan harus menyambung. |
| 3 | `check_labels.py --strict`, `hyperframes lint/preview` | Cek label/anchor, caption tidak overlap, tes render 3 detik. |
| 4 | `qa_final.py`, `ebur128` | Tonton dua kali; cek hook, tempo, loop, angka, caption, cover, loudness/format. |

| Alat | Exit 0 | Exit 1 | Exit 2 |
|---|---|---|---|
| `check_narration.py` | PASS (WARN tetap 0) | ada FAIL | — |
| `check_storyboard.py` | PASS (WARN tetap 0) | ada FAIL | — |
| `qa_scene.py` | lulus | defect kritis (atau WARN dengan `--strict`) | Blender/dump gagal |
| `check_labels.py` | lulus | ada FAIL | — |
| `qa_frames.py` | selesai; suspect boleh ada, critical memblokir encode | input frame tidak ada | — |
| `check_loop.py` | frame 1 vs guard N+1 dalam toleransi | guard beda/hilang (atau warning dengan `--strict`) | jobcfg gagal |
| `qa_final.py` | PASS, PASS (partial), atau WARN | FAIL | — |

`qa_final.py` tidak menjalankan `--sync`/`--colour` secara default. Tanpa keduanya, verdict `PASS (partial)`; tulis "belum diperiksa", bukan "lulus".

## 5. Verifikasi cepat

```bash
# Gate 0
python scripts/check_narration.py --production production/<slug> --strict
python scripts/check_storyboard.py --production production/<slug> --strict

# Label (setelah words.json, sebelum tahap 6)
python scripts/check_labels.py --production production/<slug> --strict

# Gate 2
python scripts/qa_scene.py --production production/<slug> --strict
python scripts/preview_cues.py --production production/<slug>

# Sebelum encode
python scripts/qa_frames.py --production production/<slug>
python scripts/check_loop.py --production production/<slug>

# Musik (opsional; cek schema tanpa aset)
python scripts/music.py validasi --production production/<slug> --allow-missing

# Gate 4 lengkap
python scripts/qa_final.py --production production/<slug> --sync --colour

# Lain
bash tests/selftest.sh
bash scripts/check_secrets.sh
python scripts/jobcfg.py --production production/<slug> --key DUR
python scripts/jobcfg.py --production production/<slug> --key FRAMES
```

## 6. Jebakan

### 6.1 Schema `words.json`

- `words.json` selalu objek `{dur, offset, tail, sentences, words}`; tiap kata punya `sid`.
- `align_captions.muat_words()` mengembalikan `(kata, meta)`; `token_transkrip()` butuh **list kata**, bukan objek.
- `cues.Cues` memakai `sentences` di `words.json` atau `script.json`; anchor yang hilang gagal keras.
- Jangan edit `words.json` tangan; ulangi TTS/alignment.

### 6.2 HyperFrames

- Render dari `05-overlay/`, bukan root, supaya `assets/plate.mp4` dan `assets/vendor/gsap.min.js` resolve.
- `run.py` memakai binary `hyperframes` di PATH; kalau tidak ada, `npx hyperframes`.
- `npx` bisa mengunduh versi berbeda; catat versi di laporan.
- Warning lint `nested_structure_needs_subcomposition`/`timeline_track_too_dense` advisory; error tetap diperbaiki.
- Render hitam total: cek `tl.seek(0)` dan `paused: true`.

### 6.3 `loudnorm` jatuh ke Dynamic

- `06_finalize.sh`: loudnorm dua pass + `alimiter`; target I −16, TP −1,5, LRA 11; toleransi ±0,5 LU.
- TP sumber di atas target → loudnorm tidak linear dan memakai mode **Dynamic**.
- Retry: limiter 0,84, lalu 0,79 + koreksi volume. Masih gagal = exit 1; jangan longgarkan ambang.
- Mode dan hasil dicatat di `qa/loudness.txt`.

### 6.4 Hash scene berubah → `--force`

- `--resume` cocokkan `scene_sha256`, jumlah frame, fps, samples, dan `partial=false`.
- Menyimpan ulang `scene.blend` bisa mengubah hash walau isi sama.
- TTY minta konfirmasi; non-TTY berhenti. Frame sebelumnya diarsipkan ke `03-plate.old/`.
- `--clean-old --force` satu-satunya cara menghapus.

### 6.5 `--resume` tidak memeriksa isi frame

- Manifest hanya metadata; frame rusak tetap dianggap ada.
- `qa_frames.py` memeriksa setiap frame near-black (`dark_ratio ≥ 0,98`, `mean ≤ 16`) = critical; perbedaan tetangga = advisory.
- Perbaiki rentang dengan `rerender_plate.sh --range A-B`; exit 2 berarti scene berubah di luar rentang.

### 6.6 File sementara dan `.venv`

- `06_finalize.sh` menulis `.film-final.tmp.mp4` dan `.loudnorm-*.log`; `trap` menghapusnya.
- `02_render_plate.sh` menulis `manifest.json.tmp.$$`; `qa_frames.py` memakai `03-plate/.qa-cache.json`.
- Di worktree, `.venv` symlink tampil `?? .venv`; jangan `git add`.
- `RuntimeWarning: Unexpected value in sys.prefix` saat memanggil `../../.venv/bin/python` di Python 3.14 = peringatan path, bukan gagal.
- Cek `git status --short --ignored` sebelum commit; jangan commit `.DS_Store`.

### 6.7 Arti `--production` tidak seragam

- `qa_scene.py`/`qa_frames.py`/`check_loop.py`: relatif ke **cwd**; `--production .` dari folder produksi benar.
- `check_labels.py`/`qa_final.py`: lewat `prodpaths.production_root()`; non-absolut dicoba ke root repo lalu cwd.
- `overlay_engine.py`: non-absolut hanya ke **root repo**; jangan `--production .` dari folder produksi.
- Aman: jalankan dari folder produksi tanpa `--production`, atau dari root dengan `--production production/<slug>`.

### 6.8 Label dan caption

- Label dari `01-research/labels.json` + anchor kata; bukan detik hardcoded.
- Anchor hilang = FAIL; `check_labels.py --strict` sebelum tahap 6.
- Caption dari `words.json` + `overlay_engine.buat_chunks` (6 kata/34 karakter); `qa_final.py` mengecek posisi/keberadaan di band, bukan jumlah kata.
- `overlay_engine.laporkan_safe_area()` hanya info, bukan gate.

### 6.9 Musik dan SFX

- Produksi baru (`SFX_DEFAULT=1`) tanpa musik, tetapi punya SFX default:
  tick di setiap label + thump di kalimat terakhir. Cue ditulis ke
  `05-overlay/music.json` oleh `scripts/sfx_default.py` kalau file itu belum
  ada; edit file itu untuk mengubah/mematikan cue.
- `SFX_DEFAULT=0` mencegah cue default dibuat. Hapus `music.json` (dan set
  `SFX_DEFAULT=0`) untuk narasi saja; `-nomusic` tidak dibuat.
- Aset di `assets/music/` dan `assets/sfx/` tidak di-commit (lisensi). Kit
  lokal ada di `template/05-overlay/assets/sfx/` (gitignored); provenance-nya
  ada di README folder itu. Jangan menyalin kit ke repo publik: lisensi Mixkit
  melarang redistribusi sebagai template/stok.
- `sfx[].anchor` menerima `"SID"` (awal kalimat) atau `"SID kata"`; lewat
  `scripts/cues.py`; anchor hilang = gagal keras.
- Loudness diukur pada campuran; `-nomusic` diukur sendiri. Jika identik dengan master, finalisasi ERROR.

### 6.10 Model 3D dan lisensi

- Metadata wajib di `01-research/models.json`; cache di `02-blender/assets/models/<id>/` tidak di-commit.
- Lisensi yang diterima: CC0, CC BY 4.0/3.0/2.5, Public Domain. NC/ND/SA ditolak.
- glTF Poly Haven butuh `includes` (`.bin` + tekstur); kalau tidak, tekstur hilang/pink.
- `kit.model()` menormalkan skala dan alas ke z=0. `size` = sisi terpanjang, bukan skala mentah.
- Checksum (`sha256`/`md5`) dianjurkan; file berubah = `siapkan` gagal.
- Finalisasi menulis `06-output/model-credits.txt` dan blok kredit di caption sebelum hashtag. Jangan hapus.

### 6.11 Kata brand

- Kata `bedah` dan turunannya dilarang di naskah, caption, label, cover, dan teks 3D.
- Semua produksi punya `BRAND_GUARD=1`; `run.py` dan `06_finalize.sh` menolak kata itu.
- `check_brand.py -p production/<slug>` bisa dijalankan manual; `report.md`/`history.md` tidak dipindai karena historis.

### 6.12 Loop scene: render N+1, encode N

Tidak ada mode loop lain. Setiap produksi memakai scene siklik:

- `FRAMES` = N = durasi × fps (frame yang ditonton). `RENDER_FRAMES` = N+1.
- `scene_kit.jalankan()` menulis `frame_end = N+1` ke scene dan dump. Jangan
  menurunkan `frame_end` ke N: guard hilang dan encode menolak.
- Frame `1..N` diencode dengan `-frames:v N`; frame `N+1` adalah guard dan
  tidak pernah masuk video. Langkah N→1 karena itu sama dengan N→N+1.
- `check_loop.py` membandingkan frame 1 vs N+1 dengan toleransi max 4, mean 0,10,
  p99.9 2,0. EEVEE/GPU tidak byte-identik (1–2 LSB, lihat
  `docs/benchmark-render-gpu.md`); jangan ganti ke hash.
- `qa_scene.py` memeriksa scene, bukan piksel: posisi/rotasi/ortho kamera dan
  matrix objek/light di frame 1 vs N+1 harus sama (defect kritis), dan delta
  transformasi di seam harus searah/sekitar delta frame 1→2 (warning).
- Scene harus siklik dalam nilai **dan** kecepatan. Push-in lalu pull-out
  kembali ke nilai awal tetapi kecepatannya berbalik → terasa berhenti.
  Pakai kurva seperti `6.1 + 0.3*sin(2*pi*t)`, `t` 0→1 sepanjang film.
- Overlay tidak punya still frame loop lagi; `loop_out()` hanya membersihkan
  konten (fade + reset progress) sebelum frame video terakhir. Encode plat
  menghapus aset still lama kalau masih ada di `05-overlay/assets/`.
- Produksi lama tidak perlu dimigrasi; render ulang penuh menghasilkan guard.

## 7. Gejala → cek

| Gejala | Cek dulu |
|---|---|
| Durasi beda dari `job.env` | `jobcfg --key DUR/FRAMES`; `words.json` (`dur/offset/tail`); jumlah frame; `ffprobe`. |
| Naskah lolos kata tapi durasi aneh | `check_narration.py --json`; pace hanya estimasi; durasi final dari `ffprobe`. |
| Objek hook tidak kembali di akhir | `check_storyboard.py --strict`; beat terakhir di `storyboard.md` harus menyebut kamera/pose kembali ke frame pertama (`loop_pose`); still di sekitar `total − 0,5 dtk`. Guard N+1 tidak diencode, jadi frame terakhir video adalah N, bukan still. |
| Beat terasa beda dari bayangan saat Gate 0 | `check_storyboard.py --strict`; detailkan ulang beat itu di `storyboard.md` (benda, gerak, ilustrasi, bagian bergerak, kamera, sekitar); minta persetujuan manusia sebelum render. |
| Caption telat/awal | `words.json`, `script.json`/`sentences`, anchor `labels.json`, `check_labels.py --strict`. |
| Caption terpotong | `qa-final.json` → `caption_crops`; `CAPTION_BOTTOM`; still manusia. |
| `caption_crops` WARN `setelah-hilang` | Cek kata terakhir `words.json`; heuristik `durasi−2,8 dtk` bisa false positive kalau narasi berjalan sampai akhir. Jangan ubah ambang; jelaskan di laporan. |
| Loudness gagal | `qa/loudness.txt`: TP sumber, mode, limiter, hasil. |
| True peak > −1,5 dBTP | Retry limiter di log; perbaiki sumber, bukan ambang. |
| Frame hitam/suspect | `qa_frames.py`, `scan.json`, crop; lalu `rerender_plate.sh --range`. |
| Guard N+1 hilang / encode menolak | `jobcfg --key RENDER_FRAMES`; `02_render_plate.sh` (frame_end = N+1); manifest `last`; `check_loop.py`. |
| Loop terasa berhenti di sambungan | `check_loop.py` bandingkan langkah N→1 vs 1→2; `qa_scene.py` warning `loop_kecepatan_kamera`/`loop_zoom_kamera`; perbaiki kurva, jangan tambal still. |
| Model 3D hilang/tekstur pink | `model_kit.py siapkan`; cek `includes` glTF; `sha256`/`md5`. |
| Model raksasa/miring | `kit.model(size=...)`; `rotation` radian; cek bounding box. |
| Caption tidak ada kredit model | `models.json` kosong, `credit: false`, atau blok sudah ada; cek `model-credits.txt`. |
| Brand guard menolak | Ganti kata `bedah` dengan dibongkar/dibuka/dijelaskan; cek `check_brand.py --json`. |
| `--resume` melompati frame rusak | Manifest hanya cek keberadaan; scan + render ulang. |
| `--resume` menolak | Hash berubah; cek still, lalu `--force`/`--range`. |
| Overlay hitam total | `tl.seek(0)`, `paused: true`, `hyperframes lint`. |
| HyperFrames tidak ditemukan | `node --version`, `npx --no-install hyperframes --version`, PATH. |
| Film tanpa suara | Buka `film-final.mp4`, bukan `film-silent.mp4`. |
| Sync kata gagal | `qa_final.py --sync`; schema `words.json`; jangan oper dict ke `token_transkrip`. |
| Label tidak muncul | `check_labels.py --strict`; SID/kata anchor; `labels.json`. |
| Versi tertimpa | `VERSION` di `job.env`/env; `history.md`. |
| Phone tidak dibuat | Log `06_finalize.sh`; ffmpeg `scale=720:1280`; ruang disk. |
| `?? .venv` | Symlink worktree; jangan commit. |
| Temuan `check_secrets.sh` | Hapus key dari file tracked; pindah ke `tts/openrouter/api-key`/env. |
| Folder produksi tidak ditemukan | cwd salah atau `--production` relatif; jalankan dari produksi atau root. |
| Musik/SFX tidak terdengar | `music.json`, `SFX_DEFAULT`, file aset di `assets/sfx/`, anchor SFX, `qa/loudness-nomusic.txt`. |

## 8. Anggaran waktu

Konteks: GTX 1050 Ti 4 GB, Blender 4.5.16, EEVEE 16 samples, 1080×1920, 30 fps.

| Item | Anggaran |
|---|---|
| Render plat | ~2–3 dtk/frame; 1.801 frame (1.800 video + 1 guard) ≈ 60–90 menit |
| Frame pertama | ~46 dtk (kompilasi shader) |
| Render HyperFrames 60 dtk | ~2–4 menit |
| Encode plat | ~1 menit |
| Scene build | detik–menit |

Ukur 10 frame pertama di mesin lain sebelum render penuh. Jangan mencampur skala frame/durasi.

## 9. Yang tidak diklaim

- AI tidak bisa mendengar audio dan tidak bisa menonton video; pace, ejaan, jeda, komposisi, timing label, rasa, dan loop adalah penilaian manusia.
- Contact sheet dan crop adalah still, bukan playback. `qa_final.py` mengukur kontainer, loudness, posisi caption, dan (dengan `--sync`) selisih kata ASR.
- `colour` adalah deteksi regresi, bukan penilaian visual; warna tetap milik manusia.
- `timing.json` hanya mencatat tahap yang dijalankan lewat `run.py`; tahap yang tidak tercatat bukan berarti nol kerja.
- Skor juri adalah penilaian dari teks/still, bukan kebenaran; manusia memutuskan tayang.
- Referensi GPL hanya dipakai sebagai pola; kode dan teks ditulis ulang.
