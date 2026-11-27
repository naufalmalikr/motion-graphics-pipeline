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
Output terbaru: `06-output/kenapa-layar-rgb-printer-cmy-v2.mp4` (utama) dan
`...-v2-phone.mp4` (720×1280). `06-output/film-final.mp4` tetap ditulis untuk
kompatibilitas; riwayat versi ada di `riwayat.md`. Laporan produksi, fakta,
dan quality gate: `production/kenapa-layar-rgb-printer-cmy/laporan.md`.

Skor juri v4 ada di `06-output/juri/juri-v1.json`: rata-rata konten 8,0,
teknis 8,0, putusan **PERBAIKI** karena dimensi `narator` belum punya bukti
audio. QA final dengan `--sync --colour` memberi verdict **WARN** pada
`colour` (mean diff 64,7; band tengah tertutup overlay), bukan PASS penuh.
Gate 4 manusia belum dijalankan; jangan posting sebelum itu.

Status kesiapan: kode inti P0–P2 sudah landing, dan artefak kontrak
(`script.json`, `TITIK_PERIKSA.md`, laporan rubrik 6+5, `juri-v1.json`) sudah
ada. Yang **belum terbukti dengan data nyata**: P2-2 (kinerja.md masih
placeholder karena belum tayang), P2-3 (belum ada aset musik berlisensi;
`-nomusic` belum diuji dengan aset nyata), dan P2-7 (baru satu produksi nyata
memakai kit; film kedua butuh topik yang disetujui manusia).

## Baca dulu

**[TUTORIAL.md](TUTORIAL.md)** — panduan lengkap step by step, dari install sampai posting.
Itu dokumen utamanya. Untuk referensi teknis (batas angka, pitfall, benchmark,
cara reproduksi), lihat **[docs/RUNBOOK.md](docs/RUNBOOK.md)**.

## Runbook AI

Kalau kamu agen/AI yang mengerjakan repo ini, baca **[AGENTS.md](AGENTS.md)**
lebih dulu. Isinya peran AI vs manusia, urutan baca, peta 8 tahap dan
6 tahap kreatif, aturan keras, serta **Gate 0–4**. README ini ringkasan untuk
manusia; `AGENTS.md` adalah runbook operasional untuk AI.

## Tiga tugas manusia

Pipeline ini tidak memutuskan sendiri. Manusia yang:

1. **Memilih topik dan menyetujui pertanyaan inti** sebelum naskah ditulis.
2. **Menyetujui fakta/angka dan label sumber** (RESMI / MEDIA / DIMODELKAN).
3. **Mendengar narasi, menonton film, lalu memutuskan tayang.** AI tidak bisa
   mendengar atau menonton; Gate 1 dan Gate 4 wajib manusia.

## Enam tahap kreatif

Satu pertanyaan → hook 3 detik → sebab → mekanisme/angka → akibat/punchline →
loop + caption. Naskah 115–135 kata, film 58–62 detik. Rincian dan larangan
kalimat ada di [prompts/NASKAH.md](prompts/NASKAH.md).

## Struktur

