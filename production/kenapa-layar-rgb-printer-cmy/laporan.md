# Laporan Produksi — "Kenapa layar pakai RGB, printer pakai CMY?"

Status: **final v2 sudah dirender; belum disetujui tayang.**
Gate 4 manusia belum dijalankan untuk v2. AI juri v4 (rubrik 6+5) memberi
putusan **PERBAIKI** karena dimensi `narator` belum punya bukti audio; skor
lama 5 dimensi (rata-rata 7,4) **tidak dikonversi** dan tidak boleh dipakai
sebagai dasar posting.

Versi: **v2** (27 Nov 2026)
Format: vertikal 1080×1920, 30 fps, **60,133 detik**, AAC 48 kHz mono,
**−16,2 LUFS**, true peak **−1,9 dBTP**, bahasa Indonesia.

Semua angka di laporan ini berasal dari file/log yang disebut. Angka yang
belum diukur ditulis **belum diukur**, bukan 0 atau taksiran.

Semua path relatif terhadap `production/kenapa-layar-rgb-printer-cmy/`.

## Deliverables

| File | Isi |
|---|---|
| `06-output/kenapa-layar-rgb-printer-cmy-v2.mp4` | master final 60,133 dtk, 20.117.513 byte, 1080×1920 |
| `06-output/kenapa-layar-rgb-printer-cmy-v2-phone.mp4` | 720×1280, CRF 23, AAC 128k, 4.284.414 byte |
| `06-output/film-final.mp4` | hardlink dari v2, nama lama untuk kompatibilitas |
| `06-output/cover.jpg` | cover vertikal 1080×1920, 115.471 byte |
| `06-output/caption.txt` | caption + hashtag siap posting |
| `06-output/waktu.json` | waktu mesin per tahap (`run.py`); hanya tahap 3 terisi |
| `06-output/juri/juri-v1.json` | penilaian juri v4 6+5 (committed) |
| `riwayat.md` | riwayat versi v1/v2 + skor juri v2 |
| `01-riset/fakta.md` | fakta + label sumber |
| `01-riset/naskah.txt` | naskah 124 kata |
| `01-riset/labels.json` | 8 label + anchor kata |
| `01-riset/caption.txt` | caption posting |
| `04-audio/words.json` | timestamp per kata (schema bersentence) |
| `04-audio/script.json` | kalimat + SID (committed; dibuat ulang dari naskah) |
| `TITIK_PERIKSA.md` | checklist Gate 0–4 produksi ini |
| `02-blender/scene.py`, `05-overlay/build.py` | scene/overlay produksi (P1-2) |

## Hasil dan format

| Item | Nilai | Sumber |
|---|---|---|
| Durasi final | 60,133 dtk | `ffprobe` / `qa-final.json` |
| Frame | 1.804 | `qa-final.json` |
| Video | h264 1080×1920 30/1 yuv420p bt709/bt709/bt709 | `qa-final.json` |
| Audio | AAC 48 kHz 1 ch | `qa-final.json` |
| Ukuran master | 20.117.513 byte | `qa-final.json` / `ls -l` |
| Ukuran phone | 4.284.414 byte | `ls -l` |
| Loudness | I −16,2 LUFS; TP −1,9 dBTP | `qa/loudness.txt` |
| Verdict QA | **WARN** — format/loudness/sync/caption PASS; `colour` WARN (mean diff 64,7) | `qa-final.json` |

## Naskah (124 kata, 20 kalimat, 60,133 detik)

Pace: **2,06 kata/detik** dan **4,44 suku kata/detik** (kata ÷ durasi film).
Sumber: `01-riset/naskah.txt`, `04-audio/words.json`, `ffprobe`, dan
`cek_naskah.py --json`. `cek_naskah.py` hanya memberi estimasi durasi; angka
final dari `ffprobe`.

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

`cek_naskah.py --strict`: PASS; 8 ok, 0 warn, 2 info, 0 fail. Kata bilangan
`Satu`/`Dua` sekarang hanya info karena tidak punya satuan/konteks
kuantitatif; keduanya bukan klaim fakta. 5 angka unik diperiksa, 0 angka
bersatuan/kuantitatif hilang.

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

## Fakta & sumber (ringkas)

