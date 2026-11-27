# Pipeline Video "Bedah Produk"

Pipeline explainer vertikal **1080×1920, 30 fps, Bahasa Indonesia**. Gambar dirender lokal dari kode scene Blender, narasi dari TTS, overlay dari HyperFrames, finalisasi dengan ffmpeg. Tanpa video generator, render cloud, atau auto-post.

```mermaid
flowchart TD
  S1["1 · Riset & naskah"] --> G0{"Gate 0"}
  G0 --> S2["2 · TTS + alignment"]
  S2 --> G1{"Gate 1 · wajib"}
  G1 --> S3["3 · Scene Blender"]
  G1 --> S6["6 · Build overlay"]
  G1 --> S8["8 · Mux + cover + caption"]
  S3 --> G2{"Gate 2"}
  G2 --> S4["4 · Render plat"]
  S4 --> S5["5 · Encode plat"]
  S5 --> S6
  S6 --> G3{"Gate 3"}
  G3 --> S7["7 · Render HyperFrames"]
  S7 --> S8
  S8 --> G4{"Gate 4 · wajib"}
```

Gate adalah titik persetujuan manusia; tanda **wajib** berarti AI tidak boleh melewatinya.

Satu video = satu folder `production/<slug>/`. Produksi baru dibuat dari `template/`.

## Mulai

Prasyarat: Blender 4.5 LTS (5.3 juga didukung), Python 3.11+, Node 22+, FFmpeg 6+, GPU 4 GB. Render memakai EEVEE, satu proses.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

.venv/bin/python run.py --new "judul video"
# isi production/<slug>/01-riset/naskah.txt, fakta.md, caption.txt, ejaan.json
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
| Uji pipeline 2 detik | `bash tests/selftest.sh` |

`...` = `.venv/bin/python run.py`. Tahap 1 manual. `--from 1` diperlakukan sama dengan `--from 2`.

## Kontrak produksi

| Aturan | Nilai |
|---|---|
| Durasi final | 58–62 dtk; **>65 dtk gagal** |
| Naskah | 115–135 kata; **>150 kata gagal** |
| Format | 1080×1920, 30 fps, H.264, audio AAC 48 kHz |
| Loudness | −16 LUFS ±1; true peak ≤ −1,5 dBTP |
| Caption | karaoke, maks 6 kata / 34 karakter per blok |
| Angka di layar | semua ada di `fakta.md` dengan label RESMI / MEDIA / DIMODELKAN |
| CTA | tanpa follow/like/subscribe di naskah dan film |

## Struktur

| Path | Isi |
|---|---|
| `README.md`, `AGENTS.md`, `TUTORIAL.md` | overview, runbook AI, langkah teknis |
| `run.py` | orkestrator 8 tahap |
| `template/` | kerangka produksi baru |
| `production/<slug>/` | naskah, scene, overlay, output satu film |
| `scripts/` | mesin pipeline bersama |
| `prompts/` | `NASKAH.md`, `AI_JURI.md` |
| `docs/` | `RUNBOOK.md`, template catatan produksi |
| `tests/` | unit test + selftest |

## Yang di-commit

| Masuk git | Tidak masuk git |
|---|---|
| `01-riset/` (naskah, fakta, caption, ejaan, labels) | `02-blender/` (`scene.blend`, `preview.png`) |
| `02-blender/scene.py`, `05-overlay/build.py` | `03-plate/` (frame + `manifest.json`) |
| `04-audio/words.json`, `script.json` | `04-audio/narasi*.wav` |
| `05-overlay/index.html`, `hyperframes.json` | `05-overlay/assets/plate.mp4`, aset musik/SFX |
| `job.env`, `TITIK_PERIKSA.md`, `laporan.md`, `riwayat.md`, `07_cover.sh` | `06-output/` (film, cover, caption, `waktu.json`, `qa/`) |

`06-output/juri/*.json` adalah pengecualian: hasil penilaian ikut di-commit.

## TTS

Default `--tts-engine edge` (gratis, butuh internet). OpenRouter/HeyGen butuh key di `tts/openrouter/api-key` atau `OPENROUTER_API_KEY`; pakai `--tts-engine openrouter`. Pilihan lain: `google`, `piper`.

## Dokumentasi agen

Aturan operasi: `AGENTS.md`. Langkah teknis: `TUTORIAL.md`. Batas angka dan pitfall: `docs/RUNBOOK.md`.

## Lisensi

Kode ditulis ulang dari pengamatan kanal publik `@KitaBedah`; tidak ada aset mereka yang dipakai. Referensi berlisensi GPL dipakai sebagai pola, bukan disalin. Aset pihak ketiga wajib mencantumkan atribusi di `laporan.md`.
