# Pipeline Video "Bedah Produk" — Tutorial Lengkap

Panduan membangun pipeline video explainer gaya **Kita Bedah** di laptop sendiri.
Disusun dari hasil reverse-engineering channel `@KitaBedah` + pengujian langsung
(Blender 4.5.9 headless & HyperFrames 0.9.37, diuji 12 November 2026).

> **Repo ini multi-produksi.** Setiap video punya folder sendiri di
> `production/<judul>/`. Semua path tahap 2–8 di tutorial ini relatif terhadap
> folder produksi itu. Script bersama dipanggil dari sana, misalnya
> `../../scripts/04_tts_align.py`. Cara paling praktis:
> `python run.py <slug>`. Lihat README untuk struktur lengkap.

---

## 0. Apa yang sebenarnya dipakai Kita Bedah

Ini penting supaya kamu meniru hal yang benar.

Dari halaman **kredit** mereka (`kitabedah.id/kredit`):

| Aset | Sumber | Lisensi |
|---|---|---|
| Model 3D properti | NVIDIA SimReady (via `codepawl/simready-glb`) | CC BY 4.0 |
| Benda pindai kecil | Google Scanned Objects (via `codepawl/scanned-objects-glb`) | CC BY 4.0 |
| HDRI studio & langit | Poly Haven | CC0 |
| Tekstur aspal/beton | ambientCG | CC0 |
| Base mesh tubuh | Blender Studio | CC0 |

Dari FAQ studio mereka: *"Animasinya kami gambar dengan alat gambar kami sendiri,
bukan potongan video stok."* Dan FAQ panduan: narator pakai **Google Cloud TTS**,
AI yang dipakai mereka **Claude**.

**Kesimpulan:** AI bukan video generator seperti Veo/Sora/Kling, tapi ini:

```
LLM  →  tulis script Blender Python  →  Blender render  →  TTS  →  overlay HTML  →  ffmpeg
```

AI adalah **penulis kode dan naskahnya**. Gambarnya render 3D deterministik.
Itu sebabnya gerak dan angkanya selalu konsisten — properti yang tidak dimiliki
video generator mana pun.

**Kenapa ini penting untukmu:** pipeline ini bisa 100% gratis (selain listrik).
Tidak ada biaya per-generate. Render 100 kali pun tidak nambah biaya.

---

## 1. Arsitektur pipeline

```
┌─────────────────────────────────────────────────────────────────┐
│  TAHAP 1 · RISET & NASKAH                  (LLM, ~10–20 menit)  │
│  output: fakta.md + naskah.txt (115–135 kata)                    │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  TAHAP 2 · SUARA                      (TTS, ~2–5 menit)         │
│  output: narasi.wav + narasi-rapi.wav + words.json              │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  TAHAP 3 · MODEL 3D + CUTAWAY    (Blender Python, ~2–10 menit)  │
│  durasi scene otomatis dari words.json                          │
│  output: 02-blender/scene.blend                                 │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  TAHAP 4 · RENDER PLAT      (EEVEE + GPU, ~60–90 menit)         │
│  output: 03-plate/f_0001.png ... (1080×1920, PNG)                │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  TAHAP 5 · ENCODE PLAT                 (ffmpeg, ~1 menit)       │
│  output: plate.mp4 + loop-frame.png                             │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  TAHAP 6 · BUILD OVERLAY             (Python, <10 detik)        │
│  output: index.html (caption karaoke, label, counter)           │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  TAHAP 7 · RENDER HYPERFRAMES     (~2–4 menit film 60 dtk)      │
│  output: 06-output/film-silent.mp4 (tanpa audio)                │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  TAHAP 8 · FINAL MP4 + COVER           (<1 menit)               │
│  output: film-final.mp4 + cover.jpg + caption.txt + waktu.json  │
└─────────────────────────────────────────────────────────────────┘
```

**Catatan urutan:** `run.py` memakai 8 nomor tahap (2 = TTS, 3 = scene,
4 = render, 5 = encode, 6 = overlay, 7 = render HyperFrames, 8 = final).
Audio didahulukan supaya durasi plat mengikuti narasi, bukan sebaliknya.

**Konteks angka waktu:** rentang di atas untuk **film 60 detik** (1.804
frame, 1080×1920, 30 fps) di laptop **GTX 1050 Ti 4 GB, Blender 4.5.16,
EEVEE 16 samples**. Render plat ~2 dtk/frame ≈ 60 menit; laporan produksi
RGB mencatat ~3 dtk/frame pada sebagian render, jadi anggarkan 60–90 menit.
Di GPU/CPU lain angkanya bisa jauh berbeda. Ukur 10 frame pertama sebelum
commit ke render penuh. Rincian ada di bagian 7.5.

**Prinsip kunci:** plat 3D dan overlay **dipisah**. Kalau caption salah, kamu
tidak perlu render ulang Blender — cuma render overlay (detik, bukan jam).

---

## 2. Kebutuhan sistem

### Hardware

| Komponen | Minimum | Nyaman |
|---|---|---|
| GPU | NVIDIA 4 GB (GTX 1650 / RTX 3050) | RTX 3060 12 GB |
| RAM | 16 GB | 32 GB |
| Disk | 20 GB kosong | 60 GB (cache frame PNG besar) |
| CPU | 4 core | 8 core |

**Soal 4 GB VRAM:** cukup untuk gaya ini. Kita pakai **EEVEE**, bukan Cycles.
EEVEE butuh VRAM jauh lebih sedikit. Kalau Blender kehabisan VRAM, turunkan
`taa_render_samples` atau resolusi render.

**Kalau di Windows:** semua jalan native. Blender punya build Windows resmi,
HyperFrames jalan di Node Windows. Tidak perlu WSL — tapi kalau mau, WSL2 juga bisa.

### Software

| Tool | Versi diuji | Fungsi |
|---|---|---|
| **Blender** | 4.5.9 LTS | model 3D + render |
| **Python** | 3.11+ | orkestrasi |
| **Node.js** | 22 atau 24 | HyperFrames |
| **FFmpeg** | 6+ | encode, mux audio |
| **faster-whisper** | terbaru | timestamp per kata |

---

## 3. Instalasi

### 3.1 Blender

Download dari `download.blender.org/release/` — pilih **4.5 LTS** (bukan 5.x,
API-nya berubah).

```bash
# Linux
curl -LO https://download.blender.org/release/Blender4.5/blender-4.5.9-linux-x64.tar.xz
tar -xf blender-4.5.9-linux-x64.tar.xz
sudo mv blender-4.5.9-linux-x64 /opt/blender
sudo ln -s /opt/blender/blender /usr/local/bin/blender
```

```powershell
# Windows (PowerShell)
# Download installer .msi dari situs yang sama, lalu tambahkan ke PATH:
# C:\Program Files\Blender Foundation\Blender 4.5\
```

Verifikasi:

```bash
blender --version
# Blender 4.5.9 LTS
```

**Aktifkan GPU di Blender:**
`Edit → Preferences → System → Backends` → pilih **CUDA** atau **OptiX**
(OptiX untuk RTX, CUDA untuk GTX). Centang kartu grafismu.

### 3.2 FFmpeg

```bash
# Linux (Debian/Ubuntu)
sudo apt install ffmpeg
# macOS
brew install ffmpeg
# Windows
winget install Gyan.FFmpeg
```

### 3.3 Node + HyperFrames

```bash
node --version   # harus >= 22
npm install -g hyperframes
# atau tanpa global:
npx hyperframes --version
```

### 3.4 Python deps

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Atau manual: `pip install faster-whisper edge-tts soundfile numpy`.

`faster-whisper` butuh model (~150 MB untuk `small`). Diunduh otomatis saat
pertama dipakai.

### 3.5 TTS

Pilih salah satu:

**Opsi A — OpenRouter (HeyGen Voice Turbo)**
```bash
# dari production/<judul>/
# taruh key di tts/openrouter/api-key, atau:
export OPENROUTER_API_KEY=sk-or-v1-...
../../.venv/bin/python ../../scripts/04_tts_align.py --engine openrouter
```

**Opsi B — Google Cloud TTS** (yang dipakai Kita Bedah, paling natural)
```bash
pip install google-cloud-texttospeech
export GOOGLE_APPLICATION_CREDENTIALS=/path/ke/service-account.json
```
Suara Indonesia: `id-ID-Standard-A` (female), `id-ID-Standard-B` (male),
`id-ID-Wavenet-A` (lebih natural, lebih mahal).

