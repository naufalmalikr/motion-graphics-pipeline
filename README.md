# Pipeline Video Explainer 3D

Pipeline explainer vertikal **1080×1920, 30 fps, Bahasa Indonesia**. Gambar dirender lokal dari kode scene Blender, narasi dari TTS, overlay dari HyperFrames, finalisasi dengan ffmpeg. Tanpa video generator, render cloud, atau auto-post.

```mermaid
flowchart TD
  S1["1 · Riset & naskah<br/>naskah · fakta · caption · ejaan · labels"] --> A["storyboard.md<br/>rencana beat — bagian tahap 1"]
  S1 --> G0{"Gate 0<br/>cek_naskah · cek_adegan"}
  A --> G0
  G0 --> S2["2 · TTS + alignment"]
  S2 --> G1{"Gate 1 · wajib"}
  G1 --> S3["3 · Scene Blender"]
  G1 --> S6["6 · Build overlay"]
  G1 --> S8["8 · Mux + cover + caption"]
  A -->|acuan menulis scene.py| S3
  S3 --> G2{"Gate 2"}
  G2 --> S4["4 · Render plat"]
  S4 --> S5["5 · Encode plat"]
  S5 --> S6
  S6 --> G3{"Gate 3"}
  G3 --> S7["7 · Render HyperFrames"]
  S7 --> S8
  S8 --> G4{"Gate 4 · wajib"}
```

Gate adalah titik persetujuan manusia; tanda **wajib** berarti AI tidak boleh melewatinya. `storyboard.md` disetujui di Gate 0 dan jadi acuan menulis `scene.py` di tahap 3 (tidak dibaca otomatis oleh renderer); seam loop diukur alat (`qa_scene.py`, `check_loop.py`) dan rasanya dinilai manusia di Gate 2 (still) dan Gate 4 (film).

Scene merender **N+1 frame**: frame `1..N` masuk video, frame `N+1` adalah guard yang harus identik dengan frame 1 dan tidak diencode. Tidak ada still frame pengganti; langkah N→1 adalah langkah gerak normal.

Satu video = satu folder `production/<slug>/`. Produksi baru dibuat dari `template/`.

## Mulai

Prasyarat: Blender 4.5 LTS (5.3 juga didukung), Python 3.11+, Node 22+, FFmpeg 6+, GPU 4 GB. Render memakai EEVEE, satu proses.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

.venv/bin/python run.py --new "judul video"
# isi production/<slug>/01-research/narration.txt, facts.md, caption.txt, spelling.json
.venv/bin/python run.py <slug>
```

`run.py` berhenti setelah tahap 2, 3, 6, dan 8 saat berjalan di TTY. `--yes` melewati titik berhenti; Gate 1 dan Gate 4 tetap wajib disetujui manusia.

## Perintah

| Tujuan | Perintah |
|---|---|
| Buat produksi | `.venv/bin/python run.py --new "judul"` |
| Jalankan semua tahap | `.venv/bin/python run.py <slug>` |
| Mulai dari tahap N | `... <slug> --from N` |
| Hanya satu tahap | `... <slug> --only N` |
| Pilih produksi | `... --production <slug>` |
| Daftar produksi | `... --list` |
| Narasi sudah ada | `... <slug> --skip-tts` |
| Render sebagian | `... <slug> --only 4 --range 100-200` |
| Unduh model 3D | `python scripts/model_kit.py -p production/<slug> siapkan` |
| Cek kata brand | `python scripts/check_brand.py -p production/<slug>` |
| Cek rencana adegan | `python scripts/check_storyboard.py -p production/<slug> --strict` |
| Cek seam plat | `python scripts/check_loop.py -p production/<slug>` |
| Uji pipeline 2 detik | `bash tests/selftest.sh` |

`...` = `.venv/bin/python run.py`. Tahap 1 manual. `--from 1` diperlakukan sama dengan `--from 2`.

## Kontrak produksi

| Aturan | Nilai |
|---|---|
| Durasi final | 58–62 dtk; **>65 dtk gagal** |
| Naskah | 150–158 kata; **>165 kata gagal** |
| Format | 1080×1920, 30 fps, H.264, audio AAC 48 kHz |
| Loudness | −16 LUFS ±1; true peak ≤ −1,5 dBTP |
| Caption | karaoke, maks 6 kata / 34 karakter per blok |
| Angka di layar | semua ada di `facts.md` dengan label RESMI / MEDIA / DIMODELKAN |
| Rencana adegan | `01-research/storyboard.md`; tiap beat detail (benda, gerak, ilustrasi, kamera, sekitar); objek hook muncul lagi di beat terakhir; beat terakhir menyebut pose kembali ke frame pertama; dicek `check_storyboard.py --strict` |
| Loop | scene render N+1 frame; frame N+1 = guard, identik frame 1, tidak diencode; `plate.mp4` tepat N frame |
| Model 3D | benda utama dari aset CC0/CC BY/Public Domain; kredit di caption |
| Kata brand | "bedah" dan turunannya dilarang di naskah, caption, label, cover |
| CTA | tanpa follow/like/subscribe di naskah dan film |

## Model 3D open source

Benda utama (produk, alat, komponen) diambil dari model open source, bukan
digambar ulang dari primitif. Primitif tetap dipakai untuk lantai, meja,
bidang, teks 3D, dan elemen grafis yang memang bukan benda nyata.

Metadata model ada di `01-research/models.json`; file model diunduh ke
`02-blender/assets/models/<id>/` (tidak di-commit). Format yang didukung:
GLB/glTF (diutamakan), OBJ, FBX, STL, USD/USDZ.

```bash
# Tambah aset Poly Haven (CC0) lalu unduh
python scripts/model_kit.py -p production/<slug> \
  tambah-polyhaven vintage_electric_kettle --id kettle
