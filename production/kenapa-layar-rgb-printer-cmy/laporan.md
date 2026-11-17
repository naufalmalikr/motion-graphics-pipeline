# Laporan Produksi — "Kenapa layar pakai RGB, printer pakai CMY?"

Status: **selesai** — video final, cover, caption, dan laporan siap.
Format: vertikal 1080×1920, 30 fps, **60,13 detik**, AAC 48 kHz mono,
−16,7 LUFS (true peak −0,7 dBTP), bahasa Indonesia.

Semua path di laporan ini relatif terhadap
`production/kenapa-layar-rgb-printer-cmy/`.

## Deliverables

| File | Isi |
|---|---|
| `06-output/film-final.mp4` | video final 60,13 dtk, 20,4 MB, 1080×1920, dengan narasi |
| `06-output/cover.jpg` | cover vertikal 1080×1920, 208 KB |
| `06-output/caption.txt` | caption + hashtag siap posting |
| `01-riset/fakta.md` | fakta + label sumber |
| `01-riset/naskah.txt` | naskah 124 kata |
| `04-audio/words.json` | timestamp per kata |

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
   Caption dipindah ke area aman (bottom 220px).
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
  AAC 48 kHz mono, **−16,7 LUFS**, true peak **−0,7 dBTP**.
- `npx hyperframes lint .`: 0 error, 16 peringatan advisory
  (`nested_structure_needs_subcomposition` dan `timeline_track_too_dense`).
  Peringatan ini soal organisasi komposisi, bukan kesalahan render; render
  sudah diverifikasi.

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