**Opsi C — Gratis & offline: Piper TTS**
```bash
pip install piper-tts
# download voice Indonesia dari huggingface.co/rhasspy/piper-voices
echo "teks" | piper --model id_ID-voice.onnx --output_file out.wav
```
Kualitas di bawah Google tapi gratis penuh dan offline.

**Opsi D — Edge TTS** (gratis, kualitas bagus, butuh internet)
```bash
pip install edge-tts
edge-tts --voice id-ID-ArdiNeural --text "teks" --write-media out.mp3
```

---

## 4. Struktur proyek

```
motion-graphics-pipeline/
├── template/                 # kerangka video baru
│   ├── 01-riset/
│   │   ├── naskah.txt.example
│   │   ├── fakta.md.example
│   │   ├── caption.txt.example
│   │   ├── labels.json.example
│   │   └── ejaan.json
│   ├── 02-blender/scene.py.example
│   ├── 05-overlay/
│   │   ├── build.py.example
│   │   ├── musik.json.example
│   │   ├── hyperframes.json
│   │   └── assets/vendor/gsap.min.js
│   ├── TITIK_PERIKSA.md.example   # checklist gate (P0-2)
│   ├── job.env.example            # sumber angka (P1-1)
│   ├── riwayat.md.example         # tabel versi (P2-1)
│   └── laporan.md.example
│
├── production/
│   └── <judul-video>/
│       ├── 01-riset/
│       │   ├── fakta.md              # daftar fakta + sumber + label
│       │   ├── naskah.txt            # 115–135 kata
│       │   ├── caption.txt           # caption + hashtag
│       │   ├── ejaan.json            # opsional, koreksi bacaan TTS
│       │   └── labels.json           # label + kata anchor (P1-5)
│       ├── 02-blender/               # scene.py committed; blend/preview ignored
│       ├── 03-plate/                 # ignored: frame render
│       ├── 04-audio/
│       │   ├── narasi.wav            # ignored
│       │   ├── narasi-rapi.wav       # ignored
│       │   ├── words.json            # committed: timestamp per kata (schema baru)
│       │   └── script.json           # committed: kalimat + SID (P1-3)
│       ├── 05-overlay/
│       │   ├── index.html            # committed: komposisi HyperFrames
│       │   ├── musik.json            # opsional (P2-3): musik + SFX, committed
│       │   ├── assets/
│       │   │   ├── plate.mp4         # ignored: plat hasil encode
│       │   │   ├── vendor/gsap.min.js
│       │   │   ├── music/*.mp3       # ignored: aset berlisensi, tidak di-commit
│       │   │   └── sfx/*.mp3         # ignored: aset berlisensi, tidak di-commit
│       │   └── hyperframes.json
│       ├── 06-output/                # ignored: film, cover, caption
│       │   ├── waktu.json            # waktu per tahap (P0-3)
│       │   └── qa/                   # contact sheet, qa-final (P0-6)
│       ├── 07_cover.sh               # opsional, khusus video ini
│       ├── TITIK_PERIKSA.md          # checklist gate (P0-2)
│       ├── laporan.md                # committed
│       ├── riwayat.md                # committed: versi + skor juri (P2-1)
│       └── .gitignore
│
├── scripts/                  # kode pipeline bersama
│   ├── 01_scene_template.py  # scene lama (fallback)
│   ├── 02_render_plate.sh    # render + resume/range (P1-7)
│   ├── 03_encode_plate.sh
│   ├── 04_tts_align.py
│   ├── 05_build_overlay.py   # dispatcher/fallback; produksi pakai build.py
│   ├── 06_finalize.sh        # mux + loudness + versi + riwayat
│   ├── cues.py               # cue berbasis kata (P1-4)
│   ├── musik.py              # musik.json + filter mix (P2-3)
│   ├── scene_kit.py          # primitif/material/kamera/mode scene (P2-7)
│   ├── overlay_kit.py        # kartu/chip/safe area di atas overlay_engine (P2-7)
│   ├── qa_final.py / qa_scene.py / qa_frames.py
│   ├── cek_naskah.py / cek_label.py
│   ├── riwayat.py / kinerja.py / ref_teardown.py
│   └── prodpaths.py          # resolver folder produksi

├── docs/                     # RUNBOOK.md + template catatan produksi
├── tests/                    # unit test + selftest.sh
│
├── prompts/
├── tts/openrouter/
├── requirements.txt
├── AGENTS.md                 # runbook AI: peran, gate, aturan keras
└── run.py                    # orkestrator multi-produksi
```

Buat produksi baru dari template:

```bash
python run.py --new "judul video baru"
```

Perintah di atas menyalin `template/` ke `production/<slug>/` dan mengganti
akhiran `.example` menjadi nama file sebenarnya (kecuali `musik.json.example`,
yang sengaja tetap contoh). Salinan sudah berisi `TITIK_PERIKSA.md`,
`job.env`, `02-blender/scene.py`, `05-overlay/build.py`, `labels.json`, dan
`riwayat.md`; isi naskah/fakta lebih dulu sebelum menjalankan tahap 2.

---

## 5. Tahap 1 — Riset & naskah (run.py tahap 1)

### 5.1 Aturan fakta

Setiap angka **wajib** punya label sumber:

```markdown
# fakta.md

## Resmi
- Rasio CVT: 2,52:1 → 0,82:1
  Sumber: buku manual pemilik Yamaha NMAX 2020, hlm. 4-12
- Enam roller, masing-masing 15 gram
  Sumber: brosur resmi Yamaha

## Dari media
- Putaran mesin saat kopling menyambung: ~1.700 RPM
  Sumber: review otomotif (tidak resmi, dipakai sebagai ilustrasi)

## Dimodelkan
- Berat efektif beban roller pada 8.000 RPM ≈ 40 kg
  Catatan: angka model, TIDAK ditulis sebagai fakta di layar
```

Aturan: yang **dimodelkan** tidak boleh muncul sebagai angka di layar.
Ini yang membedakan konten kredibel dari konten asal-asalan.

### 5.2 Struktur naskah (115–135 kata)

Target kerja untuk film 60 detik adalah **115–135 kata**. **Hard fail >150
kata**; jangan tayangkan. Naskah yang jauh di bawah 115 kata biasanya
meninggalkan jeda kosong di plat.

Pola dari film terlaris mereka:

1. **Hook** — momen yang pernah dialami penonton, dengan bunyinya
2. **Satu pertanyaan**, dijawab tuntas
3. **Satu narator**, satu rekaman
4. **Padat & spesifik** — angka asli, nama bagian asli
5. **Loop** — kalimat terakhir nyambung ke kalimat pertama

Contoh kerangka:

```
[Hook/bunyi]  "Lampu hijau, gaspol. Nggak pernah oper gigi. Kok bisa?"
[Sebab 1]     "Kampas gandanya belum nyentuh mangkok."
[Sebab 2]     "Enam roller, masing-masing cuma lima belas gram."
[Mekanisme]   "Makin kenceng mesin, makin kuat roller terlempar."
[Akibat]      "Depan membesar, belakang mengecil."
[Loop]        "Giginya pindah sendiri, tiap kali."
```

### 5.3 Ejaan untuk TTS

Pisahkan **yang diucapkan** dari **yang ditulis di layar**:

| Diucapkan | Ditulis |
|---|---|
| mejikom | magic com |
| taimer | timer |
| seratus tiga derajat | 103 °C |
| gaspol | gaspol |

Buat file `ejaan.json`:

```json
{
  "magic com": "mejikom",
  "timer": "taimer",
  "103 °C": "seratus tiga derajat",
  "CVT": "ce-fe-te",
  "RPM": "er-pe-em"
}
```

---

## 6. Model 3D & cutaway (run.py tahap 3)

Inti gayanya ada di sini. Bukan modeling manual — **primitif + boolean**.

### 6.1 Konsep cutaway

Benda dibuat dari primitif (cylinder, cube, torus), lalu **dipotong seperempat**
dengan boolean difference supaya isinya kelihatan.

```python
# Potong kuadran dekat kamera (x>0, y<0)
bpy.ops.mesh.primitive_cube_add(size=1, location=(1.6, -1.6, 1.0))
cutter = bpy.context.object
cutter.scale = (3.2, 3.2, 3.2)

for obj in objek_yang_dipotong:
    md = obj.modifiers.new("cut", 'BOOLEAN')
    md.operation = 'DIFFERENCE'
    md.object = cutter
    md.solver = 'EXACT'
```

