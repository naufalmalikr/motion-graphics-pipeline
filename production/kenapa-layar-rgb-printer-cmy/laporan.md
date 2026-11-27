# Laporan Produksi — "Kenapa layar pakai RGB, printer pakai CMY?"

Status: **siap tayang setelah Gate 4 manusia** — video final, cover, caption,
dan laporan sudah jadi; AI belum mendengar/menonton, jadi tayang menunggu
keputusan manusia.
Format: vertikal 1080×1920, 30 fps, **60,13 detik**, AAC 48 kHz mono,
**−16,2 LUFS** (true peak **−1,9 dBTP**), bahasa Indonesia.
(Setelah perbaikan loudnorm dua pass **P0-7**, 27 Nov 2026. Angka lama
−16,7 LUFS / −0,7 dBTP tidak lagi berlaku untuk file final.)

Semua path di laporan ini relatif terhadap
`production/kenapa-layar-rgb-printer-cmy/`.

## Deliverables

| File | Isi |
|---|---|
| `06-output/kenapa-layar-rgb-printer-cmy-v2.mp4` | video final 60,13 dtk, 20.117.513 byte, 1080×1920, narasi (P2-1) |
| `06-output/kenapa-layar-rgb-printer-cmy-v2-phone.mp4` | 720×1280, CRF 23, AAC 128k, 4.284.414 byte |
| `06-output/film-final.mp4` | hardlink dari v2, nama lama untuk kompatibilitas |
| `06-output/cover.jpg` | cover vertikal 1080×1920, 115.471 byte |
| `06-output/caption.txt` | caption + hashtag siap posting |
| `06-output/waktu.json` | waktu mesin per tahap (`run.py`) |
| `riwayat.md` | riwayat versi v1/v2 + perubahan |
| `01-riset/fakta.md` | fakta + label sumber |
| `01-riset/naskah.txt` | naskah 124 kata |
| `04-audio/words.json` | timestamp per kata (schema bersentence) |

## Naskah (124 kata, 60,0 detik)

> Coba dekatkan mata ke layar. Titiknya cuma merah, hijau, biru. Buka printer:
> tintanya cyan, magenta, kuning, plus hitam. Kok bisa beda? Layar memancarkan
> cahaya. Mata kita punya tiga jenis sel kerucut, reseptor warna. Merah, hijau,
> biru dicampur jadi putih. Warna aditif: makin banyak cahaya, makin terang.
> Tinta menyerap cahaya. Cyan menyerap merah, magenta menyerap hijau, kuning
> menyerap biru. Di kertas, putih itu kosong. Makin banyak tinta, makin gelap.
> Kenapa bukan tinta merah, hijau, biru? Karena campurannya jadi lumpur gelap,
> bukan putih. Tiga tinta itu bercampur jadi hitam keruh. Makanya printer
> menambah hitam, si K. Satu piksel berisi tiga subpiksel. Full HD berarti lebih
> dari enam juta titik cahaya. Jadi layar menambah cahaya, printer mengurangi
> cahaya. Dua cara, satu trik: menipu tiga sel di matamu.

## Struktur & timing

| Detik | Bab | Visual utama |
|---|---|---|
| 0,0–5,1 | Hook layar | makro subpiksel → zoom-out ke monitor, strip RGB, chip R/G/B |
| 5,1–11,5 | Printer | cutaway printer, empat kartrid CMYK, stamp "KOK BEDA?" |
| 11,5–17,1 | Mata | kurva sensitivitas S/M/L (≈420/≈534/≈564 nm) |
| 17,1–23,8 | Aditif | tiga lingkaran cahaya R+G+B → putih, makin terang |
| 23,8–34,6 | Subtraktif | tiga lingkaran tinta C+M+Y → hitam keruh, makin gelap |
| 34,6–46,4 | Kenapa bukan RGB | perbandingan tinta RGB (lumpur) vs CMYK (hitam), lalu K |
| 46,4–52,4 | Subpiksel | makro layar, 1 piksel = 3 subpiksel, counter 6.220.800 |
| 52,4–60,1 | Jawaban | layar + cahaya, printer − cahaya, loop ke makro subpiksel |