| Klaim di film | Angka | Label | Sumber |
|---|---|---|---|
| Tiga jenis sel kerucut manusia | puncak ≈ 420 / 534 / 564 nm | MEDIA | Roorda & Williams (1999), *Nature* 397:520–522; Kandel et al. (2000) |
| Layar memakai subpiksel R/G/B | 3 per piksel | MEDIA | Wikipedia "Additive color"; IEC 61966-2-1 (sRGB) |
| R+G+B cahaya = putih | — | MEDIA | Wikipedia "Additive color" |
| Tinta menyerap cahaya; C/M/Y menyerap R/G/B | — | MEDIA | Wikipedia "Subtractive color"; Wikipedia "CMYK color model" |
| CMYK + K untuk hitam pekat, teks, hemat tinta | 4 tinta | MEDIA | Wikipedia "CMYK color model"; Kipphan (2001), hlm. 87 |
| Subpiksel layar Full HD | 1920×1080×3 = 6.220.800 | DIMODELKAN | Aritmetika; ditampilkan bersama rumusnya di layar |

Angka 6.220.800 diberi label **"HITUNGAN · BUKAN SPESIFIKASI PABRIK"** di
layar. Kurva kerucut adalah bentuk yang disederhanakan; yang akurat adalah
posisi puncaknya. Semua angka di layar ada di `01-riset/fakta.md`.

## QA terukur

| Pemeriksaan | Nilai | Status | Sumber |
|---|---|---|---|
| Format | h264 1080×1920 30/1 yuv420p bt709; AAC 48 kHz 1 ch; 1.804 frame | PASS | `06-output/qa/qa-final.json` |
| Loudness | I −16,2 LUFS (target −16 ±1) | PASS | `qa-final.json`, `qa/loudness.txt` |
| True peak | −1,9 dBTP (maks −1,5) | PASS | `qa-final.json`, `qa/loudness.txt` |
| Sync kata (`--sync`) | 123 kata; median 0,0; p95 0,04; maks 0,12 dtk | PASS | `qa-final.json` |
| Scan frame | 1.804 frame; 0 critical, 0 advisory | info (bukan gate) | `06-output/qa/scan.json` |
| Scene QA | 84 objek; 63 mesh; 16 material; 7 kamera; 4 lampu; 321 keyframe; 0 lompatan/HUD/flash | PASS | `06-output/qa/qa-scene.json` |
| Caption crops | band `[60,1440,1020,1760]`; bbox y 1505–1620; 0 suspect | PASS | `qa-final.json` |
| Warna final vs plat (`--colour`) | mean diff 64,7; median 78,6; min 1,2; maks 125,8 (0–255) | **WARN** — selisih tinggi di band tengah karena overlay, bukan bukti plat berubah | `qa-final.json` |
| Loudness `-nomusic` | tidak dibuat (tidak ada `musik.json`) | tidak dibuat | `06-output/qa/` |
| Secrets | 112 file diperiksa | bersih | `scripts/cek_rahasia.sh` |

Catatan: `qa_final.py` sekarang menulis verdict **PASS (partial)** kalau ada
check yang `skipped`. Run terakhir memakai `--sync --colour`, jadi tidak ada
check yang skipped; verdict **WARN** berasal dari `colour`. PASS tanpa `--sync`
bukan bukti sinkron kata; PASS tanpa `--colour` bukan bukti warna final sama
dengan plat. WARN `colour` di sini adalah deteksi regresi, bukan penilaian
visual: sample 2,51/7,52 dtk hanya beda 1,7/255; selisih besar muncul saat
kartu overlay menutup band tengah (maks 125,8).

## Waktu mesin vs manusia

Sumber: `06-output/waktu.json`. File ini hanya berisi tahap 3 karena run
terakhir yang tercatat adalah `--only 3`. Tahap lain **belum diukur**; jangan
mengisi 0 atau estimasi.

| Tahap | Mesin (detik) | Manusia (detik) | Catatan |
|---|---:|---:|---|
| 1. Riset & naskah | tidak dijalankan `run.py` | belum diukur | manual/LLM + persetujuan topik |
| 2. Suara + alignment | belum diukur | belum diukur | Gate 1 |
| 3. Model 3D | 3,06 | belum diukur | Gate 2; `waktu.json` |
| 4. Render plat | belum diukur | belum diukur | catatan manusia di laporan lama: ~3 dtk/frame, bukan stopwatch |
| 5. Encode plat | belum diukur | belum diukur | — |
| 6. Build overlay | belum diukur | belum diukur | Gate 3 |
| 7. Render HyperFrames | belum diukur | belum diukur | — |
| 8. Finalisasi | belum diukur | belum diukur | Gate 4 belum dijalankan |
| **Total** | `total_machine_seconds` 3,06 | `total_human_seconds` 0 | checkpoint kosong |