**Jebakan yang sudah aku alami:** kalau cutter terlalu besar dan posisinya
salah, yang terpotong bisa 3/4 benda, bukan 1/4. Selalu render 1 frame dulu
sebelum render animasi penuh.

### 6.2 Kamera isometrik

```python
cam.data.type = 'ORTHO'        # orthographic = kunci look isometrik
cam.data.ortho_scale = 3.9     # atur zoom
cam.location = (5.0, -5.0, 3.2)
# arahkan ke target kosong di tengah benda
```

Orthographic penting. Pakai perspective dan hasilnya langsung terasa "murah".

### 6.3 Pencahayaan (3 lampu)

```python
# key — kuat, dari depan-kanan-atas
area((4, -5, 6), energy=900, size=5)
# fill — lembut, dingin, dari kiri
area((-5, -2, 4), energy=320, size=6, color=(0.85, 0.92, 1.0))
# rim — hangat, dari belakang
area((-2, 5, 5), energy=420, size=5, color=(1.0, 0.95, 0.88))
```

Latar krem: `(0.94, 0.92, 0.87)`.

### 6.4 Kode warna (WAJIB konsisten)

Ini yang bikin Kita Bedah terasa "satu sistem":

| Warna | RGB | Arti |
|---|---|---|
| 🔴 Merah | `(0.82, 0.18, 0.16)` | panas / listrik |
| 🔵 Biru | `(0.10, 0.35, 0.90)` | magnet |
| 🟡 Kuning | `(0.95, 0.85, 0.25)` | bagian ini, sekarang |
| 🟢 Hijau | `(0.15, 0.60, 0.30)` | aman / hangat |
| 🟠 Oranye | `(0.95, 0.55, 0.15)` | lebih panas dari seharusnya |

Pakai warna yang sama di **semua** film. Penonton belajar kodenya.

### 6.5 Script scene per produksi (`scene_kit.py`)

Scene film tinggal di `production/<judul>/02-blender/scene.py` dan **hanya
berisi konten**: objek, warna, teks, kamera, dan timing cue. Primitif,
material, kamera/tracking, visibilitas, setup render, mode, dan dump ada di
`scripts/scene_kit.py` (P2-7). Jangan menyalin ulang helper itu ke produksi.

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
    jalankan(bangun, __file__)          # butuh_cues=True kalau memakai cue
```

Kit membaca `job.env` lewat `jobcfg.py` (`FPS`, `DUR`, `SPP`), jadi jangan
menulis 60/30/16 di scene. `ktx.cues` berisi `Cues` (`ktx.cues.T`,
`.sentence`) yang dipakai untuk batas shot, marker, dan visibilitas. Contoh
minimal yang selalu sinkron dengan kit: `template/02-blender/scene.py.example`;
acuan lengkap: `production/kenapa-layar-rgb-printer-cmy/02-blender/scene.py`.

Jalankan dari folder produksi (mode sama seperti dulu: `build`, `blend`,
`none`, `still`, `list`, `anim`, plus `--dump`):

```bash
cd production/<judul>
blender -b --python 02-blender/scene.py -- none --dump /tmp/scene.json
blender -b --python 02-blender/scene.py -- list --frames 1,100 --out-dir /tmp/stills
```

`scripts/01_scene_template.py` tetap ada sebagai fallback legacy; jangan
menambah fitur baru di sana.

### 6.6 Simpan scene

```python
bpy.ops.wm.save_as_mainfile(filepath="02-blender/scene.blend")
```

Simpan supaya bisa iterasi tanpa rebuild.

---

## 7. Render plat (run.py tahap 4–5)

### 7.1 Setting render

```python
scn.render.engine = 'BLENDER_EEVEE_NEXT'
scn.eevee.taa_render_samples = 16      # 16 cukup; 32 lebih halus tapi 2× lama
scn.eevee.use_raytracing = True        # bayangan & refleksi
scn.render.resolution_x = 1080
scn.render.resolution_y = 1920
scn.render.fps = 30
scn.render.image_settings.file_format = 'PNG'
scn.view_settings.view_transform = 'Standard'   # JANGAN Filmic/AgX — warna jadi pudar
```

**`view_transform = 'Standard'`** itu krusial. Default Blender pakai AgX/Filmic
yang bikin warna desaturasi. Gaya Kita Bedah butuh warna solid dan rata.

### 7.2 Background transparan (opsional tapi disarankan)

```python
scn.render.film_transparent = True
scn.render.image_settings.color_mode = 'RGBA'
```

Keuntungan: latar bisa diganti di tahap overlay tanpa render ulang.
Kerugian: bayangan di lantai hilang — perlu shadow catcher terpisah.

**Saran untuk film pertama:** pakai latar krem solid. Lebih simpel, hasilnya
sudah benar.

### 7.3 Render animasi

Jalankan dari folder produksi:

```bash
blender -b 02-blender/scene.blend \
  -o //03-plate/f_#### \
  -F PNG \
  -a
```

### 7.4 Encode ke video

```bash
ffmpeg -framerate 30 -i 03-plate/f_%04d.png \
  -c:v libx264 -preset slow -crf 18 \
  -pix_fmt yuv420p \
  05-overlay/assets/plate.mp4
```

`crf 18` = kualitas tinggi. Jangan pakai `crf 0` (lossless) — file jadi raksasa
dan Chrome akan lambat decode-nya.

### 7.5 Benchmark nyata

Diukur di **Intel i3-7100, 4 core, tanpa GPU sama sekali**:

| Resolusi | Samples | Waktu/frame |
|---|---|---|
| 540×960 | 16 | 2,8 detik |
| 1080×1920 | 32 | 11 detik |
| 1080×1920 | 16 (estimasi) | ~6 detik |

**Proyeksi dengan GTX 1650 4 GB:** EEVEE biasanya **5–15× lebih cepat**.
Jadi 1080×1920 @ 16 samples ≈ **0,4–1,2 detik/frame**.

Film 40 detik @ 30fps = **1.200 frame** (skala lama; target sekarang 60 dtk):

| Setup | Waktu render |
|---|---|
| i3 tanpa GPU (diukur) | ~3 jam |
| GTX 1650 (proyeksi) | ~8–25 menit |
| RTX 3060 (proyeksi) | ~4–12 menit |

**Ukur sendiri** dengan render 10 frame pertama — lihat "Time:" di log.

**Di laptop ini (GTX 1050 Ti 4 GB, Blender 4.5.16, 1080×1920, 16 samples):**
frame pertama ~46 detik (kompilasi shader), frame berikutnya ~2 detik.

| Skala | Frame | Waktu render plat |
|---|---|---|
| Film lama 16,49 dtk | 495 | ~17 menit @ ~2 dtk/frame |
| Film 60 dtk (RGB) | 1.804 | ~60 menit @ ~2 dtk/frame |

Durasi 16,49 detik = 495 frame (kata terakhir + padding 0,4 detik, atau
durasi audio + 0,05 detik — diambil yang paling panjang). Laporan produksi
RGB mencatat ~3 dtk/frame pada sebagian render (hook dirender ulang), jadi
**anggarkan 60–90 menit** untuk film 60 detik. Angka ini khusus GTX 1050 Ti;
ukur 10 frame pertama di mesinmu sendiri sebelum render penuh.

### 7.6 Resume, render sebagian, dan QA frame

Render penuh jarang perlu diulang dari nol. `02_render_plate.sh` punya
`--resume` dan `--range`, dengan manifest supaya keputusan render tidak menebak.

**Manifest.** Setiap render menulis `03-plate/manifest.json` (atomik) berisi
`scene_sha256`, `frames`, `fps`, `samples`, `first`, `last`, `started_at`,
`finished_at`, `blender`, `mode`, `partial`, `ranges`. `--resume` hanya
melompati frame kalau sha256 scene + jumlah frame + fps + samples sama dan
`partial` bukan true. Tanpa manifest, dianggap tidak cocok → render penuh.

```bash
cd production/<judul>
bash ../../scripts/02_render_plate.sh --resume
```

Kalau render terputus, jalankan perintah yang sama; hanya frame hilang yang
dirender. Kalau `scene.blend` berubah, hash tidak cocok: di TTY script minta
konfirmasi, di non-TTY berhenti dan minta `--force`. Frame lama **diarsipkan**
ke `03-plate.old/<timestamp>/`, bukan dihapus. `--clean-old --force` adalah
satu-satunya jalan menghapus.

**Render rentang.** Untuk memperbaiki beberapa frame tanpa menyentuh sisanya:

```bash
bash ../../scripts/02_render_plate.sh --range 420-480
```

Frame lama di rentang itu dipindah ke `03-plate.old/`, lalu hanya rentang itu
yang dirender. Plate bisa jadi campuran; manifest menandai `partial: true`
kalau scene berubah, dan `--resume` berikutnya tidak akan melompati frame.
`--dry-run` mencetak rencana (frame, arsip, manifest) tanpa memanggil Blender.

**Control frame.** `rerender_plate.sh` membungkus `--range` dengan pemeriksaan:

```bash
bash ../../scripts/rerender_plate.sh --range 420-480
```

Ia menyalin frame A-1 dan B+1 ke `03-plate.control/`, merender rentang, lalu
merender ulang dua control frame itu. Kalau mean absolute difference > 6
(`--threshold`), scene berubah di luar rentang → peringatan dan exit 2; jangan
encode sebelum memutuskan render penuh. Script ini tidak encode.

**QA frame.** Sebelum encode, cari frame yang menyimpang:

```bash
../../.venv/bin/python ../../scripts/qa_frames.py --production .
```

Script menghitung rata-rata grayscale tiap frame (downscale 135×240), lalu
membandingkan frame dengan tetangga kiri dan kanan. Frame yang menonjol dari
keduanya (selisih > `--threshold`, default 12) dicatat sebagai suspect. Hasil
ke `06-output/qa/scan.json`, crop 3 suspect terkuat ke
`06-output/qa/frame-suspect-*.jpg`. Cache di `03-plate/.qa-cache.json` memakai
mtime+size, jadi scan ulang cepat. Exit code 0 walau ada suspect — ini alat
ukur, keputusan tetap di manusia.

---

## 8. Suara & timestamp (run.py tahap 2)

### 8.1 Generate narasi

**OpenRouter / HeyGen Voice Turbo (dipakai pipeline ini):**
```bash
# dari production/<judul>/
# key: tts/openrouter/api-key atau OPENROUTER_API_KEY
../../.venv/bin/python ../../scripts/04_tts_align.py \
  --engine openrouter \
  --openrouter-model heygen/heygen-voice-1-turbo \
  --openrouter-voice bram