```
motion-graphics-pipeline/
├── TUTORIAL.md                  ← panduan lengkap
├── README.md                    ← file ini
├── AGENTS.md                    ← runbook AI (peran, gate, aturan keras)
├── run.py                       ← orkestrator multi-produksi
├── requirements.txt             ← dependensi Python
├── .venv/                       ← venv proyek (tidak di-commit)
│
├── template/                    ← kerangka video baru
│   ├── 01-riset/
│   │   ├── naskah.txt.example
│   │   ├── fakta.md.example
│   │   ├── caption.txt.example
│   │   ├── labels.json.example   ← label + kata anchor (P1-5)
│   │   └── ejaan.json
│   ├── 02-blender/
│   │   └── scene.py.example      ← scene minimal (P1-2/P1-6)
│   ├── 03-plate/.gitkeep
│   ├── 04-audio/.gitkeep
│   ├── 05-overlay/
│   │   ├── build.py.example      ← overlay minimal (P1-2)
│   │   ├── musik.json.example    ← schema musik/SFX, tetap contoh (P2-3)
│   │   ├── hyperframes.json
│   │   └── assets/vendor/gsap.min.js
│   ├── 06-output/.gitkeep
│   ├── TITIK_PERIKSA.md.example  ← checklist Gate 0–4 (P0-2)
│   ├── job.env.example           ← sumber angka (P1-1)
│   ├── riwayat.md.example        ← tabel versi (P2-1)
│   └── laporan.md.example
│
├── production/
│   └── kenapa-layar-rgb-printer-cmy/
│       ├── 01-riset/
│       │   ├── naskah.txt
│       │   ├── fakta.md
│       │   ├── caption.txt
│       │   ├── ejaan.json
│       │   └── labels.json        ← label + kata anchor (P1-5)
│       ├── 02-blender/
│       │   ├── scene.py           ← committed (scene produksi, P1-2)
│       │   └── scene.blend        ← ignored
│       ├── 03-plate/             ← ignored (frame render)
│       ├── 04-audio/
│       │   ├── words.json        ← committed (schema bersentence)
│       │   ├── script.json       ← committed
│       │   └── narasi*.wav       ← ignored
│       ├── 05-overlay/
│       │   ├── index.html        ← committed (hasil build)
│       │   ├── build.py          ← committed (konten produksi, P1-2)
│       │   ├── musik.json        ← opsional, committed (P2-3)
│       │   ├── hyperframes.json
│       │   └── assets/           ← plate.mp4 ignored, vendor committed
│       ├── 06-output/            ← ignored (video, cover, caption)
│       │   ├── film-final.mp4
│       │   ├── <slug>-v2.mp4, <slug>-v2-phone.mp4   ← P2-1
│       │   ├── waktu.json        ← waktu per tahap (P0-3)
│       │   ├── juri/juri-v1.json ← committed (hasil juri 6+5, P0-5)
│       │   └── qa/               ← contact sheet, qa-final.json (P0-6)
│       ├── 07_cover.sh           ← script cover khusus video ini
│       ├── job.env               ← angka produksi (P1-1)
│       ├── riwayat.md            ← versi + perubahan (P2-1)
│       ├── TITIK_PERIKSA.md      ← checklist gate (P0-2)
│       ├── laporan.md            ← committed
│       └── .gitignore
│
├── scripts/                     ← kode pipeline bersama
│   ├── 01_scene_template.py     ← scene lama (fallback, bukan acuan)
│   ├── 02_render_plate.sh       ← render frame (resume/range, P1-7)
│   ├── 03_encode_plate.sh       ← frame → MP4 + loop frame
│   ├── 04_tts_align.py          ← TTS + timestamp per kata
│   ├── 05_build_overlay.py      ← dispatcher/fallback overlay (produksi pakai build.py)
│   ├── 06_finalize.sh           ← mux + cover + caption + versi (P2-1)
│   ├── align_captions.py
│   ├── cek_label.py             ← cek labels.json (P1-5)
│   ├── cek_naskah.py            ← Gate 0 (P0-4)
│   ├── cues.py                  ← cue berbasis kata (P1-4)
│   ├── jobcfg.py                ← baca job.env (P1-1)
│   ├── musik.py                 ← musik.json + filter mix (P2-3)
│   ├── overlay_engine.py        ← engine overlay
│   ├── overlay_kit.py           ← kartu/chip/safe area (P2-7)
│   ├── preview_cues.py          ← preview ladder (P1-6)
│   ├── preview_frames.py
│   ├── prodpaths.py             ← resolver folder produksi
│   ├── qa_final.py              ← Gate 4 (P0-6)
│   ├── qa_frames.py             ← scan frame (P1-7)
│   ├── qa_scene.py              ← Gate 2 (P1-6)
│   ├── rerender_plate.sh        ← render ulang rentang (P1-7)
│   ├── riwayat.py               ← tulis riwayat.md (P2-1)
│   ├── scene_kit.py             ← primitif scene (P2-7)
│   └── lib.sh
│
├── docs/                        ← RUNBOOK.md + production record (P2-5)
├── tests/                       ← unit test + selftest end-to-end (P1-8)
│
├── prompts/
│   ├── NASKAH.md                ← prompt riset & naskah
│   └── AI_JURI.md               ← prompt quality gate
│
└── tts/openrouter/              ← dokumentasi + API key OpenRouter
```