## Fakta & sumber

| Klaim di film | Angka | Label | Sumber |
|---|---|---|---|
| Tiga jenis sel kerucut manusia | puncak ≈ 420 / 534 / 564 nm | MEDIA | Roorda & Williams (1999), *Nature* 397:520–522; Kandel et al. (2000) |
| Layar memakai subpiksel R/G/B | 3 per piksel | MEDIA | Wikipedia "Additive color"; IEC 61966-2-1 (sRGB) |
| R+G+B cahaya = putih | — | MEDIA | Wikipedia "Additive color" |
| Tinta menyerap cahaya; C/M/Y menyerap R/G/B | — | MEDIA | Wikipedia "Subtractive color"; Wikipedia "CMYK color model" |
| CMYK + K untuk hitam pekat, teks, hemat tinta | 4 tinta | MEDIA | Wikipedia "CMYK color model"; Kipphan (2001), hlm. 87 |
| Subpiksel layar Full HD | 1920×1080×3 = 6.220.800 | DIMODELKAN | Aritmetika; ditampilkan bersama rumusnya di layar |

Catatan: angka 6.220.800 diberi label **"HITUNGAN · BUKAN SPESIFIKASI PABRIK"**
di layar. Kurva kerucut adalah bentuk yang disederhanakan; yang akurat adalah
posisi puncaknya.

## Perubahan pada pipeline

1. **`scripts/01_scene_template.py`** — scene diganti dari meteran air ke
   monitor + printer. Tiga set kamera (monitor, printer, wide), marker kamera
   mengikuti waktu narasi, dan visibility keyframe supaya objek lain tidak
   masuk frame close-up. Hook memakai zoom-out dari makro subpiksel ke monitor.
2. **`scripts/05_build_overlay.py`** — overlay diperluas: caption karaoke,
   kartu diagram, kurva SVG, counter animasi, finale, dan loop frame terakhir.
   Caption semula dipindah ke bottom 220px (saat itu dianggap area aman;
   lihat bagian "Safe area caption & topbar" di bawah).
3. **`scripts/align_captions.py`** — modul baru untuk menyelaraskan naskah
   tertulis dengan `words.json`, supaya caption menampilkan "cyan", "piksel",
   "sel", dan angka yang benar (Whisper sering menulis "sian", "pixel",
   "cel", atau digit).
4. **`scripts/06_finalize.sh`** — narasi dinormalisasi ke −16 LUFS
   (true peak −1,5 dBTP) saat mux; caption memakai `01-riset/caption.txt`
   kalau ada.
5. **`07_cover.sh`** (khusus produksi ini) — cover: judul kuning + outline
   hitam di atas frame wide shot.
6. **`scripts/04_tts_align.py`** — peringatan jumlah kata disesuaikan untuk
   film 40 dtk maupun 60 dtk.

## Catatan render

- Blender 4.5.16 LTS, EEVEE Next, 1080×1920, 16 samples, 30 fps.
- 1.804 frame plat; ~3 detik/frame di laptop ini. 150 frame pertama
  dirender ulang dengan hook zoom-out makro → monitor.
- HyperFrames 0.9.38, render 1080×1920, 18,0 MB untuk render senyap.
- Hasil final: **60,13 detik, 20,4 MB, 1080×1920, 30 fps**; audio
  AAC 48 kHz mono, **−16,2 LUFS**, true peak **−1,9 dBTP**
  (loudnorm dua pass + limiter, **P0-7**; hasil pass 2 pertama −1,4 dBTP
  lalu retry limiter 0,79 memberi −1,9 dBTP).
- `npx hyperframes lint .`: 0 error, 16 peringatan advisory
  (`nested_structure_needs_subcomposition` dan `timeline_track_too_dense`).
  Peringatan ini soal organisasi komposisi, bukan kesalahan render; render
  sudah diverifikasi.

### QA final (P0-6, 27 Nov 2026)

`python scripts/qa_final.py --production production/kenapa-layar-rgb-printer-cmy --sync`:

