# Pipeline Video "Bedah Produk"

Pipeline lengkap untuk bikin video explainer gaya **Kita Bedah** ([Website](https://kitabedah.id), [Instagram](https://www.instagram.com/kitabedah.id), [Youtube](https://www.youtube.com/@KitaBedah)) di laptop ini.
Gratis, deterministik, tanpa video generator.

Repo ini menampung banyak video sekaligus:

- **`template/`** — kerangka untuk memulai video baru
- **`production/<judul>/`** — satu video = satu folder
- **`scripts/`** — kode pipeline bersama yang dipakai semua produksi
- **`run.py`** — orkestrator yang menjalankan satu produksi dari awal sampai final

## Film terbaru

**"Kenapa layar pakai RGB, printer pakai CMY?"** — 60,13 detik, 1080×1920,
30 fps. Produksi: `production/kenapa-layar-rgb-printer-cmy/`.
Output: `06-output/film-final.mp4`. Laporan produksi, fakta, dan quality gate:
`production/kenapa-layar-rgb-printer-cmy/laporan.md`.

## Baca dulu

**[TUTORIAL.md](TUTORIAL.md)** — panduan lengkap step by step, dari install sampai posting.
Itu dokumen utamanya.

## Struktur

```
motion-graphics-pipeline/
├── TUTORIAL.md                  ← panduan lengkap
├── README.md                    ← file ini
├── run.py                       ← orkestrator multi-produksi
├── requirements.txt             ← dependensi Python
├── .venv/                       ← venv proyek (tidak di-commit)
│
├── template/                    ← kerangka video baru
│   ├── 01-riset/
│   │   ├── naskah.txt.example
│   │   ├── fakta.md.example
│   │   ├── caption.txt.example
│   │   └── ejaan.json
│   ├── 02-blender/.gitkeep
│   ├── 03-plate/.gitkeep
│   ├── 04-audio/.gitkeep
│   ├── 05-overlay/
│   │   ├── hyperframes.json
│   │   └── assets/vendor/gsap.min.js
│   ├── 06-output/.gitkeep
│   └── laporan.md.example
│
├── production/
│   └── kenapa-layar-rgb-printer-cmy/
│       ├── 01-riset/
│       │   ├── naskah.txt
│       │   ├── fakta.md
│       │   ├── caption.txt
│       │   └── ejaan.json
│       ├── 02-blender/           ← ignored (scene.blend, preview)
│       ├── 03-plate/             ← ignored (frame render)
│       ├── 04-audio/
│       │   ├── words.json        ← committed
│       │   └── narasi*.wav       ← ignored
│       ├── 05-overlay/
│       │   ├── index.html        ← committed (script overlay)
│       │   ├── hyperframes.json
│       │   └── assets/           ← plate.mp4 ignored, vendor committed
│       ├── 06-output/            ← ignored (video, cover, caption)
│       ├── 07_cover.sh           ← script cover khusus video ini
│       ├── laporan.md            ← committed
│       └── .gitignore
│
├── scripts/                     ← kode pipeline bersama
│   ├── 01_scene_template.py     ← bangun scene Blender
│   ├── 02_render_plate.sh       ← render frame
│   ├── 03_encode_plate.sh       ← frame → MP4 + loop frame
│   ├── 04_tts_align.py          ← TTS + timestamp per kata
│   ├── 05_build_overlay.py      ← words.json → index.html
│   ├── 06_finalize.sh           ← mux audio + cover + caption
│   ├── align_captions.py
│   ├── preview_frames.py
│   ├── prodpaths.py             ← resolver folder produksi
│   └── lib.sh
│
├── prompts/
│   ├── NASKAH.md                ← prompt riset & naskah
│   └── AI_JURI.md               ← prompt quality gate
│
└── tts/openrouter/              ← dokumentasi + API key OpenRouter
```

## Mulai video baru

```bash
# 1. Buat folder produksi dari template
python run.py --new "Kenapa microlensing bisa lihat planet?"

# 2. Isi sumbernya
nano production/kenapa-microlensing-bisa-lihat-planet/01-riset/naskah.txt
nano production/kenapa-microlensing-bisa-lihat-planet/01-riset/fakta.md
nano production/kenapa-microlensing-bisa-lihat-planet/01-riset/caption.txt

# 3. Jalankan semua tahap
python run.py kenapa-microlensing-bisa-lihat-planet --tts-engine openrouter
```

`run.py` tanpa argumen otomatis memakai produksi satu-satunya. Kalau sudah
ada beberapa produksi, pilih dengan `--production <slug>` atau slug langsung:

```bash
python run.py --list
python run.py kenapa-layar-rgb-printer-cmy --from 5
python run.py kenapa-layar-rgb-printer-cmy --only 6
python run.py kenapa-layar-rgb-printer-cmy --skip-tts
```

**Urutan tahap di `run.py`:**

| Tahap | Aksi | Output (relatif ke folder produksi) |
|---|---|---|
| 2 | TTS + alignment | `narasi-rapi.wav`, `words.json` |
| 3 | Scene Blender (durasi ikut narasi) | `02-blender/scene.blend` |
| 4 | Render plat | `03-plate/f_*.png` |
| 5 | Encode plat | `05-overlay/assets/plate.mp4` |
| 6 | Build overlay | `05-overlay/index.html` |
| 7 | Render HyperFrames | `06-output/film-silent.mp4` |
| 8 | Mux + cover + caption | `film-final.mp4`, `cover.jpg`, `caption.txt` |

Audio sengaja dijalankan **sebelum** render 3D. Durasi plat diambil dari
kata terakhir `words.json` dan durasi audio (yang paling panjang), jadi plat
dan narasi selalu sama panjang.

## Yang di-commit per produksi

Supaya repo tetap ringan dan reproducible:

| Masuk git | Tidak masuk git (regenerable) |
|---|---|
| `01-riset/` (naskah, fakta, caption, ejaan) | `02-blender/` (scene.blend, preview) |
| `04-audio/words.json` | `04-audio/narasi*.wav` |
| `05-overlay/index.html` | `05-overlay/assets/plate.mp4` |
| `05-overlay/hyperframes.json` | `05-overlay/assets/loop-frame.png` |
| `05-overlay/assets/vendor/`, `sfx/` | `05-overlay/.hyperframes/` |
| `laporan.md`, `07_cover.sh` (kalau ada) | `06-output/` (film, cover, caption) |

Aturan ini ada di `.gitignore` tiap produksi (disalin dari template).

## Instalasi

```bash
# Prasyarat: Blender 4.5 LTS (default; 5.3 sudah diuji), Node 22+,
# FFmpeg, Python 3.11+

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## TTS

| Engine | Perintah | Catatan |
|---|---|---|
| **OpenRouter** | `--tts-engine openrouter` | default `heygen/heygen-voice-1-turbo` |
| Edge TTS | `--tts-engine edge` | gratis, butuh internet |
| Google Cloud | `--tts-engine google` | perlu service account |
| Piper | `--tts-engine piper` | offline, kualitas di bawah |

OpenRouter membaca API key dari `tts/openrouter/api-key` atau environment
`OPENROUTER_API_KEY`. Model gratis punya batas harian; kalau kena `429`,
tunggu reset atau pakai `--openrouter-model heygen/heygen-voice-1-turbo`
(berbayar, sekitar $0,000004/token).

Voice HeyGen: `nadine`, `tabitha`, `bram`, `gareth`, `noelle`, `meredith`,
`sabrina`, `lucian`, `weston`, `vincent`. Ganti dengan
`--openrouter-voice <nama>`.

## Yang sudah diverifikasi

Semua script di repo ini **sudah dijalankan**, bukan contoh teoretis:

| Komponen | Status | Diuji dengan |
|---|---|---|
| `01_scene_template.py` | ✅ render OK | Blender 4.5.16 & 5.3.0, EEVEE, 1080×1920 |
| `02_render_plate.sh` | ✅ 495 frame | Blender 4.5.16, ~2 detik/frame |
| `03_encode_plate.sh` | ✅ encode OK | ffmpeg 6.x |
| `04_tts_align.py` | ✅ TTS + align OK | OpenRouter HeyGen + faster-whisper `small` (CPU) |
| `05_build_overlay.py` | ✅ 0 error 0 warning | `hyperframes lint` |
| Render HyperFrames | ✅ MP4 keluar | 1080×1920, 495 frame, 28,5 detik |
| `06_finalize.sh` | ✅ audio ter-mux | ffmpeg, AAC 192k, 48 kHz mono |

**Benchmark terukur** (home server, Intel i3-7100, 4 core, tanpa GPU):

- Blender 1080×1920 @ 16 samples: **9,3 detik/frame**
- HyperFrames 1080×1920: **~65 ms/frame**

Di laptop ini (GTX 1050 Ti 4 GB, Blender 4.5.16):

- Frame pertama ~46 detik (kompilasi shader), berikutnya **~2 detik/frame**
- 495 frame (16,5 detik) ≈ **17 menit**
- HyperFrames 495 frame ≈ **28,5 detik**

## Yang perlu disesuaikan

1. **`scripts/01_scene_template.py`** — ganti `build_object()` dan
   `build_internals()` untuk benda yang berbeda. Template-nya contoh meteran air.
2. **`ORTHO_SCALE`** — kalau benda kepotong atau terlalu kecil.
3. **`prompts/NASKAH.md`** — sesuaikan gaya bahasa.
4. **`tts/openrouter/api-key`** — key kamu sendiri (jangan di-commit).
5. **`production/<judul>/07_cover.sh`** — judul cover biasanya beda per video.

## Batasan yang perlu diketahui

- Durasi plat otomatis dari `words.json` + durasi audio. Kalau naskah berubah,
  jalankan ulang tahap 2 → 3 → 4 supaya plat ikut panjang narasi baru.
- Model gratis OpenRouter dibatasi per hari. Model berbayar HeyGen murah,
  tapi tetap butuh kredit.
- Blender di Docker tidak bisa akses GPU host. Jalankan di laptop langsung.
- `05-overlay/assets/vendor/gsap.min.js` sudah lokal; kalau file itu hilang,
  HTML memakai CDN dan render butuh internet. `run.py` menyalinnya lagi dari
  template saat menjalankan tahap.

## Blender 5.3 (opsional)

Skrip scene sudah diuji di **4.5.16** dan **5.3.0**. Kalau mau upgrade:

- Engine EEVEE berubah nama: `BLENDER_EEVEE_NEXT` (4.x) → `BLENDER_EEVEE`
  (5.x). Skrip mendeteksi otomatis, jadi tidak perlu diedit.
- `Material.use_nodes` dan `World.use_nodes` masih jalan di 5.3, tapi
  deprecated dan akan dihapus di Blender 6.0.
- `scene.blend` yang disimpan di 5.3 **tidak bisa dibuka di 4.5**
  (format baru). Render lama tetap aman; simpan scene terpisah kalau
  masih perlu bolak-balik.
- Boolean `EXACT`, kamera orthographic, constraint, dan EEVEE settings
  yang dipakai pipeline ini tidak berubah.

## Lisensi & kredit

Pipeline ini hasil reverse-engineering kanal publik `@KitaBedah`.
Tidak ada aset mereka yang dipakai. Semua kode ditulis dari nol
berdasarkan pengamatan visual + dokumentasi publik.

Kalau pakai model 3D dari NVIDIA SimReady atau Google Scanned Objects,
**wajib** mencantumkan atribusi CC BY 4.0 seperti yang mereka lakukan di
`kitabedah.id/kredit`.
