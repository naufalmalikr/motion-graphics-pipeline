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
│  TAHAP 1 · RISET & NASKAH                    (LLM, ~10 menit)   │
│  output: fakta.md + naskah.txt (95–130 kata)                    │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  TAHAP 2 · SUARA                       (TTS, ~2 menit)          │
│  output: narasi.wav + narasi-rapi.wav + words.json              │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  TAHAP 3 · MODEL 3D + CUTAWAY         (Blender Python, ~1 jam)  │
│  durasi scene otomatis dari words.json                          │
│  output: 02-blender/scene.blend                                 │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  TAHAP 4 · RENDER PLAT                 (EEVEE + GPU, ~20 menit) │
│  output: 03-plate/f_0001.png … (1080×1920, PNG)                 │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  TAHAP 5 · ENCODE + OVERLAY           (HyperFrames, ~10 menit)  │
│  output: plate.mp4 → caption karaoke, label, counter, SFX       │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  TAHAP 6 · FINAL MP4 + AI JURI                     (~5 menit)   │
│  output: film-final.mp4 (1080×1920) + cover.jpg + caption.txt   │
└─────────────────────────────────────────────────────────────────┘
```

**Catatan urutan:** `run.py` memakai 8 nomor tahap (2 = TTS, 3 = scene,
4 = render, 5 = encode, 6 = overlay, 7 = render HyperFrames, 8 = final).
Audio didahulukan supaya durasi plat mengikuti narasi, bukan sebaliknya.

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
│   │   └── ejaan.json
│   ├── 05-overlay/
│   │   ├── hyperframes.json
│   │   └── assets/vendor/gsap.min.js
│   └── laporan.md.example
│
├── production/
│   └── <judul-video>/
│       ├── 01-riset/
│       │   ├── fakta.md              # daftar fakta + sumber + label
│       │   ├── naskah.txt            # 95–160 kata
│       │   ├── caption.txt           # caption + hashtag
│       │   └── ejaan.json            # opsional, koreksi bacaan TTS
│       ├── 02-blender/               # ignored: preview + scene.blend
│       ├── 03-plate/                 # ignored: frame render
│       ├── 04-audio/
│       │   ├── narasi.wav            # ignored
│       │   ├── narasi-rapi.wav       # ignored
│       │   └── words.json            # committed: timestamp per kata
│       ├── 05-overlay/
│       │   ├── index.html            # committed: komposisi HyperFrames
│       │   ├── assets/
│       │   │   ├── plate.mp4         # ignored: plat hasil encode
│       │   │   ├── vendor/gsap.min.js
│       │   │   └── sfx/*.mp3
│       │   └── hyperframes.json
│       ├── 06-output/                # ignored: film, cover, caption
│       ├── 07_cover.sh               # opsional, khusus video ini
│       ├── laporan.md                # committed
│       └── .gitignore
│
├── scripts/                  # kode pipeline bersama
│   ├── 01_scene_template.py
│   ├── 02_render_plate.sh
│   ├── 03_encode_plate.sh
│   ├── 04_tts_align.py
│   ├── 05_build_overlay.py
│   ├── 06_finalize.sh
│   └── prodpaths.py          # resolver folder produksi
│
├── prompts/
├── tts/openrouter/
├── requirements.txt
└── run.py                    # orkestrator multi-produksi
```

Buat produksi baru dari template:

```bash
python run.py --new "judul video baru"
```

Perintah di atas menyalin `template/` ke `production/<slug>/` dan mengganti
akhiran `.example` menjadi nama file sebenarnya.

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

### 5.2 Struktur naskah (95–130 kata)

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

### 6.5 Script template

Lihat `../../scripts/01_scene_template.py` di repo ini — sudah teruji render.

Jalankan dari folder produksi:

```bash
cd production/<judul>
blender -b --python ../../scripts/01_scene_template.py
```

Durasi scene otomatis mengikuti `04-audio/words.json` dan durasi
`narasi-rapi.wav` (diambil yang paling panjang). Kalau narasi belum dibuat,
script memakai default 8 detik dan memberi peringatan. Override manual:

```bash
blender -b --python ../../scripts/01_scene_template.py -- --duration 12.5
```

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

Film 40 detik @ 30fps = **1.200 frame**:

| Setup | Waktu render |
|---|---|
| i3 tanpa GPU (diukur) | ~3 jam |
| GTX 1650 (proyeksi) | ~8–25 menit |
| RTX 3060 (proyeksi) | ~4–12 menit |

**Ukur sendiri** dengan render 10 frame pertama — lihat "Time:" di log.

**Di laptop ini (GTX 1050 Ti 4 GB, Blender 4.5.16, 1080×1920, 16 samples):**
frame pertama ~46 detik (kompilasi shader), frame berikutnya ~2 detik.
Durasi 16,49 detik = 495 frame (kata terakhir + padding 0,4 detik, atau
durasi audio + 0,05 detik — diambil yang paling panjang).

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

