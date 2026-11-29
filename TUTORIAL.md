# TUTORIAL — produksi langkah demi langkah

Untuk AI operator. Aturan keras: `AGENTS.md`. Batas angka dan pitfall: `docs/RUNBOOK.md`. Manusia tetap pemutus di semua gate; Gate 1 dan Gate 4 tidak bisa dilewati AI.

`python` = `.venv/bin/python` dari root repo. Folder produksi = `production/<slug>/`. Path di bawah relatif ke folder produksi kecuali ditandai.

## 1. Model pipeline

- Deterministik: frame dari kode scene + data, bukan video generator. Model 3D
  open source di-cache lokal dan diverifikasi checksum sebelum render.
- Audio dulu: tahap 2 sebelum 3–4; durasi scene/plat dari `words.json`.
- Plat dan overlay dipisah: salah caption → render overlay saja.
- Satu proses render di GTX 1050 Ti; EEVEE, bukan Cycles.

```mermaid
flowchart TD
  N["narration.txt + facts.md + spelling.json"] --> T["2 · TTS + align"]
  A["storyboard.md<br/>rencana beat"] --> S["3 · Scene"]
  T --> W["words.json + narration-clean.wav"]
  W --> S
  S --> R["4 · Render plat"]
  R --> E["5 · plate.mp4"]
  W --> O["6 · Overlay"]
  E --> O
  O --> H["7 · film-silent.mp4"]
  H --> F["8 · film-final.mp4"]
  W --> F
```

## 2. Prasyarat & instalasi