Penanda fase: `labels.json` (P1-5), `script.json` (P1-3), `waktu.json` (P0-3),
`qa/`, `TITIK_PERIKSA.md` (P0-2), `job.env` (P1-1), dan `riwayat.md` (P2-1)
sudah ada di produksi RGB. Produksi baru mendapatkannya dari `template/`
lewat `run.py --new`; jangan membuat file itu manual tanpa alasan.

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

| Tahap | Aksi | Output (relatif ke folder produksi) | Gate / QA |
|---|---|---|---|
| 2 | TTS + alignment | `narasi-rapi.wav`, `words.json` | **Gate 1** — dengarkan narasi, setujui `words.json` (manusia) |
| 3 | Scene Blender (durasi ikut narasi) | `02-blender/scene.blend` | **Gate 2** — `preview.png` + 3–5 still; `qa_scene.py` (P1-6) |
| 4 | Render plat | `03-plate/f_*.png` | — |
| 5 | Encode plat | `05-overlay/assets/plate.mp4` | — |
| 6 | Build overlay | `05-overlay/index.html` | **Gate 3** — `hyperframes preview` / `lint`, tes 3 detik |
| 7 | Render HyperFrames | `06-output/film-silent.mp4` | — |
| 8 | Mux + cover + caption + versi | `<slug>-v<N>.mp4`, `<slug>-v<N>-phone.mp4`, `film-final.mp4`, `cover.jpg`, `caption.txt`, `riwayat.md` | **Gate 4** — tonton 2×; `qa_final.py` (P0-6), `ebur128` |

Gate 0 (sebelum tahap 2) memeriksa kontrak: naskah 115–135 kata, fakta/angka,
label, caption, ejaan, tanpa CTA. Alatnya `scripts/cek_naskah.py` (P0-4).
Daftar lengkap gate ada di [AGENTS.md](AGENTS.md) dan TUTORIAL bagian 11.
`run.py --pause 2,3,6,8` (default di TTY) berhenti di gate untuk persetujuan
manusia; `--yes` melewati semua, `--pause none` mematikannya.

Audio sengaja dijalankan **sebelum** render 3D. Durasi plat diambil dari
kata terakhir `words.json` dan durasi audio (yang paling panjang), jadi plat
dan narasi selalu sama panjang.

## Yang di-commit per produksi

Supaya repo tetap ringan dan reproducible:

| Masuk git | Tidak masuk git (regenerable) |
|---|---|
| `01-riset/` (naskah, fakta, caption, ejaan, `labels.json`) | `02-blender/` (scene.blend, preview) |
| `02-blender/scene.py`, `05-overlay/build.py` | `04-audio/narasi*.wav` |
| `04-audio/words.json`, `04-audio/script.json` | `05-overlay/assets/plate.mp4` |
| `05-overlay/index.html` | `05-overlay/assets/loop-frame.png` |
| `05-overlay/hyperframes.json` | `05-overlay/.hyperframes/` |
| `05-overlay/musik.json` (opsional, data) | `05-overlay/assets/music/*`, `assets/sfx/*` (aset berlisensi) |
| `job.env`, `riwayat.md`, `laporan.md`, `TITIK_PERIKSA.md`, `07_cover.sh` (kalau ada), `06-output/juri/*.json` (hasil juri 6+5) | `06-output/` (film, versi, phone, cover, caption, `waktu.json`, `qa/`) |