python scripts/model_kit.py -p production/<slug> siapkan

# Validasi manifest / lihat daftar / tulis kredit ke caption
python scripts/model_kit.py -p production/<slug> validasi
python scripts/model_kit.py -p production/<slug> daftar
python scripts/model_kit.py -p production/<slug> kredit \
  --caption production/<slug>/06-output/caption.txt
```

Di scene:

```python
ref = kit.model("kettle", location=(0, 0, 0), size=2.0)
kit.visibilitas(ref.semua, [(0.0, 12.0)], ktx.frame_end, ktx.durasi)
```

Lisensi yang diterima: **CC0 1.0**, **CC BY 4.0/3.0/2.5**, dan **Public
Domain**. NC/ND/SA ditolak karena kanal bisa dimonetisasi dan model diubah
(skala, material, potongan). Sumber yang lazim: Poly Haven (CC0), ambientCG
(CC0), Kenney (CC0), Quaternius (CC0), Poly Pizza (CC0/CC BY), Smithsonian
Open Access (CC0), NASA 3D Resources (public domain), Google Scanned Objects
(CC BY 4.0). Tetap cek lisensi di halaman aset sebelum memakai.

Finalisasi otomatis menambahkan blok **Kredit model 3D** ke
`06-output/caption.txt` sebelum hashtag. CC0 tidak mewajibkan atribusi, tetapi
pipeline tetap mencantumkannya; CC BY wajib menyebut penulis, lisensi, sumber,
dan perubahan. Kalau metadata tidak lengkap atau lisensinya tidak diizinkan,
`model_kit.py` berhenti dan finalisasi tidak jalan.

Semua produksi memakai `BRAND_GUARD=1` di `job.env`: kata **bedah** dan
turunannya ditolak di naskah, caption, label, cover, dan teks 3D.

## Audio

Default produksi: **tanpa musik, dengan SFX** (`SFX_DEFAULT=1`). Kalau
`05-overlay/music.json` belum ada, `06_finalize.sh` memanggil
`scripts/sfx_default.py` untuk menulis tick halus di setiap label dan thump
rendah di kalimat terakhir. Edit `music.json` untuk mengganti cue. Set
`SFX_DEFAULT=0` untuk mencegah cue default dibuat; hapus `music.json` kalau
ingin narasi saja. Aset audio tidak di-commit; kit lokal dan provenance-nya
ada di `template/05-overlay/assets/sfx/README.md`.

## Struktur

| Path | Isi |
|---|---|
| `README.md`, `AGENTS.md`, `TUTORIAL.md` | overview, runbook AI, langkah teknis |
| `run.py` | orkestrator 8 tahap |
| `template/` | kerangka produksi baru |
| `production/<slug>/` | naskah, scene, overlay, output satu film |
| `scripts/` | mesin pipeline bersama |
| `prompts/` | `NASKAH.md`, `GAYA_NASKAH.md`, `AI_JURI.md` |
| `docs/` | `RUNBOOK.md`, `MODEL3D.md`, template catatan produksi |
| `tests/` | unit test + selftest |

## Yang di-commit

| Masuk git | Tidak masuk git |
|---|---|
| `01-research/` (naskah, fakta, adegan, caption, ejaan, labels, `models.json`) | `02-blender/` (`scene.blend`, `preview.png`, `assets/models/`) |
| `02-blender/scene.py`, `05-overlay/build.py` | `03-plate/` (frame + `manifest.json`) |
| `04-audio/words.json`, `script.json` | `04-audio/narration*.wav` |
| `05-overlay/index.html`, `hyperframes.json` | `05-overlay/assets/plate.mp4`, aset musik/SFX |
| `job.env`, `CHECKPOINTS.md`, `report.md`, `history.md`, `07_cover.sh` | `06-output/` (film, cover, caption, `timing.json`, `qa/`) |

`06-output/judge/*.json` adalah pengecualian: hasil penilaian ikut di-commit.

## TTS

Default `--tts-engine edge` (gratis, butuh internet). OpenRouter/HeyGen butuh key di `tts/openrouter/api-key` atau `OPENROUTER_API_KEY`; pakai `--tts-engine openrouter`. Pilihan lain: `google`, `piper`.

## Dokumentasi agen

Aturan operasi: `AGENTS.md`. Langkah teknis: `TUTORIAL.md`. Batas angka dan pitfall: `docs/RUNBOOK.md`.

## Lisensi

Kode ditulis ulang dari pengamatan kanal referensi; tidak ada aset mereka yang dipakai. Referensi berlisensi GPL dipakai sebagai pola, bukan disalin. Aset pihak ketiga (model 3D, audio, tekstur) wajib mencantumkan lisensi dan atribusi di caption serta `report.md`.