| Pemeriksaan | Hasil |
|---|---|
| format | h264 1080×1920 30/1 yuv420p bt709/bt709/bt709, 60,133 dtk, 1.804 frame, AAC 48 kHz 1 ch — **ok** |
| loudness | I −16,2 LUFS (target −16 ±1), TP −1,9 dBTP (maks −1,5) — **ok** |
| contact sheet | 16 frame, `06-output/qa/contact-sheet.jpg` — **ok** |
| caption crops | band `[60,1440,1020,1760]`, tidak ada suspect — **ok** |
| sync | 123 kata, median 0,0 dtk, p95 0,04 dtk, maks 0,15 dtk — **ok** |
| verdict | **PASS** |

Artefak QA ada di `06-output/qa/` (ignored): `qa-final.json`,
`contact-sheet.jpg`, `caption-crops.jpg`, `loudness.txt`.
AI hanya memeriksa angka dan still; pace, ejaan, rasa, komposisi, dan loop
tetap harus ditonton/didengar manusia (Gate 4).

### Render ulang dari nol

Jalankan dari `production/kenapa-layar-rgb-printer-cmy/`:

```bash
# 1. scene + plat (1.804 frame; skrip scene sudah termasuk hook zoom-out)
PLATE_WIDTH=1080 PLATE_HEIGHT=1920 PLATE_SAMPLES=16 \
  blender -b --python ../../scripts/01_scene_template.py
bash ../../scripts/02_render_plate.sh

# 2. encode + overlay + render + final
bash ../../scripts/03_encode_plate.sh   # sekaligus membuat loop-frame.png
../../.venv/bin/python ../../scripts/05_build_overlay.py
cd 05-overlay && npx hyperframes render -o ../06-output/film-silent.mp4 && cd ..
bash ../../scripts/06_finalize.sh
bash 07_cover.sh
```

Atau cukup `python run.py --production kenapa-layar-rgb-printer-cmy` dari root
repo untuk seluruh tahap otomatis.

## Safe area caption & topbar

Diuji 27 November 2026 (P0-8). Gaya caption tidak diubah: font, warna, ukuran,
dan karaoke per kata tetap; yang diuji hanya posisi.

### Nilai yang diuji

| Varian | `CAPTION_BOTTOM` | `TOPBAR_TOP` |
|---|---|---|
| Baseline (default) | 220 px | 54 px |
| Naik | 300 px | 120 px |
| Lebih naik | 360 px | 150 px |

Geometri frame 1080×1920: area UI vertikal diperkirakan **10% atas = 192 px**
dan **20% bawah = 384 px**. Artinya:

| Nilai | Posisi dari tepi | Status geometri |
|---|---|---|
| bottom 220 px | 11,5% dari bawah | di dalam area UI bawah |
| bottom 300 px | 15,6% dari bawah | di dalam area UI bawah |
| bottom 360 px | 18,8% dari bawah | masih di dalam; butuh ≥384 px untuk keluar |
| top 54 px | 2,8% dari atas | di dalam area UI atas |
| top 120 px | 6,3% dari atas | di dalam area UI atas |
| top 150 px | 7,8% dari atas | di dalam area UI atas |

### Metode

- `npx hyperframes snapshot` (npx memasang 0.9.100) pada detik **2, 30, 54**,
  render Chrome 1080×1920, tiga still per varian.
- Hasil disimpan di luar repo:
  `/home/malik/Projects/mgp-wt/p0-8-safe-area/01-baseline-220-54/`,
  `02-naik-300-120/`, `03-lebih-naik-360-150/`.
- Tiga varian dibangun dengan flag baru `--caption-bottom` / `--topbar-top`;
  `index.html` produksi dikembalikan ke HEAD setelah pengujian.
- Frame 2 dtk belum menampilkan caption (blok pertama mulai setelah detik 2),
  jadi penilaian caption memakai frame 30 dan 54 dtk.
- Keterbatasan: ini still, bukan tontonan; AI tidak bisa menilai pace, rasa,
  atau loop. Overlay UI TikTok/Reels hanya perkiraan, bukan tangkapan layar
  platform.