Aturan ini ada di `.gitignore` tiap produksi (disalin dari template).
`06-output/` di-ignore, tetapi `06-output/juri/*.json` adalah pengecualian:
hasil juri adalah artefak keputusan, bukan output regenerable.

## Instalasi

```bash
# Prasyarat: Blender 4.5 LTS (default; 5.3 sudah diuji), Node 22+,
# FFmpeg, Python 3.11+

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Uji cepat

```bash
# 21 detik di laptop ini: produksi 2 detik dari template, render, mux, QA
bash tests/selftest.sh

# unit test Python
.venv/bin/python -m unittest discover -s tests -p "test_*.py"
```

Selftest memakai folder temp, tidak menyentuh `production/`. HyperFrames
opsional; kalau tidak tersedia, langkah itu SKIP dan sisanya tetap diuji.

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
| `02-blender/scene.py` produksi (P1-2) | ✅ render OK (film RGB) | Blender 4.5.16 & 5.3.0, EEVEE, 1080×1920 |
| `01_scene_template.py` | ✅ render OK (fallback lama) | Blender 4.5.16 & 5.3.0, EEVEE, 1080×1920 |
| `02_render_plate.sh` | ✅ 495 frame (film lama 16,5 dtk) | Blender 4.5.16, ~2 dtk/frame |
| `03_encode_plate.sh` | ✅ encode OK | ffmpeg 6.x |
| `04_tts_align.py` | ✅ TTS + align OK | OpenRouter HeyGen + faster-whisper `small` (CPU) |
| `05-overlay/build.py` produksi (P1-2) | ✅ 0 error, 16 warning advisory | `hyperframes lint` (film RGB; warning soal organisasi komposisi) |
| Render HyperFrames | ✅ MP4 keluar | 1080×1920, 495 frame, 28,5 dtk (film lama 16,5 dtk) |
| `06_finalize.sh` | ✅ audio ter-mux | ffmpeg, AAC 192k, 48 kHz mono |

**Benchmark terukur — dua skala, jangan dicampur:**

| Skala | Frame | Render plat (Blender, 1080×1920, 16 samples) |
|---|---|---|
| Film lama 16,5 dtk | 495 | ~17 menit @ ~2 dtk/frame di GTX 1050 Ti |
| Film 60 dtk (RGB) | 1.804 | ~60 menit @ ~2 dtk/frame di GTX 1050 Ti |

Konteks hardware: laptop **GTX 1050 Ti 4 GB, Blender 4.5.16, EEVEE,
16 samples**. Frame pertama ~46 detik karena kompilasi shader; angka di atas
untuk frame berikutnya. `production/kenapa-layar-rgb-printer-cmy/laporan.md`
mencatat ~3 dtk/frame pada sebagian render (hook dirender ulang), jadi
anggarkan **60–90 menit** untuk film 60 detik. Ukur 10 frame pertama di
mesinmu sendiri; angka bisa beda.

Benchmark lama (pembanding, bukan target):

- Home server, Intel i3-7100, 4 core, tanpa GPU: Blender 1080×1920
  @ 16 samples **9,3 dtk/frame**; HyperFrames **~65 ms/frame**.
- GTX 1050 Ti: HyperFrames 495 frame (film lama 16,5 dtk) **~28,5 detik**;
  film 60 dtk (1.804 frame) **~2–4 menit**.

## Yang perlu disesuaikan

1. **Scene per produksi** — scene tiap film ada di
   `production/<judul>/02-blender/scene.py` (P1-2). `run.py` tahap 3 memakai
   file itu; `scripts/01_scene_template.py` hanya fallback kalau produksi
   belum punya scene. Ubah `build_object()` dan `build_internals()` di file
   produksi untuk benda yang berbeda. Template lamanya contoh meteran air.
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