```

Script mengubah PCM 44,1 kHz dari HeyGen menjadi WAV 48 kHz mono, lalu
memotong jeda dan membuat `words.json`.

**Google Cloud TTS:**
```python
from google.cloud import texttospeech

client = texttospeech.TextToSpeechClient()
resp = client.synthesize_speech(
    input=texttospeech.SynthesisInput(text=naskah),
    voice=texttospeech.VoiceSelectionParams(
        language_code="id-ID",
        name="id-ID-Wavenet-A",
    ),
    audio_config=texttospeech.AudioConfig(
        audio_encoding=texttospeech.AudioEncoding.LINEAR16,
        sample_rate_hertz=48000,
        speaking_rate=1.05,          # sedikit cepat, terasa energik
        pitch=-1.0,                   # sedikit rendah, terasa dewasa
    ),
)
open("04-audio/narasi.wav", "wb").write(resp.audio_content)
```

**Edge TTS (gratis):**
```bash
edge-tts --voice id-ID-ArdiNeural \
         --rate=+5% --pitch=-2Hz \
         --text "$(cat 01-riset/naskah.txt)" \
         --write-media 04-audio/narasi.mp3
ffmpeg -i 04-audio/narasi.mp3 -ar 48000 04-audio/narasi.wav
```

### 8.2 Buat 3 take, pilih yang terbaik

Kita Bedah rekam 3 kali lalu dinilai. Kamu bisa lakukan hal sama:

```bash
for i in 1 2 3; do
  edge-tts --voice id-ID-ArdiNeural --text "$(cat naskah.txt)" \
           --write-media 04-audio/take-$i.mp3
done
```

Dengarkan ketiganya. Pilih yang paling enak. (TTS deterministik biasanya
identik, tapi Google Cloud punya sedikit variasi.)

### 8.3 Rapikan jeda

Jeda panjang bikin penonton bosan. Potong pakai ffmpeg:

```bash
# hapus silence > 0.4 detik, sisakan 0.15 detik
ffmpeg -i 04-audio/narasi.wav \
  -af "silenceremove=stop_periods=-1:stop_duration=0.4:stop_threshold=-35dB:stop_silence=0.15" \
  04-audio/narasi-rapi.wav
```

### 8.4 Timestamp per kata

Ini yang bikin caption karaoke nyala tepat waktu.

```python
# scripts/04_tts_align.py
from faster_whisper import WhisperModel
import json

model = WhisperModel("small", device="cuda", compute_type="float16")
segments, _ = model.transcribe(
    "04-audio/narasi-rapi.wav",
    language="id",
    word_timestamps=True,
)

words = []
for seg in segments:
    for w in seg.words:
        words.append({
            "word": w.word.strip(),
            "start": round(w.start, 3),
            "end": round(w.end, 3),
        })

json.dump(words, open("04-audio/words.json", "w"), ensure_ascii=False, indent=2)
print(f"{len(words)} kata")
```

**Kalau `device="cuda"` error:** ganti `device="cpu"` dan `compute_type="int8"`.
Model `small` di CPU ~2× durasi audio, masih wajar.

**Alternatif tanpa Whisper:** kalau TTS-mu bisa kasih timestamp langsung
(Google Cloud TTS dengan SSML `<mark>`), pakai itu — lebih akurat dan gratis.

### 8.5 Verifikasi

Buka `words.json`, cek kata terakhir. `end` terakhir harus ≈ durasi audio.

```bash
ffprobe -v error -show_entries format=duration -of csv=p=0 04-audio/narasi-rapi.wav
```

Kalau selisih > 0,3 detik, alignment-nya bermasalah — jangan lanjut.

---

## 9. Overlay HyperFrames (run.py tahap 6–7)

### 9.1 Scaffold

Folder `05-overlay/` sudah disiapkan oleh `run.py --new`. Kalau membuat manual
dari folder produksi:

```bash
mkdir -p 05-overlay && cd 05-overlay
npx hyperframes init .   # hanya kalau hyperframes.json belum ada
```

Ini menghasilkan `index.html`, `hyperframes.json`, `meta.json`.

### 9.2 Struktur komposisi

Elemen wajib punya atribut ini:

```html
<div id="root"
     data-composition-id="main"
     data-start="0"
     data-duration="40"
     data-width="1080"
     data-height="1920">
```

Setiap elemen yang muncul butuh:

```html
<div class="clip"
     data-start="1.2"        <!-- detik mulai -->
     data-duration="2.5"     <!-- berapa lama -->
     data-track-index="2">   <!-- layer; angka besar = di atas -->
```

Animasi pakai GSAP, didaftarkan ke `window.__timelines["main"]`:

```javascript
const tl = gsap.timeline({ paused: true });
tl.fromTo("#caption",
  { opacity: 0, y: 20 },
  { opacity: 1, y: 0, duration: 0.24, ease: "power2.out" },
  0.1);                       // 0.1 = detik mulai di timeline

window.__timelines["main"] = tl;
tl.seek(0);
```

**Jangan lupa `paused: true` dan `tl.seek(0)`.** Tanpa itu render kacau.

### 9.3 Plat video sebagai background

```html
<video class="plate clip"
       src="assets/plate.mp4"
       data-start="0" data-duration="40" data-track-index="0"
       muted playsinline></video>