## Quality gate

### Gate manusia

- [ ] Tonton `film-final.mp4` sampai habis, dua kali.
- [ ] Semua angka di layar cocok dengan `fakta.md`.
- [ ] Loudness −16 LUFS ±1 dan true peak ≤ −1,5 dBTP.
- [ ] Caption sudah diedit (hook + penjelasan + pertanyaan + hashtag).
- [ ] Cover sudah dicek di ukuran kecil.
- [ ] Manusia sudah mendengar narasi dan menonton playback, bukan hanya still.

**Status: belum dijalankan untuk v2.** Gate 1/4 tidak boleh diklaim lulus oleh
AI. `TITIK_PERIKSA.md` sudah tersedia untuk mencatat keputusan manusia.

### Skor juri (rubrik 6+5)

Sumber: `06-output/juri/juri-v1.json`. Rubrik: `prompts/AI_JURI.md` Versi 4.
Juri hanya menilai dari naskah, timeline kata, labels, fakta, contact sheet,
dan caption crops; bukan dari menonton/mendengar.

| Konten | Skor | Teknis | Skor |
|---|---:|---|---:|
| hook | 8 | tempo | 8 |
| satu_pertanyaan | 9 | kejelasan | 8 |
| narator | 5 | akurasi | 9 |
| kepadatan | 9 | loop | 8 |
| gambar_mengikuti_kata | 8 | visual | 7 |
| keterkaitan | 9 | | |
| **Rata-rata konten** | **8,0** | **Rata-rata teknis** | **8,0** |

Putusan: **PERBAIKI**.

Alasannya bukan rata-rata: `narator` diisi **5 netral** karena tidak ada bukti
audio satu suara/satu rekaman. Rubrik v4 menganggap dimensi konten 5 sebagai
belum lolos, jadi TAYANG tidak boleh diberikan. `hook` juga tidak punya bukti
bunyi; `visual` hanya dari contact sheet, bukan playback. Skor ini harus
dinilai ulang oleh manusia setelah Gate 1/4.

### Catatan historis rubrik lama

Laporan lama memakai rubrik 5 dimensi: Hook 7, Tempo 8, Kejelasan 7, Akurasi 8,
Loop 7, rata-rata **7,4**, putusan TAYANG. Angka itu **tidak dikonversi** ke
rubrik 6+5 dan tidak boleh dipakai untuk posting. Tabel lama dipertahankan
hanya sebagai jejak sejarah.

## Deviasi dari rencana

| Rencana | Yang terjadi | Alasan | Disetujui |
|---|---|---|---|
| TAIL 0,4 (template) | `job.env` TAIL=0,134; `words.tail` diselaraskan ke 0,134 | Plat sudah terlanjur 1.804 frame (60,133 dtk), sedangkan `words.dur=59,999`; TAIL 0,134 membuat DUR cocok | Ya, tercatat di `job.env` |
| Caption bottom ≥384 px (keluar bottom 20%) | Caption 300 px, topbar 54 px | 300 px tidak menutupi kartu dan lebih aman dari 220 px; topbar 120/150 menabrak headline. Masih di area UI bawah | Ya, manusia 27 Nov 2026 (exception) |
| QA `--colour` bersih | `colour` WARN: mean diff 64,7 (maks 125,8, min 1,2) | Band tengah tertutup overlay; sample tanpa overlay hanya beda 1,7/255 | Diukur; WARN dicatat, bukan dianggap lulus |
| Semua tahap tercatat di `waktu.json` | Hanya tahap 3 (3,06 dtk) | Run terakhir `--only 3`; `waktu.json` akumulatif tapi tahap lain belum pernah diukur | Bukan kegagalan; dicatat apa adanya |
| `script.json` lahir dari TTS | Dibuat ulang dari naskah dengan `04_tts_align.py --script-only` | TTS tidak diulang; naskah sudah disetujui | Ya; tidak mengubah audio/words timing |
| Satu produksi memakai kit P2-7 | Baru film RGB yang memakai kit | Film kedua butuh topik yang disetujui manusia | Belum; jangan klaim DoD P2-7 |
| Musik/SFX nyata + `-nomusic` | Tidak ada aset musik | Repo sengaja tanpa aset tanpa lisensi | Belum; menunggu keputusan manusia |
| Analitik `kinerja.py` dari data nyata | `kinerja.md` ada, tetapi belum berisi angka karena film belum diposting | Film belum melewati Gate 4/posting | Belum; bukan bug |