```python
# scripts/05_build_overlay.py
import json

words = json.load(open("04-audio/words.json"))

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

### 9.6 SFX & musik

```html
<audio src="assets/sfx/whoosh.mp3"
       data-start="3.1" data-duration="0.6" data-track-index="5"></audio>
```

HyperFrames mengukur audio dan mencampurnya otomatis. Untuk normalisasi loudness:

```bash
npx hyperframes normalize-audio \
  --reference assets/musik.mp3 \
  --target assets/narasi.wav --write
```

### 9.7 Cek & render

```bash
npx hyperframes lint .          # validasi HTML
npx hyperframes preview         # buka studio di browser, lihat langsung
npx hyperframes render -o ../06-output/film-silent.mp4
```

### 9.8 Benchmark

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

Kalau mau mux manual:

```bash
ffmpeg -i 06-output/film-silent.mp4 \
       -i 04-audio/narasi-rapi.wav \
       -c:v copy -c:a aac -b:a 192k \
       -shortest \
       06-output/film-final.mp4
```

### Cover

Ambil frame terbaik, atau bikin terpisah:

```bash
ffmpeg -i 06-output/film-final.mp4 -ss 00:00:01.5 -frames:v 1 -q:v 2 06-output/cover.jpg
```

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

## 11. AI juri (quality gate)

Sebelum posting, minta LLM menilai. Ini yang dipakai Kita Bedah
("AI juri ngasih nilai, kamu bandingin dua versi").

Prompt:

```
Kamu juri video pendek. Tonton transkrip + metadata ini dan beri nilai 1-10
untuk tiap dimensi. Balas HANYA JSON.

Dimensi:
- hook: 3 detik pertama bikin berhenti scroll?
- tempo: ada detik yang membosankan?
- kejelasan: tiap istilah dijelaskan?
- akurasi: angka punya sumber?
- loop: akhir nyambung ke awal?

Data:
[naskah + timestamp + durasi]
```

Threshold: kalau rata-rata < 7, perbaiki sebelum posting.

---

## 12. Otomasi penuh (opsional)

`run.py` adalah orkestrator yang dipakai repo ini. Urutannya:

1. TTS + alignment (`04_tts_align.py`)
2. Scene Blender — durasi otomatis dari `words.json`
3. Render plat (`02_render_plate.sh`)
4. Encode plat (`03_encode_plate.sh`)
5. Build overlay (`05_build_overlay.py`)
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

## 13. Troubleshooting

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
| Audio terlalu pelan/keras | `npx hyperframes normalize-audio` |
| Suara robot | Ganti ke `id-ID-Wavenet-A` atau Piper dengan model lebih besar |
| Video tidak ada suara | Pastikan membuka `06-output/film-final.mp4`, bukan `film-silent.mp4` (render HyperFrames memang senyap) |
| `film-silent.mp4` hilang setelah finalisasi | Normal — tahap 8 menghapusnya supaya tidak tertukar dengan hasil final |

---

## 14. Ringkasan biaya & waktu

### Biaya

| Item | Biaya |
|---|---|
| Blender | gratis |
| HyperFrames | gratis (Apache-2.0) |
| FFmpeg | gratis |
| faster-whisper | gratis |
| TTS Edge | gratis |
| TTS Google Cloud | ~$16 per 1 juta karakter (film 40 detik ≈ 600 karakter ≈ $0,01) |
| LLM (Claude/GPT/DeepSeek) | ~$0,05–0,20 per film |

**Total per film: mendekati nol** kalau pakai Edge TTS + LLM murah.

Bandingkan panduan Kita Bedah: Rp200.000 sekali bayar, tapi tetap butuh
langganan AI (~$20/bulan) + Google Cloud.

### Waktu (dengan GTX 1650)

| Tahap | Waktu |
|---|---|
| Riset & naskah | 10–20 menit |
| Model 3D (pertama kali) | 1–2 jam |
| Model 3D (benda mirip) | 20–40 menit |
| Render plat | 8–25 menit |
| TTS + alignment | 3–5 menit |
| Overlay | 10–20 menit |
| Render final | 2–3 menit |
| **Total film pertama** | **~3 jam** |
| **Total film berikutnya** | **~45 menit** |

---

## 15. Yang membedakan hasil bagus dari hasil murahan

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

## 16. Mulai dari mana (urutan konkret)

**Hari 1:**
1. Install Blender 4.5 LTS + aktifkan CUDA/OptiX
2. Jalankan `../../scripts/01_scene_template.py` dari folder produksi, render 1 frame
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
1. Tulis naskah 100 kata
2. Generate TTS + alignment
3. Rakit overlay + caption
4. Render film pertama

Jangan mulai dari benda rumit (motor, AC). Mulai dari yang bentuknya
3–5 primitif saja.

---

*Tutorial ini disusun dari pengujian langsung, bukan dari dokumentasi saja.
Angka benchmark diukur di Intel i3-7100 tanpa GPU; proyeksi GPU ditandai jelas
sebagai proyeksi.*