```

```css
.plate { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
```

**Sudah aku verifikasi:** ini bekerja — plat Blender tampil sebagai background,
overlay HTML di atasnya, hasil satu MP4.

### 9.4 Caption karaoke

Bentuk paling sederhana: satu blok caption per kalimat, waktu diambil dari
`words.json`.

Generator otomatis:

Snippet ini ilustrasi cara mengelompokkan kata; entry produksi yang sebenarnya
adalah `production/<slug>/05-overlay/build.py` (mesin caption ada di
`scripts/overlay_engine.py`).

```python
# production/<slug>/05-overlay/build.py
import json

data = json.load(open("04-audio/words.json"))
words = data["words"] if isinstance(data, dict) else data

# kelompokkan jadi potongan ~6 kata
CHUNK = 6
chunks = []
for i in range(0, len(words), CHUNK):
    group = words[i:i+CHUNK]
    chunks.append({
        "text": " ".join(w["word"] for w in group),
        "start": group[0]["start"],
        "end": group[-1]["end"],
    })

html_parts = []
for i, c in enumerate(chunks):
    html_parts.append(f'''
    <div class="clip" data-start="{c["start"]:.2f}"
         data-duration="{c["end"]-c["start"]:.2f}"
         data-track-index="4">
      <div class="caption">{c["text"]}</div>
    </div>''')

print("".join(html_parts))
```

Untuk **karaoke per kata** (kata menyala satu per satu), pakai span dengan
animasi bertahap:

```html
<div class="caption">
  <span data-t="0.00">Meteran</span>
  <span data-t="0.32">air</span>
  <span data-t="0.58">nggak</span>
  <span data-t="0.74">pakai</span>
  <span data-t="1.10" class="hl">listrik,</span>
</div>
```

```javascript
document.querySelectorAll(".caption span").forEach(el => {
  const t = parseFloat(el.dataset.t);
  tl.to(el, { color: "#ffd84d", duration: 0.01 }, t);
});
```

**Safe area caption (keputusan 27 Nov 2026).** Default `bottom: 300px` dan
topbar `top: 54px`, diatur lewat `CAPTION_BOTTOM` / `TOPBAR_TOP` atau flag
`--caption-bottom` / `--topbar-top`. Batas aman yang dipakai: jangan taruh
teks kritis di **top 10%** (0–192 px) dan **bottom 20%** (1536–1920 px) frame
1080×1920. Caption 300 px masih masuk bottom 20% — butuh ≥384 px dari bawah
untuk benar-benar di luar area UI. Jadi **300/54 adalah exception yang
disetujui manusia**, bukan safe-area penuh. Uji P0-8: caption 220/300/360
semuanya masih di area UI bawah; topbar 120/150 menabrak headline. Jangan
mengubah 300/54 tanpa persetujuan manusia dan tanpa meninjau still.

### 9.5 Label & panah

```html
<div class="clip" data-start="3.2" data-duration="2.0" data-track-index="3">
  <div class="label" style="left:600px; top:860px;">BALING-BALING →</div>
</div>
```

```css
.label {
  position: absolute;
  background: #1b1b1b; color: #fff;
  border-radius: 18px; padding: 14px 26px;
  font-size: 42px; font-weight: 700;
  white-space: nowrap;
}
```

Posisi pakai `left`/`top` piksel — karena kanvas 1080×1920 fixed, itu deterministik.

### 9.6 Konten overlay: `overlay_engine.py` + `overlay_kit.py`

`production/<slug>/05-overlay/build.py` hanya berisi konten film: cue, teks,
kartu, warna, dan animasi. Dua modul bersama:

| Modul | Isi |
|---|---|
| `scripts/overlay_engine.py` | caption karaoke, label dari `labels.json`, timeline GSAP, CSS dasar, topbar, `dokumen_html`, CLI `jalankan` |
| `scripts/overlay_kit.py` | primitif di atas engine: `safe_area`, `text_card`, `chip_row`, `stat_counter`, `progress_bar`, `label_tag` |

```python
import overlay_engine as oe
import overlay_kit as ok

def bangun(konteks):
    total = konteks.total
    tl = oe.Timeline()
    dasar = ok.progress_bar(total, tl, "BEDAH WARNA")
    kartu = ok.text_card("card-x", 2.0, 8.0, "paper", 420, 260,
                         kicker="KICKER", title="Judul",
                         body='<div class="note">isi</div>')
    chips = ok.chip_row("chips-x", 2.0, 4.0, [
        {"id": "chip-r", "letter": "R", "name": "MERAH",
         "color": oe.HOT, "besar": True},
    ])
    # caption/label tetap lewat engine:
    caps = oe.caption_clips(oe.buat_chunks(konteks.kata, 6, 34), total)
    caption_html = oe.caption_html(caps, tl)
```

Caption karaoke dan label **tidak** disalin ke kit: tetap memakai
`oe.buat_chunks` / `oe.caption_clips` / `oe.caption_html` dan
`oe.label_clips` (data `01-riset/labels.json`). Kit tidak mengubah gaya,
font, warna, atau posisi caption. `safe_area()` hanya mengembalikan angka
(10% atas = 192 px, 20% bawah = 384 px) untuk dipakai konten/tes, bukan gate.
Contoh minimal: `template/05-overlay/build.py.example`.

### 9.7 Cue berbasis kata (`scripts/cues.py`)

Jangan menulis detik absolut untuk cue scene/overlay. Anchor ke kata atau
kalimat di `04-audio/words.json` (schema baru dengan `sid`) supaya cue ikut
bergeser saat naskah/audio berubah:

```python
import sys
sys.path.insert(0, "../../scripts")
from cues import Cues

C = Cues(
    words_path="04-audio/words.json",
    script_path="04-audio/script.json",  # default ditulis tahap 2; words.json sudah punya SID
)

C.sentence("S02")                 # awal kalimat S02
C.sentence("S02", end=True)       # akhir kalimat S02
C.T("S02", "printer")             # awal kata "printer" di S02
C.T("S02", "printer", end=True)   # akhir kata itu
C.phrase("Buka printer")          # frasa, boleh lintas SID
```

Normalisasi anchor: casefold, tanda baca dibuang, angka kata disamakan dengan
digit (`satu` → `1`, `dua puluh` → `20`; `6 juta` cocok dengan `enam juta`).
Anchor yang tidak ditemukan **gagal keras** dengan pesan SID + kata + kalimat.
Untuk produksi lama yang belum punya `script.json`, mode legacy memakai
`--allow-fallback` (atau `allow_fallback=True` di API): anchor yang hilang
menjadi `None` plus peringatan, bukan cue diam-diam yang salah. Dispatcher
overlay memilih mode itu otomatis hanya saat cue tidak bisa dimuat tanpa
`script.json`; jangan pakai fallback untuk produksi baru.

Scene produksi (`02-blender/scene.py`) memakai cue yang sama untuk batas shot,
marker kamera, dan visibilitas objek. Durasi total tetap dari `jobcfg.DUR`,
bukan angka hardcoded.

### 9.8 Musik, SFX, dan `-nomusic` (P2-3)

Musik dan SFX **tidak** ditulis sebagai detik hardcoded di `build.py` dan
tidak ada asetnya di repo. Satu file data per produksi:

```
production/<slug>/05-overlay/musik.json
production/<slug>/05-overlay/assets/music/bed.mp3     # tidak di-commit
production/<slug>/05-overlay/assets/sfx/klik.wav      # tidak di-commit
```

Contoh lengkap: `template/05-overlay/musik.json.example`. File itu **tidak**
di-rename oleh `python run.py --new`, jadi produksi baru tidak punya musik
sampai kamu menyalinnya sendiri.

```json
{
  "music": {"file": "assets/music/bed.mp3", "gain_db": -18, "ducking_db": -8,
            "fade_in": 0.5, "fade_out": 1.0, "loop": true},
  "sfx": [
    {"file": "assets/sfx/klik.wav", "at": 0.4, "gain_db": -6},
    {"file": "assets/sfx/nging.wav", "anchor": "S01 printer", "offset": 0.0,
     "gain_db": -8}
  ]
}
```

| Kunci | Arti |
|---|---|
| `music.file` | path relatif ke `05-overlay/`. `gain_db` **maksimal −18 dB** (narasi harus dominan). |
| `music.ducking_db` | berapa dB musik turun saat narasi bicara (default −8). |
| `music.fade_in` / `fade_out` | detik; `fade_out` dihitung dari akhir film. |
| `music.loop` | `true` = bed diulang (`-stream_loop -1`) lalu dipotong `atrim` ke durasi film. |
| `sfx[].at` | detik absolut dari awal film. |
| `sfx[].anchor` | `"SID kata"`, diselesaikan lewat `scripts/cues.py`. Anchor yang hilang **gagal keras**. |
| `sfx[].offset` | detik tambahan setelah anchor/at. |
| `sfx[].gain_db` | default −6, tidak boleh positif. |

Aturan: tiap cue SFX punya **tepat satu** dari `at` atau `anchor`; file harus
ada (kalau tidak, finalisasi berhenti dengan pesan jelas). Kunci yang tidak
dikenal ditolak supaya typo tidak diam-diam diabaikan. Untuk uji schema tanpa
aset: `python scripts/musik.py validasi --production production/<slug>
--allow-missing`.

**Ducking.** Musik diturunkan dengan volume automation deterministik dari
interval kalimat `words.json` (`scripts/musik.py`), bukan
`sidechaincompress`. Alasannya: kedalaman sidechain bergantung pada level
narasi, jadi "−8 dB" hanya perkiraan dan bisa memompa; ekspresi `volume`
memberi penurunan tepat `ducking_db` dan bisa diuji tanpa ffmpeg. Verifikasi
manual: jeda bicara vs bicara beda 8,0 dB pada film uji.

**Finalisasi.** `scripts/06_finalize.sh` membaca `musik.json`, membangun
campuran ke wav sementara, lalu menjalankan loudnorm dua pass **pada campuran
itu** (bukan pada narasi saja), dan tetap memverifikasi I/TP:

- ada music bed → `film-final.mp4` + `<slug>-v<N>.mp4` (dengan musik) dan
  `<slug>-v<N>-nomusic.mp4` (narasi + SFX). Keduanya wajib berbeda; kalau
  identik, finalisasi berhenti dengan ERROR.
- hanya SFX (tanpa `music`) → campuran tetap dipakai, `-nomusic` tidak dibuat.
- tanpa `musik.json` → perilaku lama: narasi saja, tanpa `-nomusic`.

Loudness master `-nomusic` diukur ulang dan ditulis ke
`06-output/qa/loudness-nomusic.txt`. Target tidak berubah: **−16 LUFS ±1**,
true peak **≤ −1,5 dBTP**.

**Preview overlay.** Kalau `musik.json` ada, `scripts/overlay_engine.py`
menambahkan `<audio>` (musik + SFX) ke `index.html` dan GSAP mengatur volume
+ ducking, supaya `npx hyperframes preview` terdengar. Tanpa `musik.json`,
HTML **byte-identik** dengan sebelumnya (tidak ada tag audio). Preview ini
hanya untuk mendengar; campuran final tetap dibuat `06_finalize.sh`.

**Lisensi aset (wajib).** Jangan commit file audio dan jangan memakai aset
yang lisensinya tidak jelas. Catat judul, sumber/URL, pencipta, dan lisensi
tiap aset di `laporan.md` (bagian kredit). Repo ini tidak mengunduh aset.

### 9.9 Cek & render

```bash
npx hyperframes lint .          # validasi HTML
npx hyperframes preview         # buka studio di browser, lihat langsung
npx hyperframes render -o ../06-output/film-silent.mp4
```

### 9.10 Benchmark

Diukur di server tanpa GPU (screenshot capture mode):

| Durasi | Frame | Waktu render |
|---|---|---|
| 2 detik | 60 | 7,8 detik |
| 6 detik | 180 | 13,7 detik |

**≈ 65–130 ms/frame.** Film 40 detik (1.200 frame) ≈ **1,5–2,5 menit**.
Di laptop dengan GPU, capture bisa lebih cepat lagi.

---

## 10. Mux audio & finalisasi (run.py tahap 8)

HyperFrames merender video **tanpa audio** ke `06-output/film-silent.mp4`.
Tahap 8 menambahkan narasi dan menghasilkan `06-output/film-final.mp4`.
File senyap itu dihapus setelah mux berhasil, jadi yang tersisa di
`06-output/` hanya video bersuara. **Yang diposting: `film-final.mp4`.**

### Output final (kontrak)

Satu produksi dianggap selesai kalau file ini ada dan sudah diperiksa manusia:

| File | Isi | Status |
|---|---|---|
| `06-output/<slug>-v<N>.mp4` | video final + narasi, 1080×1920, 30 fps | ada (P2-1) |
| `06-output/<slug>-v<N>-phone.mp4` | 720×1280, CRF 23, AAC 128k, faststart | ada (P2-1) |
| `06-output/film-final.mp4` | nama lama, hardlink dari versi utama | ada (kompatibilitas) |
| `06-output/cover.jpg` | cover vertikal 1080×1920 | ada |
| `06-output/caption.txt` | caption + hashtag siap posting | ada |
| `laporan.md` | hasil, angka terukur, gate, deviasi, pelajaran | ada (diisi, disetujui manusia) |
| `06-output/waktu.json` | waktu per tahap dari `run.py` | ada (P0-3) |

Jangan mengklaim produksi selesai kalau `laporan.md` belum diisi atau
`waktu.json` belum ada. Lihat format laporan di
`template/laporan.md.example` dan catatan versi di `riwayat.md`.

### Output ber-versi & riwayat (P2-1)

Selain `film-final.mp4`, finalisasi menulis `<slug>-v<N>.mp4` sebagai
hardlink dari file yang sama — tidak ada re-encode, jadi kualitasnya identik.
Versi yang sama juga menghasilkan `<slug>-v<N>-phone.mp4`: 720×1280, H.264
CRF 23, AAC 128k, `+faststart`, fps dan durasi sama dengan master, untuk
diunggah langsung dari HP. `<slug>-v<N>-nomusic.mp4` hanya dibuat kalau ada
**music bed** di `05-overlay/musik.json` (P2-3); isinya narasi + SFX tanpa
musik, dengan loudness diukur ulang sendiri. Kalau `musik.json` tidak ada
(tanpa musik) atau hanya berisi SFX, file itu tidak dibuat dan itu bukan
kegagalan. Baris `riwayat.md` mencatat `music: ya` / `music: tidak`.

Nomor versi ditentukan saat finalisasi:

- `VERSION=N` di `job.env` (atau environment, mis.
  `VERSION=2 bash ../../scripts/06_finalize.sh`) mematok versi. Finalisasi
  ulang menimpa output versi itu dan memperbarui baris riwayat yang sama
  (idempoten) — dipakai saat memperbaiki cover/caption tanpa potongan baru.
- Tanpa `VERSION`, versi naik otomatis: versi terakhir di `riwayat.md` + 1,
  mulai 1. Setiap finalisasi dianggap potongan baru dan file versi lama tidak
  disentuh.
- `RIWAYAT_CATATAN="ganti caption"` mengisi kolom **Perubahan** (default:
  `finalisasi`).

`riwayat.md` ada di root produksi dan **di-commit**. Satu baris per versi:
tanggal lokal, durasi terukur, jumlah kata `words.json`, perubahan, skor juri
dari `06-output/juri/juri-v*.json` terbaru (mis. `juri-v1.json` di produksi
RGB; kosong kalau belum dinilai),
daftar output, dan catatan loudness/phone. Formatnya ada di
`template/riwayat.md.example`. `python run.py --list` menampilkan versi
terakhir dan output yang tersedia untuk tiap produksi.

File video, cover, dan caption tetap di-ignore; jangan commit output render.

Kalau mau mux manual:

```bash
ffmpeg -i 06-output/film-silent.mp4 \
       -i 04-audio/narasi-rapi.wav \
       -c:v copy -c:a aac -b:a 192k \
       -shortest \
       06-output/film-final.mp4
```

Contoh di atas hanya mux cepat. Produksi memakai `06_finalize.sh`, yang
menjalankan loudnorm dua pass + limiter, menulis cover, caption, versi, dan
riwayat. Jangan memakai contoh ini sebagai pengganti QA loudness.

### Cover

`06_finalize.sh` membuat cover generik dari frame 1,5 dtk, lalu memanggil
`production/<slug>/07_cover.sh` kalau file itu ada. Kalau script custom gagal,
cover generik tetap dipakai. Jangan menjalankan `ffmpeg` manual setelah
finalisasi untuk menimpa `cover.jpg`; itu bisa menghapus cover yang sudah
disetujui.

Cover Kita Bedah punya pola konsisten: **teks kuning tebal + outline hitam**,
pertanyaan besar di tengah atas, badge kecil (harga/angka) di kanan bawah.

### Caption & hashtag

```
Meteran token nggak pakai internet, tapi tahu kamu udah bayar 🔌
Rahasia: 20 angka itu pesan terkunci yang cuma bisa dibuka meteran kamu.

Mau dibedah apa lagi? 👇

#tokenlistrik #pln #listrikprabayar #kitabedah #fyp
```

Pola: **pertanyaan/pernyataan mengejutkan → satu kalimat penjelasan →
CTA pertanyaan → hashtag**.

---

## 11. QA & gate

AI menyiapkan bahan dan pengukuran; manusia yang menyetujui. Aturan peran,
hard fail, dan urutan gate lengkap ada di [`AGENTS.md`](AGENTS.md).

| Gate | Kapan | Yang dicek manusia | Alat | Fase |
|---|---|---|---|---|
| **0** | Sebelum tahap 2 | Naskah 115–135 kata, fakta/angka, label, caption, ejaan, tanpa CTA | `scripts/cek_naskah.py`; checklist `TITIK_PERIKSA.md` | P0-4 / P0-2 |
| **1** | Setelah tahap 2 | Dengar narasi di HP: pace, ejaan, jeda; `words.json` vs naskah | telinga manusia | ada |
| **2** | Setelah tahap 3 | `preview.png` + 3–5 still: komposisi, kamera, bagian terpotong, safe area | `qa_scene.py`, `preview_cues.py`, `preview_frames.py` | ada (P1-6) |
| **3** | Setelah tahap 6 | Label muncul saat kata anchor, caption tidak overlap, tes render 3 detik | `npx hyperframes preview` / `lint` | ada |
| **4** | Setelah tahap 8 | Tonton 2×: hook, tempo, loop, angka, cover; cek loudness/format | `qa_final.py`, `ebur128` | P0-6 |

`run.py` berhenti di gate kalau dijalankan di TTY. Defaultnya `2,3,6,8`:

```bash
python run.py <slug>                    # TTY: berhenti di Gate 2,3,6,8
python run.py <slug> --pause 2,3,6,8    # eksplisit
python run.py <slug> --pause all        # semua gate
python run.py <slug> --yes              # lewati semua gate (CI/otomatis)
```

Checklist tiap gate ada di `production/<slug>/TITIK_PERIKSA.md`. Di non-TTY,
`--pause` eksplisit ditolak; pakai `--yes`. Meski `--yes`, AI tetap harus
meminta persetujuan manusia di Gate 1 dan Gate 4 — `--yes` hanya mematikan
titik berhenti, bukan kewajiban manusia.

Alat QA dan penandanya:

- `cek_naskah.py` (**P0-4**) — lint naskah/fakta sebelum TTS.
- `qa_final.py` (**P0-6**) — format, loudness, contact sheet, sinkron.
- `qa_scene.py` (**P1-6**) — cek kamera, HUD/anak kamera, dan flash sebelum
  render mahal; lihat 11.1.
- `preview_cues.py` (**P1-6**) — preview ladder murah (still cue, contact
  sheet, motion strip, colour check); lihat 11.2.
- `cek_label.py` + `labels.json` (**P1-5**) — label on-screen dan kata anchor.
- `qa_frames.py` (**P1-7**) — memindai frame gelap/rusak sebelum encode;
  `run.py` membacanya sebagai gate sebelum tahap 5.
- `waktu.json` (**P0-3**) — waktu mesin per tahap, ditulis `run.py`.
- `bash tests/selftest.sh` (**P1-8**) — pipeline 2 detik end-to-end.
- `bash scripts/cek_rahasia.sh` (**P2-6**) — scan API key/token di repo.

Jangan menulis "gate lulus otomatis" kalau script pemeriksanya belum ada.
Sebut "belum tersedia; diperiksa manusia".

### 11.1 Scene QA sebelum render (`qa_scene.py`)

Scene produksi punya enam mode. Argumen setelah `--` milik script, bukan
Blender:

```bash
blender -b --python production/<slug>/02-blender/scene.py            # build (default)
blender -b --python production/<slug>/02-blender/scene.py -- none    # bangun, tanpa render
blender -b --python production/<slug>/02-blender/scene.py -- blend   # simpan .blend saja
blender -b --python production/<slug>/02-blender/scene.py -- still --time 12.5
blender -b --python production/<slug>/02-blender/scene.py -- list --frames 1,20,40
blender -b --python production/<slug>/02-blender/scene.py -- anim --range 1-300 --out-dir /tmp/plate
```

`--dump /tmp/scene.json` menulis introspeksi scene (objek, material, keyframe,
jalur kamera per frame, visibilitas, scale). Itu yang dibaca QA, jadi
`qa_scene.py` tidak perlu mengimpor `bpy`.

```bash
.venv/bin/python scripts/qa_scene.py --production production/<slug>
.venv/bin/python scripts/qa_scene.py --production production/<slug> --strict
.venv/bin/python scripts/qa_scene.py --production production/<slug> --json
```

Yang diperiksa:

| Bagian | Ukuran | Fail |
|---|---|---|
| Kamera | step terbesar per frame; lompatan single-frame >4× tetangga (step atau posisi satu frame yang menyimpang) | ya, kritis |
| HUD/anak kamera | rentang visibilitas; `COMES BACK`, `STAYS TO END` | `COMES BACK` kritis; `STAYS TO END` warning |
| Flash | scale yang memuncak 1–2 frame, detik peak | flash tanpa entri `scene["flash_peaks_json"]` kritis |

Output: `06-output/qa/qa-scene.json` (plus `scene-dump.json` yang ignored).
Exit `0` lulus, `1` defect kritis (atau warning bila `--strict`), `2` Blender
gagal/tidak ada. Kalau Blender tidak tersedia, jangan mengaku lulus: tulis
"belum diperiksa".

Untuk menguji logika analisis tanpa render, pakai dump yang sudah ada:

```bash
python scripts/qa_scene.py --production production/<slug> \
  --from-dump production/<slug>/06-output/qa/scene-dump.json
```

**Registri flash.** Flash yang disengaja harus dicatat di scene supaya tidak
dianggap defect:

```python
scene["flash_peaks_json"] = '[{"object": "lampu_flash", "frame": 501}]'
```

Contoh produksi RGB (27 Nov 2026): 84 objek, 63 mesh, 16 material, 7 kamera,
321 keyframe; step kamera terbesar 0,001624 (cam_wide frame 1688); 0 lompatan;
0 HUD; 0 flash; verdict PASS. Itu angka nyata dari scene saat ini, bukan
estimasi.

### 11.2 Preview ladder murah (`preview_cues.py`)

```bash
.venv/bin/python scripts/preview_cues.py --production production/<slug>
.venv/bin/python scripts/preview_cues.py --production production/<slug> --max-stills 8
```

Output ke `06-output/qa/preview/`:

- `contact-sheet.jpg` — still 270×480, 4 samples di hook, tiap section
  (awal kalimat), finale, dan loop.
- `motion-strip-01.jpg` … — 5–7 frame di sekitar event entry/exit/part swap
  dari laporan `qa_scene.py`.
- `flash/` — peak frame full-res untuk setiap flash yang dilaporkan.
- `preview-cues.json` — daftar frame, file, dan colour check.
- `raw/f_XXXX.png` — still mentah.

Colour check mengambil grid 3×4 per still (≥12 sample) dan mencetak mean RGB,
mean saturation, serta rentang luminance. Angka itu untuk deteksi regresi
warna, **bukan** penilaian komposisi. Manusia tetap yang melihat contact
sheet dan memutuskan Gate 2.

`--max-stills 0` dan `--max-flash 0` (default) merender **semua** cue/flash;
nilai positif adalah pagar opsional kalau preview terlalu mahal.
`--max-motion-strips` tetap membatasi motion strip. Script tidak pernah
merender film penuh.


## 12. AI juri (quality gate)

Sebelum posting, minta LLM menilai. Untuk keputusan tayang final, pakai
**[`prompts/AI_JURI.md`](prompts/AI_JURI.md) Versi 4** — rubrik **6 konten +
5 teknis (6+5)**. Versi 1–3 di file itu hanya untuk cek cepat dan pembanding,
bukan angka final di laporan.

Ringkasan Versi 4:

| Konten (6) | Teknis (5) |
|---|---|
| `hook`, `satu_pertanyaan`, `narator`, `kepadatan`, `gambar_mengikuti_kata`, `keterkaitan` | `tempo`, `kejelasan`, `akurasi`, `loop`, `visual` |

Ambang putusan:

- **TAYANG** — rata-rata konten ≥8, semua dimensi konten ≥6, dan rata-rata
  teknis ≥7,5.
- **PERBAIKI** — rata-rata konten 7 sampai <8, atau ada dimensi konten 5
  sampai <6, atau konten memenuhi syarat TAYANG tetapi teknis <7,5.
- **TOLAK** — rata-rata konten <7 atau ada dimensi konten <5.
- **Tie-break** — kalau dua aturan bertemu, ambil yang lebih ketat:
  **TOLAK > PERBAIKI > TAYANG**.

Simpan jawaban LLM di `06-output/juri/juri-v<N>.json` (`N` = urutan
penilaian, bukan versi rubrik) dan ringkas tabel 6+5 + putusan di
`laporan.md`. Jangan menimpa hasil putaran sebelumnya.

**Cek cepat legacy (bukan penilaian final).** Rubrik 5 dimensi lama — hook,
tempo, kejelasan, akurasi, loop — setara Versi 1 dan hanya untuk indikator
kasar sebelum render. Ambang lamanya (rata-rata di bawah 7) bukan syarat
tayang dan tidak boleh dipakai sebagai skor final di laporan.

---

## 13. Otomasi penuh (opsional)

`run.py` adalah orkestrator yang dipakai repo ini. Urutannya:

1. TTS + alignment (`04_tts_align.py`)
2. Scene Blender — durasi otomatis dari `words.json`
3. Render plat (`02_render_plate.sh`)
4. Encode plat (`03_encode_plate.sh`)
5. Build overlay (`production/<slug>/05-overlay/build.py`; `scripts/05_build_overlay.py` hanya fallback lama)
6. Render HyperFrames
7. Mux audio + cover + caption (`06_finalize.sh`)

Contoh:

```bash
python run.py --new "judul video baru"          # buat produksi dari template
python run.py --list                            # lihat daftar produksi
python run.py <slug>                            # dari naskah sampai final
python run.py <slug> --from 5                   # encode → overlay → final
python run.py <slug> --only 6                   # cuma build overlay
python run.py <slug> --skip-tts                 # narasi sudah ada
python run.py <slug> --tts-engine openrouter \
  --openrouter-model heygen/heygen-voice-1-turbo
```

Kalau hanya ada satu produksi, `<slug>` boleh dihilangkan. `run.py` otomatis
pindah ke `.venv/bin/python` kalau dependensi belum ada di Python yang sedang
dipakai.

Untuk otomasi terjadwal, bungkus dengan cron atau systemd timer. Tapi **selalu
ada titik persetujuan manusia** sebelum posting — itu prinsip yang bahkan
Kita Bedah pegang.

---

## 14. Troubleshooting

### Blender

| Masalah | Penyebab | Solusi |
|---|---|---|
| Boolean memotong terlalu banyak | Cutter salah posisi/ukuran | Render 1 frame dulu; kecilkan cutter |
| Warnanya pudar | `view_transform` = AgX/Filmic | Set ke `'Standard'` |
| `enum "BLENDER_EEVEE_NEXT" not found` | Blender 5.x mengganti nama engine | Skrip ini sudah fallback ke `BLENDER_EEVEE` |
| Render sangat lambat | GPU belum aktif | Preferences → System → CUDA/OptiX |
| "Out of memory" VRAM | Samples/resolusi terlalu tinggi | Turunkan `taa_render_samples` ke 8, atau resolusi 720×1280 |
| Bayangan hilang | `film_transparent = True` | Pakai shadow catcher, atau latar solid |
| Denoising noise | Samples kurang | Naikkan ke 32 (2× waktu) |

### HyperFrames

| Masalah | Penyebab | Solusi |
|---|---|---|
| Render hitam total | Timeline tidak di-`seek(0)` | Tambah `tl.seek(0)` di akhir script |
| Animasi tidak jalan | Lupa `paused: true` | Timeline harus `paused` |
| Elemen tidak muncul | `data-start`/`data-duration` salah | Cek `npx hyperframes lint .` |
| Video background tidak tampil | Path salah | Path relatif ke `index.html` |
| "BeginFrame did not run" | Mode screenshot fallback | Normal di Linux headless; tidak fatal |
| Render lambat | `--workers 1` | Naikkan worker kalau RAM cukup |

### Audio

| Masalah | Solusi |
|---|---|
| TTS salah baca | Buat `ejaan.json`, ganti di teks input |
| `metadata_errors` TypeError saat alignment | PyAV 19 tidak kompatibel dengan faster-whisper 1.2.1 — `pip install 'av<19'` |
| Timestamp meleset | Pastikan pakai audio **setelah** pemotongan jeda |
| Audio terlalu pelan/keras | Periksa `06-output/qa/loudness.txt`; target −16 LUFS / TP ≤ −1,5 dBTP diatur `06_finalize.sh` |
| Musik tidak ada di film | Pastikan `05-overlay/musik.json` ada dan asetnya berlisensi; tanpa file itu finalisasi sengaja narasi saja |
| Suara robot | Ganti ke `id-ID-Wavenet-A` atau Piper dengan model lebih besar |
| Video tidak ada suara | Pastikan membuka `06-output/film-final.mp4`, bukan `film-silent.mp4` (render HyperFrames memang senyap) |
| `film-silent.mp4` hilang setelah finalisasi | Normal — tahap 8 menghapusnya supaya tidak tertukar dengan hasil final |

---

## 15. Ringkasan biaya & waktu

### Biaya

| Item | Biaya |
|---|---|
| Blender | gratis |
| HyperFrames | gratis (Apache-2.0) |
| FFmpeg | gratis |
| faster-whisper | gratis |
| TTS Edge | gratis |
| TTS Google Cloud | ~$16 per 1 juta karakter (film 60 detik ≈ 800–900 karakter ≈ $0,01–0,02) |
| LLM (Claude/GPT/DeepSeek) | ~$0,05–0,20 per film |

**Total per film: mendekati nol** kalau pakai Edge TTS + LLM murah.

Bandingkan panduan Kita Bedah: Rp200.000 sekali bayar, tapi tetap butuh
langganan AI (~$20/bulan) + Google Cloud.

### Waktu (GTX 1050 Ti 4 GB, film 60 detik)

Angka pipeline di bawah untuk 1.804 frame, 1080×1920, 30 fps, EEVEE 16
samples. **Estimasi desain, bukan hasil uji baru**; hanya render plat yang
punya pengukuran (laporan produksi RGB). Hardware lain bisa jauh berbeda.

| Tahap | Waktu |
|---|---|
| Riset & naskah (LLM + manusia) | 10–20 menit |
| TTS + alignment | 3–5 menit |
| Scene Blender (kode scene sudah ada) | 2–10 menit |
| Render plat (1.804 frame) | 60–90 menit |
| Encode plat | ~1 menit |
| Build overlay | <10 detik |
| Render HyperFrames | 2–4 menit |
| Finalisasi (mux + cover) | <1 menit |
| **Total pipeline 60 dtk** | **≈ 80–130 menit** |

Kerja kreatif di luar pipeline (menulis scene baru, merancang overlay,
iterasi naskah) bisa menambah beberapa jam untuk film pertama. Jangan
menyamakan "pipeline jalan" dengan "film siap tayang".

---

## 16. Yang membedakan hasil bagus dari hasil murahan

Enam hal, urut dari paling berdampak:

1. **Hook 3 detik pertama.** Bukan judul, bukan logo. Bunyi + situasi yang
   pernah dialami penonton.
2. **Satu pertanyaan, dijawab tuntas.** Buang semua cerita sampingan.
3. **Gambar mengikuti kata.** Bagian muncul dan diberi label **tepat saat**
   namanya diucapkan. Narasi tidak menunggu gambar.
4. **Angka asli + sumber.** Ini yang bikin orang percaya dan share.
5. **Kamera tenang.** Satu gerakan pelan, bukan kamera berputar-putar.
   Gerakan berlebihan = terasa amatir.
6. **Konsistensi warna.** Pakai kode warna yang sama di semua film.

Yang **tidak** perlu: transisi keren, efek partikel, motion blur, musik dramatis.
Kita Bedah nyaris tidak pakai itu semua.

---

## 17. Mulai dari mana (urutan konkret)

**Hari 1:**
1. Install Blender 4.5 LTS + aktifkan CUDA/OptiX
2. Jalankan scene produksi dari folder produksi:
   `blender -b --python 02-blender/scene.py -- still --time 1.0`, lalu render 1 frame.
   `scripts/01_scene_template.py` hanya fallback lama untuk produksi yang
   belum punya `02-blender/scene.py`.
3. Ukur waktu render 10 frame → hitung proyeksi

**Hari 2:**
1. Install Node 22+, `npm i -g hyperframes`
2. Scaffold proyek, render komposisi default
3. Ganti background dengan plat Blender, render lagi

**Hari 3:**
1. Pilih benda paling sederhana di rumahmu (galon, kipas, remote)
2. Bikin versi kasar: primitif, tanpa detail
3. Render plat 10 detik

**Hari 4:**
1. Tulis naskah 115–135 kata
2. Generate TTS + alignment
3. Rakit overlay + caption
4. Render film pertama

Jangan mulai dari benda rumit (motor, AC). Mulai dari yang bentuknya
3–5 primitif saja.

---

*Tutorial ini disusun dari pengujian langsung, bukan dari dokumentasi saja.
Angka benchmark diukur di Intel i3-7100 tanpa GPU; proyeksi GPU ditandai jelas
sebagai proyeksi.*