## Yang tidak bisa diperiksa AI

- [ ] Pace, ejaan, dan jeda — belum didengar manusia untuk v2.
- [ ] Hook, tempo, komposisi, timing label, dan loop — belum ditonton manusia
      untuk v2.
- [ ] Angka di layar — belum dicek manusia terhadap `fakta.md` di playback.
- [ ] Cover dan caption posting — belum dicek manusia di ukuran kecil.
- [ ] Warna final vs plat — sudah diukur sebagai regresi (WARN 64,7); penilaian
      visual warna tetap milik manusia.

AI hanya bisa memeriksa file, angka, still/contact sheet, dan log. Contact
sheet bukan playback; AI juri bukan kebenaran. Jangan posting sebelum Gate 4.

## Pelajaran

1. **`script.json` harus ikut di-commit.** Tambahkan pengecualian
   `!04-audio/script.json` di `.gitignore` produksi/template. Kalau TTS tidak
   diulang, regenerate dengan `04_tts_align.py --script-only`.
2. **Satu sumber TAIL.** `words.tail` dan `job.env TAIL` harus sama; kalau plat
   sudah terlanjur, catat deviasi dan selaraskan metadata, jangan diamkan dua
   angka berbeda.
3. **Jangan konversi skor lama.** Rubrik 5 dimensi (7,4) bukan rubrik 6+5.
   Jalankan juri v4, simpan `06-output/juri/juri-v1.json`, dan isi kolom skor
   `riwayat.md`.
4. **Ukur waktu satu run penuh.** `--only` membuat `waktu.json` parsial; jalankan
   run penuh atau catat "belum diukur" untuk tahap lain.
5. **Reproduksi memakai file produksi**, bukan `scripts/01_scene_template.py`
   atau `scripts/05_build_overlay.py`; keduanya hanya fallback legacy.
6. **Cek playback untuk chip K dan counter.** Still 8,45 dtk belum menunjukkan
   chip K; still 51,75 dtk masih menangkap counter bergerak. Pastikan keduanya
   benar saat diucapkan/dibaca.
7. **HyperFrames bisa berbeda versi.** Render tercatat 0.9.38; lingkungan review
   memakai 0.9.100. Jangan menganggap output identik tanpa membandingkan frame.

## Reproduksi

Dari root repo, satu perintah untuk seluruh tahap:

```bash
python run.py --production kenapa-layar-rgb-printer-cmy
```

Dari folder produksi, setara manual:

```bash
# 1. scene + plat (1.804 frame; scene produksi, bukan template lama)
blender -b --python 02-blender/scene.py
bash ../../scripts/02_render_plate.sh --resume --force

# 2. encode + overlay + render + final
bash ../../scripts/03_encode_plate.sh   # sekaligus membuat loop-frame.png
python ../../scripts/04_tts_align.py --script-only   # hanya kalau script.json hilang
python 05-overlay/build.py
cd 05-overlay && npx hyperframes render -o ../06-output/film-silent.mp4 && cd ..
bash ../../scripts/06_finalize.sh   # juga memanggil 07_cover.sh kalau ada
```

`06_finalize.sh` sekarang memanggil `07_cover.sh` kalau file itu ada, dan
kembali ke cover generik kalau script custom gagal. Jadi `run.py --only 8`
tidak menimpa cover custom dengan frame biasa. `run.py --only 6` memakai
`05-overlay/build.py` produksi; fallback ke `scripts/` hanya kalau file
produksi tidak ada.

## Artefak QA

Artefak QA ada di `06-output/qa/` (ignored, regenerable):
`qa-final.json`, `contact-sheet.jpg`, `caption-crops.jpg`, `loudness.txt`,
`qa-scene.json`, `scan.json`, `preview/`. Hasil juri ada di
`06-output/juri/juri-v1.json` (committed karena keputusan, bukan render).