### Temuan

1. **Topbar 120 px dan 150 px menabrak headline.** Headline dimulai di
   `top: 135–150 px`, sedangkan topbar setinggi ±25 px. Pada 120 px eyebrow
   "BEDAH WARNA" menempel dan memotong bagian atas huruf "TITIKNYA"/"DUA
   CARA"; pada 150 px label masuk ke tengah headline "TINTA MENGURANGI".
   Ini cacat visual, bukan sekadar preferensi.
2. **Topbar 54 px bersih** di ketiga frame: berada di atas headline tanpa
   tumpang tindih. Konsekuensinya label tetap di area UI atas 10%.
3. **Headline sendiri sudah masuk top 10%** (`top: 135–150 px` < 192 px).
   Menaikkan topbar saja tidak akan menyelesaikan safe zone atas; seluruh
   komposisi atas harus digeser, dan itu perubahan desain terpisah.
4. **Caption 300 px** memberi jarak lebih besar dari tepi bawah daripada 220
   px dan tidak menutupi kartu diagram mana pun. Di frame 30 dtk tepi atas
   caption menyentuh ujung bawah kertas printer (objek pendukung, bukan objek
   utama); di 54 dtk masih ada jarak ke kartu finale.
5. **Caption 360 px** masih di dalam 20% bawah, memotong kertas printer lebih
   banyak, dan mendekat ke kartu finale. Tidak ada keuntungan safe-zone yang
   sepadan dibanding 300 px.

### Keputusan & exception

- **Rekomendasi AI: caption 300 px, topbar 54 px.** Caption 300 px adalah
  kompromi terbaik dari tiga nilai yang diuji; topbar 120 px ditolak karena
  terbukti menabrak headline.
- **Diputuskan manusia 27 Nov 2026: caption 300 px, topbar 54 px.** Nilai itu
  sekarang menjadi default produksi (`job.env`) dan default template.
  Overlay dibangun ulang dan film finalisasi ulang sebagai **v2**.
- Caption pada 220/300/360 px **masih di dalam area UI bawah 20%** (384 px).
  Keputusan 300 px diterima sebagai kompromi visual: tidak menutupi kartu,
  memberi jarak lebih dari tepi bawah. Ini tetap keterbatasan, bukan klaim
  "sudah aman". Kalau ingin benar-benar keluar, bottom harus ≥384 px dan
  komposisi headline/kartu perlu ditinjau ulang.
- **Exception yang berlaku:** caption bottom 300 px dan topbar 54 px, sehingga
  teks kritis masih berada di area UI platform. Dicatat di sini dan di
  `riwayat.md` (v2).

## Quality gate

AI juri (rubrik `prompts/AI_JURI.md`) menilai empat putaran:

| Putaran | Hook | Tempo | Kejelasan | Akurasi | Loop | Rata-rata | Putusan |
|---|---|---|---|---|---|---|---|
| Awal | 6 | 6 | 6 | 7 | 6 | 6,5 | PERBAIKI |
| Setelah fix overlay | 6 | 7 | 7 | 8 | 6 | 6,9 | PERBAIKI |
| Final pra-render | 7 | 8 | 7 | 8 | 6 | 7,3 | PERBAIKI* |
| **Final (video jadi)** | **7** | **8** | **7** | **8** | **7** | **7,4** | **TAYANG** |

Skor visual final: hierarki 8, keterbacaan 7, konsistensi 7, kepadatan 7,
daya tarik 8.

\*Catatan yang tersisa sudah ditangani sebelum render final: frame loop
memakai makro subpiksel yang sama dengan frame 0, tint CMY dicerahkan supaya
"keruh → pekat" terlihat, badge K digeser ke titik irisan, kontras merah
headline/tag dinaikkan, label C/M/Y muncul bersama lingkarannya, dan latar
diagram piksel digelapkan.

Catatan juri yang **tidak** diubah: caption karaoke tetap memakai kalimat
naskah sampai detik 55,4; empat detik terakhir memakai hero line besar
sebagai teks aksesibilitas pengganti. Visual loop memakai still frame makro,
bukan render ulang.