| Tool | Versi | Fungsi |
|---|---|---|
| Blender | 4.5 LTS (5.3 diuji) | scene + render EEVEE |
| Python | 3.11+ | orkestrasi |
| Node.js | 22+ | HyperFrames |
| FFmpeg | 6+ | encode, mux, loudness |
| faster-whisper | terbaru | timestamp per kata |
| GPU | 4 GB VRAM | EEVEE; CUDA/OptiX aktif |

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
blender --version && node --version && ffmpeg --version
```

Blender: `Edit → Preferences → System → Backends` → CUDA (GTX) atau OptiX (RTX). `faster-whisper` mengunduh model `small` (~150 MB) saat pertama dipakai.

Blender 5.3 memakai engine `BLENDER_EEVEE` (kit mendeteksi otomatis); `.blend` yang disimpan di 5.3 tidak bisa dibuka di 4.5.

TTS:

| Engine | Perintah | Catatan |
|---|---|---|
| Edge (default) | `--tts-engine edge` | Gratis, butuh internet. |
| OpenRouter | `--tts-engine openrouter --openrouter-voice bram` | HeyGen; key di `tts/openrouter/api-key` atau `OPENROUTER_API_KEY`. |
| Google Cloud | `--tts-engine google` | Service account; `id-ID-Wavenet-A`. |
| Piper | `--tts-engine piper` | Offline, kualitas di bawah. |

Voice OpenRouter: `nadine`, `tabitha`, `bram`, `gareth`, `noelle`, `meredith`, `sabrina`, `lucian`, `weston`, `vincent`. Model default `heygen/heygen-voice-1-turbo`; kena `429` → tunggu reset atau ganti model berbayar.

## 3. Mulai produksi

```bash
python run.py --new "judul video"
# isi production/<slug>/01-research/narration.txt, facts.md, storyboard.md, caption.txt, spelling.json, labels.json
python scripts/check_narration.py --production production/<slug> --strict
python scripts/check_storyboard.py --production production/<slug> --strict
python run.py <slug> --tts-engine openrouter
```

`run.py --new` menyalin `template/`, mengganti akhiran `.example` (kecuali `music.json.example`), dan membuat `job.env`, `CHECKPOINTS.md`, `report.md`, `history.md`, `scene.py`, `build.py`, `labels.json`, `storyboard.md`, `models.json`.

Flag:

| Flag | Efek |
|---|---|
| `--from N` | Mulai tahap N; default 2. |
| `--only N` | Hanya tahap N. |
| `--skip-tts` | Lewati TTS, tetap realign. |
| `--skip-cek-naskah` | Lewati Gate 0 (lint naskah). |
| `--skip-cek-adegan` | Lewati Gate 0 (cek rencana adegan). |
| `--skip-qa` / `--skip-qa-scene` / `--skip-cek-label` | Lewati QA terkait; jangan untuk produksi baru. |
| `--strict-qa-scene` | Warning `qa_scene` dianggap gagal. |
| `--pause 2,3,6,8` | Berhenti di gate; default TTY. |
| `--yes` | Non-interaktif; gate manusia tetap wajib. |
| `--range A-B` | Dengan `--only 4`. |

## 4. Struktur produksi

| Path | Isi | Commit |
|---|---|---|
| `01-research/narration.txt` | naskah 150–158 kata | ya |
| `01-research/facts.md` | fakta + angka + label + sumber | ya |
| `01-research/storyboard.md` | rencana adegan per beat (SID, objek, aksi, peran) | ya |
| `01-research/caption.txt` | caption posting + hashtag | ya |
| `01-research/models.json` | metadata model 3D open source + lisensi | ya |
| `01-research/spelling.json` | koreksi baca TTS | ya |
| `01-research/labels.json` | label + anchor kata | ya |
| `02-blender/scene.py` | konten scene produksi | ya |
| `02-blender/assets/models/<id>/` | cache model 3D (diunduh) | tidak |
| `02-blender/scene.blend` | hasil build | tidak |
| `03-plate/f_*.png` | frame render + `manifest.json` | tidak |
| `04-audio/words.json` | timestamp kata + `sentences` | ya |
| `04-audio/script.json` | kalimat + SID | ya |
| `04-audio/narration*.wav` | audio | tidak |
| `05-overlay/build.py` | konten overlay produksi | ya |
| `05-overlay/index.html` | hasil build | ya |
| `05-overlay/hyperframes.json` | konfigurasi komposisi | ya |
| `05-overlay/assets/plate.mp4` | plat encode | tidak |
| `05-overlay/assets/music/*`, `assets/sfx/*` | aset berlisensi | tidak |
| `06-output/` | film, cover, caption, QA, `timing.json` | tidak |
| `06-output/judge/*.json` | hasil penilaian | ya |
| `job.env` | angka produksi | ya |
| `CHECKPOINTS.md`, `report.md`, `history.md` | kontrak + catatan | ya |

`06-output/judge/*.json` tetap di-commit (dikecualikan dari ignore). Jangan commit audio/frame/video.

## 5. Tahap 1 — riset & naskah

Setiap angka wajib ada di `facts.md` dengan label:

| Label | Arti |
|---|---|
| **RESMI** | Spesifikasi/angka dari pabrikan, manual, atau dokumen resmi. |
| **MEDIA** | Review/pengukuran pihak ketiga; sebut sumbernya. |
| **DIMODELKAN** | Hasil hitung sendiri; tampil di layar hanya bersama rumusnya. |

Tabel fakta minimal: `| Fakta | Angka | Label | Sumber |`.

Naskah:

- 150–158 kata; hard fail >165.
- Satu kalimat per baris, prefix `S01|`, `S02|`, …; `#` komentar diabaikan. Tanpa prefix, SID dibuat otomatis dari `. ? !`.
- Satu pertanyaan; hook 3 detik; sebab; mekanisme/angka; akibat; loop.
- Kalimat pendek, satu istilah teknis per kalimat.
- Tanpa sapaan, filler, superlatif kosong, CTA.
- Caption posting: hook → 1–2 kalimat penjelasan → pertanyaan → hashtag.

`spelling.json` memetakan teks tertulis → yang diucapkan:

```json
{"magic com": "mejikom", "timer": "taimer", "103 °C": "seratus tiga derajat", "CVT": "ce-fe-te"}
```

`labels.json`: `text`, `anchor` (`S02`, `S02 komponen`, frasa, atau `END`), `anchor_end`/`duration` opsional, `offset` (|offset| ≤ 0,3), `style` (`chip/headline`), `area` opsional. Angka di label wajib ada di `facts.md`.

`storyboard.md`: tabel beat visual. Kolom wajib `SID`, `Objek`, `Aksi`, `Peran`; kolom tambahan seperti `Kamera`, `Latar`, `Ilustrasi`, `Gerak` ikut dihitung sebagai deskripsi shot. SID boleh rentang (`S02–S06`). Beat pertama `Hook`, beat terakhir `Loop`/`Penutup`, dan objek di beat pertama harus muncul lagi di beat terakhir — ini yang memaksa loop visual, bukan hanya loop kalimat.

Beat wajib detail, bukan placeholder. Untuk setiap beat tulis: benda apa yang tampil, gerakannya bagaimana, ilustrasinya seperti apa, bagian mana yang bergerak, kamera di mana dan bergerak ke mana, serta objek apa saja di sekitarnya. Standarnya: manusia di Gate 0 sudah bisa membayangkan frame-nya tanpa bertanya. `check_storyboard.py --strict` memeriksa SID vs naskah, cakupan semua SID, urutan beat, kembalinya objek hook, serta menandai beat yang deskripsinya di bawah 8 kata atau tidak menyebut kamera. `loop_pose` (warning) menuntut beat terakhir menyebut kamera/pose kembali ke frame pertama — objek yang sama saja tidak cukup untuk seam. Ambang itu penanda kasar, bukan jaminan mutu. Rencana ini niat sutradara, bukan kode: `scene.py` tetap menerjemahkannya.

Gate 0: manusia menyetujui topik, fakta, adegan, label, caption, ejaan. Alat: `check_narration.py --strict` + `check_storyboard.py --strict`; rencana label ditinjau manusia, dan `check_labels.py --strict` dijalankan nanti sebelum tahap 6.

## 6. Tahap 2 — TTS + alignment

```bash
# dari root repo
cd production/<slug>
../../.venv/bin/python ../../scripts/04_tts_align.py --engine openrouter --openrouter-voice bram
# atau lewat orkestrator:
../../.venv/bin/python ../../run.py <slug> --only 2 --tts-engine openrouter
```

Output:

| File | Isi |
|---|---|
| `narration.wav` | audio mentah TTS. |
| `narration-clean.wav` | 48 kHz mono, jeda dipangkas, loudnorm prep. |
| `words.json` | `{dur, offset, tail, sentences, words}`; tiap kata punya `sid`. |
| `script.json` | kalimat + SID; default ditulis tahap 2. |

`AUDIO_PREP=1` (default): pangkas jeda 0,12/0,30 dtk, atempo maks 1,10×, loudnorm satu pass ke −16 LUFS. Set `0` untuk mematikan prep. Jika setelah prep masih >65 dtk, script berhenti; pangkas naskah, jangan paksa tempo.

Cek:

```bash
ffprobe -v error -show_entries format=duration -of csv=p=0 04-audio/narration-clean.wav
../../.venv/bin/python ../../scripts/jobcfg.py --production . --key DUR
```

Selisih `end` kata terakhir vs durasi audio >0,3 dtk = alignment bermasalah; jangan lanjut. Jangan edit `words.json` tangan; ulangi TTS/alignment. Satu narator, satu request; maks 2 take tanpa persetujuan.

Gate 1: manusia mendengar di HP dan menyetujui `words.json`.

## 7. Tahap 3 — scene Blender

`02-blender/scene.py` hanya berisi konten; helper ada di `scripts/scene_kit.py`.

Benda utama diambil dari model open source, bukan primitif. Alurnya:

```bash
# 1. Tambah model (contoh Poly Haven, CC0) ke 01-research/models.json
python scripts/model_kit.py -p production/<slug> \
  tambah-polyhaven vintage_electric_kettle --id kettle

# 2. Unduh + verifikasi ke 02-blender/assets/models/kettle/
python scripts/model_kit.py -p production/<slug> siapkan

# 3. Pakai di scene.py
#    ref = kit.model("kettle", location=(0, 0, 0), size=2.0)
```

`run.py` menjalankan `siapkan` otomatis sebelum tahap 3. Format GLB/glTF
diutamakan; `includes` wajib untuk glTF Poly Haven (`.bin` + tekstur). Lisensi
yang diterima hanya CC0, CC BY, dan Public Domain. Detail schema, sumber, dan
jebakan: `docs/MODEL3D.md`.

```python
import sys
from pathlib import Path

FILE = Path(__file__).resolve()
for induk in [FILE.parent, *FILE.parent.parents]:
    if (induk / "scripts" / "scene_kit.py").is_file():
        sys.path.insert(0, str(induk / "scripts"))
        break
from scene_kit import jalankan

def bangun(kit, ktx):
    kit.dunia((0.925, 0.905, 0.855), 0.55)
    kit.plane(20, (0, 0, 0), kit.material("floor", (0.885, 0.865, 0.820)))
    cam, target = kit.kamera("cam_utama", (4.5, -5.5, 3.8), (0, 0, 0.8), 6.0)
    kit.lampu((3.0, -4.0, 6.0), 400, 5.0, (1, 1, 1), target)
    ktx.scene.camera = cam
    kit.setup_render(ktx.frame_end)

if __name__ == "__main__":
    jalankan(bangun, __file__)  # butuh_cues=True kalau memakai cue
```

Kit menyediakan `dunia`, `material`, `emission`, `cube`, `plane`, `cylinder`, `torus`, `sphere`, `text`, `empty`, `model`, `ada_model`, `daftar_model`, `kamera`, `lampu`, `marker`, `visibilitas`, `skala_kunci`, `fade`, `pop`, `geser_berulang`, `setup_render`, `tulis_dump`, `simpan_blend`, `render_frame`. Durasi, FPS, SPP dari `job.env` lewat `jobcfg.py`; jangan hardcode 60/30/16.

Mode (argumen setelah `--`):

| Mode | Efek |
|---|---|
| `build` (default) | Bangun, render `preview.png`, simpan `scene.blend`. |
| `none` | Bangun tanpa render. |
| `blend` | Simpan `.blend` saja. |
| `still --time 12.5` | Render satu frame. |
| `list --frames 1,20,40` | Render daftar frame. |
| `anim --range 1-300` | Render rentang ke `03-plate/`. |

```bash
# dari root repo
cd production/<slug>
blender -b --python 02-blender/scene.py
blender -b --python 02-blender/scene.py -- none --dump /tmp/scene.json
blender -b --python 02-blender/scene.py -- list --frames 1,100 --out-dir /tmp/stills
```

Visual:

| Aturan | Nilai |
|---|---|
| Kamera | Orthographic (`ORTHO`), bukan perspective. |
| Cahaya | 3 area: key kuat, fill dingin, rim hangat. |
| Latar | Krem `(0.94, 0.92, 0.87)`; `view_transform='Standard'`, jangan AgX/Filmic. |
| Cutaway | Boolean `DIFFERENCE`, solver `EXACT`, potong 1/4 dekat kamera. |
| Warna | Konsisten antarfilm; pakai kode di bawah. |
| Gerak | Kamera tenang; satu gerakan pelan. |
| Loop | Scene harus siklik dalam nilai **dan** kecepatan, bukan push-in lalu pull-out yang berbalik di seam. Contoh: `6.1 + 0.3*sin(2*pi*t)` untuk ortho scale, dengan `t` 0→1 sepanjang film. |

| Warna | Nilai 0–1 | Arti |
|---|---|---|
| Merah | `(0.82, 0.18, 0.16)` | panas / listrik |
| Biru | `(0.10, 0.35, 0.90)` | magnet |
| Kuning | `(0.95, 0.85, 0.25)` | bagian ini, sekarang |
| Hijau | `(0.15, 0.60, 0.30)` | aman / hangat |
| Oranye | `(0.95, 0.55, 0.15)` | lebih panas dari seharusnya |

Cue berbasis kata, bukan detik absolut:

```python
import sys; sys.path.insert(0, "../../scripts")
from cues import Cues

C = Cues(words_path="04-audio/words.json", script_path="04-audio/script.json")
C.sentence("S02")                  # awal kalimat
C.sentence("S02", end=True)        # akhir kalimat
C.T("S02", "komponen")             # awal kata
C.T("S02", "komponen", end=True)   # akhir kata
C.phrase("Buka panel")             # frasa lintas SID
```

Anchor tidak ditemukan = gagal keras. Scene memakai cue untuk batas shot, marker, visibilitas.

Gate 2: `qa_scene.py` memeriksa lompatan kamera, HUD anak kamera, flash tak terdaftar, dan seam loop (`frame_end` = N+1 harus sama dengan frame 1; kecepatan yang berbalik = warning); `preview_cues.py` membuat contact sheet/motion strip. Manusia membuka `preview.png` + 3–5 still.

## 8. Tahap 4 — render plat

Setting dari `scene_kit.setup_render`: EEVEE (`BLENDER_EEVEE_NEXT` atau `BLENDER_EEVEE`), 1080×1920, 30 fps, PNG, 16 samples, `Standard`. Jangan Cycles.

```bash
# dari root repo
python run.py <slug> --only 4
# atau dari folder produksi:
bash ../../scripts/02_render_plate.sh --resume
```

Scene merender **N+1 frame**: `1..N` masuk video, frame `N+1` adalah guard yang harus sama dengan frame 1 dan tidak diencode. `FRAMES` (dari `jobcfg.py`) tetap N = durasi × fps; `RENDER_FRAMES` = N+1. Jangan mengubah `scene.frame_end` menjadi N — kalau guard hilang, encode menolak.

Manifest `03-plate/manifest.json` mencatat `scene_sha256`, `frames`, `video_frames`, `guard_frame`, `fps`, `samples`, `first`, `last`, `partial`, `ranges`. `--resume` hanya melompati frame bila hash + jumlah + fps + samples cocok dan bukan `partial`. Scene berubah → TTY minta konfirmasi, non-TTY berhenti; `--force` mengizinkan render penuh dan mengarsipkan frame sebelumnya ke `03-plate.old/<timestamp>/` (bukan menghapus). `--clean-old --force` satu-satunya cara menghapus.

```bash
bash ../../scripts/02_render_plate.sh --range 420-480
bash ../../scripts/rerender_plate.sh --range 420-480  # + control frame A-1/B+1
bash ../../scripts/02_render_plate.sh --dry-run
```

`rerender_plate.sh` exit 2 bila mean diff control >6: scene berubah di luar rentang; jangan encode sebelum memutuskan.

QA frame sebelum encode:

```bash
python scripts/qa_frames.py --production production/<slug>
```

Near-black (`dark_ratio ≥ 0,98` dan `mean ≤ 16`) = critical dan memblokir encode; perbedaan tetangga = advisory. Hasil `06-output/qa/scan.json`, crop `frame-suspect-*.jpg`. Exit 0 walau ada suspect; keputusan di manusia.

Benchmark: GTX 1050 Ti 4 GB, 1080×1920, 16 samples ≈ 2–3 dtk/frame; 1.801 frame (1.800 video + 1 guard) ≈ 60–90 menit. Frame pertama ~46 dtk (shader). Ukur 10 frame pertama di mesin lain.

## 9. Tahap 5 — encode plat

```bash
# dari folder produksi
bash ../../scripts/03_encode_plate.sh
```

Menghasilkan `05-overlay/assets/plate.mp4` (H.264, CRF 18, yuv420p, tepat N frame). Encode memverifikasi guard `f_<N+1>.png` ada, jumlah frame ≥ N+1, dan manifest `last == N+1`; kalau tidak, encode berhenti. Jangan `crf 0`; file besar dan decode Chrome lambat.

## 10. Tahap 6 — overlay

`05-overlay/build.py` hanya konten; mesin di `scripts/overlay_engine.py`, primitif di `scripts/overlay_kit.py`.

| Modul | Isi |
|---|---|
| `overlay_engine.py` | caption karaoke, label dari `labels.json`, Timeline GSAP, CSS metalik (silver/obsidian/gold/bronze), `dokumen_html`, CLI. |
| `overlay_kit.py` | `safe_area`, `text_card` (title + description), `chip_row` metalik, `stat_counter`, `progress_bar`. |

Jangan salin caption/timeline ke kit; caption tetap `buat_chunks`/`caption_clips`/`caption_html`, label tetap `label_clips`.

Kontrak HTML:

| Atribut | Arti |
|---|---|
| `data-composition-id="main"` | ID komposisi di root. |
| `data-start` | Detik mulai. |
| `data-duration` | Durasi elemen. |
| `data-track-index` | Layer; angka besar di atas. |
| `data-width`/`data-height` | 1080/1920. |

```javascript
const tl = gsap.timeline({ paused: true });
tl.fromTo("#caption", { opacity: 0, y: 20 },
  { opacity: 1, y: 0, duration: 0.24, ease: "power2.out" }, 0.1);
window.__timelines["main"] = tl;
tl.seek(0);   // wajib
```

Tanpa `paused: true` dan `tl.seek(0)`, render hitam/kacau.

Caption:

- Karaoke, maks 6 kata / 34 karakter per blok; jangan ganti style.
- Sumber waktu `words.json`; potong dengan `oe.buat_chunks(kata, 6, 34)`.
- CSS default revamp: palet metalik (ground silver `#e9ebee`, teks obsidian `#17181c`, highlight gold `#e8b923`, progress bronze `#a97142`), caption `bottom: 300px` tanpa background dengan outline obsidian, dan hanya progress bar di bagian atas. `CAPTION_BOTTOM=300` masih di bottom 20% (butuh ≥384 px); ini exception yang disetujui manusia, bukan safe-area penuh. Jangan ubah tanpa persetujuan + tinjau still.
- Tes render 3 detik di Gate 3.

Label: `check_labels.py --strict` sebelum build; anchor hilang = FAIL, bukan label diam-diam.

Default produksi: **tanpa musik, dengan SFX** (`SFX_DEFAULT=1` di `job.env`). `06_finalize.sh` memanggil `scripts/sfx_default.py` kalau `music.json` belum ada; skrip itu menulis tick halus di setiap label dan thump rendah di kalimat terakhir. Cue bisa diedit/dihapus di `music.json`. Set `SFX_DEFAULT=0` untuk mencegah cue default dibuat; hapus `music.json` kalau ingin narasi saja. Aset tidak di-commit; kit lokal + lisensi ada di `template/05-overlay/assets/sfx/README.md`, dan lisensi yang dipakai wajib dicatat di `report.md`.

```json
{
  "music": {"file": "assets/music/bed.mp3", "gain_db": -18, "ducking_db": -8,
            "fade_in": 0.5, "fade_out": 1.0, "loop": true},
  "sfx": [{"file": "assets/sfx/klik.wav", "at": 0.4, "gain_db": -6},
          {"file": "assets/sfx/nging.wav", "anchor": "S01 komponen", "gain_db": -8}]
}
```

| Kunci | Aturan |
|---|---|
| `music.gain_db` | Maksimal −18 dB; narasi dominan. |
| `music.ducking_db` | ≤0; turun saat narasi (default −8). |
| `music.fade_in/out` | Detik; `fade_out` dari akhir film. |
| `music.loop` | `true` = ulang lalu potong ke durasi film. |
| `sfx.at` | Detik absolut. |
| `sfx.anchor` | `"SID"` (awal kalimat) atau `"SID kata"`, diselesaikan `cues.py`; hilang = gagal keras. |
| `sfx.offset` | Geser dari anchor/at. |
| `sfx.gain_db` | Default −6; tidak boleh positif. |

Tiap SFX tepat satu dari `at`/`anchor`; kunci tak dikenal ditolak. Ducking memakai volume automation deterministik dari interval kalimat, bukan `sidechaincompress`. `06_finalize.sh` mengukur loudness pada campuran, bukan narasi saja. `-nomusic` (narasi + SFX) hanya dibuat bila ada music bed; kalau identik dengan master, finalisasi ERROR.

```bash
# dari folder produksi
cd 05-overlay
npx hyperframes lint .
npx hyperframes preview
```

Gate 3: manusia melihat preview, cek label/anchor, caption tidak overlap, tes 3 detik.

## 11. Tahap 7 — render HyperFrames

```bash
cd production/<slug>/05-overlay
npx hyperframes lint .
npx hyperframes render -o ../06-output/film-silent.mp4
```

Render dari folder `05-overlay/`, bukan root, supaya `assets/plate.mp4` dan `assets/vendor/gsap.min.js` resolve. Catat versi HyperFrames di laporan; `npx` bisa memakai versi berbeda. Lint warning advisory; error tetap diperbaiki.

Output `06-output/film-silent.mp4` tanpa audio; dihapus setelah mux (kecuali `KEEP_SILENT=1`).

## 12. Tahap 8 — finalisasi

```bash
# dari root repo
cd production/<slug>
VERSION=3 bash ../../scripts/06_finalize.sh
```

Output:

| File | Isi |
|---|---|
| `06-output/film-final.mp4` | master + audio, 1080×1920, 30 fps. |
| `<slug>-vN.mp4` | hardlink master, tanpa re-encode. |
| `<slug>-vN-phone.mp4` | 720×1280, CRF 23, AAC 128k, faststart. |
| `<slug>-vN-nomusic.mp4` | Hanya bila ada music bed; narasi + SFX. |
| `cover.jpg` | 1080×1920; generik frame 1,5 dtk, lalu `07_cover.sh` bila ada. |
| `caption.txt` | Draft caption + hashtag + kredit model 3D; edit sebelum posting. |
| `model-credits.txt` | Salinan audit blok kredit model 3D (kalau ada model). |
| `qa/loudness.txt` | Target, pass 1, mode, hasil. |
| `history.md` | Baris versi baru. |

Loudness: loudnorm dua pass + `alimiter`; target **−16 LUFS**, TP **≤ −1,5 dBTP**. Jika TP sumber terlalu tinggi, loudnorm jatuh ke mode Dynamic dan skrip mencoba limiter lebih ketat (0,84 lalu 0,79 + koreksi volume). Masih gagal = exit 1; jangan longgarkan ambang.

Kredit model 3D ditulis otomatis dari `01-research/models.json` sebelum hashtag. CC BY wajib menyebut penulis, lisensi, sumber, dan perubahan; CC0 tetap dicantumkan. Jangan menghapus blok kredit dari caption final.

Versi:

- `VERSION=N` di `job.env`/environment mematok versi; finalisasi ulang menimpa versi itu dan memperbarui baris riwayat (idempoten).
- Tanpa `VERSION`, versi = terakhir di `history.md` + 1 (mulai 1).
- `RIWAYAT_CATATAN="..."` mengisi kolom perubahan (default `finalisasi`).

Cover custom: `07_cover.sh`; kalau gagal, cover generik tetap dipakai. Jangan menimpa `cover.jpg` manual setelah finalisasi.

Gate 4:

```bash
python scripts/qa_final.py --production production/<slug> --sync --colour
```

Tanpa `--sync`/`--colour`, verdict `PASS (partial)` — tulis "belum diperiksa", bukan lulus. Manusia menonton dua kali dan menyetujui. Juri opsional: `prompts/AI_JURI.md` (rubrik 6+5), simpan hasilnya di `06-output/judge/judge-vN.json`.

## 13. Gate & QA

| Gate | Alat | Exit / arti |
|---|---|---|
| 0 | `check_narration.py`, `check_brand.py`, `model_kit.py validasi` | 0 PASS/WARN; 1 FAIL. |
| 1 | telinga manusia | Persetujuan `words.json`. |
| 2 | `qa_scene.py` | 0 lulus; 1 defect kritis (termasuk seam kamera/objek); 2 Blender/dump gagal. |
| 3 | `hyperframes lint/preview`, `check_labels.py` | Manual + lint. |
| 4 | `qa_final.py`, `ebur128` | 0 PASS/partial/WARN; 1 FAIL. |

`qa_frames.py`: 0 selesai (suspect boleh ada; `run.py` memblokir critical); 1 input frame tidak ada. `check_loop.py` (dijalankan `run.py` setelah `qa_frames.py`, sebelum encode): membandingkan frame 1 vs guard N+1 (toleransi max 4, mean 0,10, p99.9 2,0 karena EEVEE tidak byte-identik) dan melaporkan langkah 1→2, N→1, N−1→N; guard beda = exit 1, langkah janggal = warning (`--strict` menggagalkan). `check_narration.py`: hard fail kata >165 dan estimasi durasi >65 dtk; `--strict` juga menggagalkan CTA/pembuka/angka tanpa sumber. Kontrak tetap 58–62 dtk dan 150–158 kata. `qa_final.py` memakai batas final: 58–62, hard fail >65.

AI tidak bisa menilai pace, rasa, ejaan, komposisi, timing label, atau loop. Contact sheet/crop adalah still, bukan playback.

## 14. Troubleshooting

| Gejala | Cek |
|---|---|
| Boolean memotong terlalu banyak | Cutter salah posisi/ukuran; render 1 frame dulu. |
| Warna pudar | `view_transform` harus `Standard`, bukan AgX/Filmic. |
| `BLENDER_EEVEE_NEXT not found` | Blender 5.x; kit otomatis fallback ke `BLENDER_EEVEE`. |
| Render lambat | GPU belum aktif; cek CUDA/OptiX. |
| VRAM habis | Turunkan `SPP` ke 8 atau resolusi 720×1280. |
| Render hitam total | `tl.seek(0)`, `paused: true`, `hyperframes lint`. |
| Aset tidak tampil | Jalankan dari `05-overlay/`; path relatif ke `index.html`. |
| Caption telat/awal | `words.json`, `script.json`/`sentences`, anchor `labels.json`; `check_labels.py --strict`. |
| Caption terpotong | `qa-final.json` → `caption_crops`; `CAPTION_BOTTOM`; still manusia. |
| Model 3D hilang/tekstur pink | `model_kit.py siapkan`; cek `includes` glTF; checksum di `models.json`. |
| Model raksasa/miring | `kit.model(size=...)`; `rotation` radian; cek bounding box di preview. |
| Kredit model tidak muncul | `models.json` kosong/`credit: false`; cek `06-output/model-credits.txt`. |
| Brand guard menolak | Ganti kata `bedah` dengan dibongkar/dibuka/dijelaskan; jalankan `check_brand.py --json`. |
| Loudness gagal | `qa/loudness.txt`: TP sumber, mode, limiter. Jangan longgarkan target. |
| Frame hitam/suspect | `qa_frames.py`, `scan.json`, crop; lalu `rerender_plate.sh --range`. |
| Guard N+1 hilang/tidak sama dengan frame 1 | `check_loop.py` + `qa_scene.py` (`seam`); pastikan `scene.frame_end` = N+1 dan semua kurva siklik (nilai + kecepatan) di frame 1/N+1. |
| Loop terasa berhenti di sambungan | `check_loop.py` langkah N→1 vs 1→2; `qa_scene.py` warning `loop_kecepatan_kamera`/`loop_zoom_kamera`; jangan tambal dengan still frame — perbaiki kurva. |
| `--resume` menolak | Hash scene berubah; cek still lalu `--force` (arsip) atau `--range`. |
| `--resume` melewati frame rusak | Manifest hanya cek keberadaan; `qa_frames.py` + render ulang rentang. |
| Film tanpa suara | Buka `film-final.mp4`, bukan `film-silent.mp4`. |
| Sync kata gagal | `qa_final.py --sync`; schema `words.json`; jangan oper dict ke `token_transkrip`. |
| Output versi tertimpa | `VERSION` di `job.env`/env; `history.md`. |
| `?? .venv` | Symlink worktree; jangan commit. |
| Temuan `check_secrets.sh` | Hapus key dari file tracked; pindahkan ke `tts/openrouter/api-key`/env. |

## 15. Biaya & waktu

| Item | Biaya |
|---|---|
| Blender, HyperFrames, FFmpeg, faster-whisper | gratis |
| Edge TTS | gratis |
| Google Cloud TTS | ~$16/1 juta karakter; film 60 dtk ~800–900 karakter |
| LLM | ~$0,05–0,20 per film |

| Tahap (film 60 dtk, GTX 1050 Ti) | Waktu |
|---|---|
| Riset & naskah | 10–20 menit |
| TTS + alignment | 3–5 menit |
| Scene | 2–10 menit |
| Render plat (1.801 frame: 1.800 video + guard) | 60–90 menit |
| Encode plat | ~1 menit |
| Build overlay | <10 detik |
| Render HyperFrames | 2–4 menit |
| Finalisasi | <1 menit |
| **Total pipeline** | **≈80–130 menit** |

Waktu kreatif (scene baru, overlay, iterasi naskah) bisa menambah beberapa jam. "Pipeline jalan" bukan "film siap tayang".

## 16. Standar hasil

1. Hook 3 detik: bunyi + situasi, bukan judul/logo.
2. Satu pertanyaan, dijawab tuntas; buang cerita sampingan.
3. Gambar mengikuti kata; label muncul tepat saat nama diucapkan.
4. Angka asli + sumber.
5. Kamera tenang; satu gerakan pelan.
6. Warna konsisten di semua film.

Tanpa transisi berlebihan, partikel, motion blur, atau musik dramatis.

Alat pendukung: `scripts/ref_teardown.py` + `prompts/REFERENSI.md`, `scripts/performance.py` (metrik), `docs/production-record.md.example` (catatan per film).
