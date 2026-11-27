# Migrasi film RGB — catatan verifikasi

Dokumen ini menjawab bagian §4 `improvement-plan-review.md` yang sebelumnya
tidak bisa diverifikasi dari repo: baseline, perbandingan cue, pembanding
render, dan rollback. Angka di sini diukur dari git dan file, bukan estimasi.

## 1. Baseline

| Item | Nilai |
|---|---|
| Commit review | `3ea3daa` (`docs(laporan): versi v2, ukuran file nyata, status Gate 4`) |
| Commit words.json lama | `8d7c98e` (schema lama, 123 kata, tanpa `sid`) |
| Commit migrasi cue | `ef639aa` (`feat(cues): cue berbasis kata + migrasi words.json`) |
| Film yang disetujui | v2, master `06-output/kenapa-layar-rgb-printer-cmy-v2.mp4` |
| Baseline `words.flat.json.bak` | tidak ada di repo; penggantinya adalah blob git `8d7c98e:production/.../04-audio/words.json` |

Hash sumber pada baseline `3ea3daa`:

| File | SHA-256 |
|---|---|
| `01-riset/naskah.txt` | `bf7eb901fedbabcdf03089b4081098fcb13a0d949856b135aa04606a6c30320c` |
| `01-riset/fakta.md` | `7e416f6e7be9ebf96ba12b9c4379b6662b9108bc0c4a8e4b60d1852cc036e11e` |
| `01-riset/labels.json` | `ab8e7ada0d3b21c6fc8459254bc15d52dd0eef3ee5f1357745aa8c5b497b4a63` |
| `02-blender/scene.py` | `09b89891150988179a3dca51b106bf9d9b34233f85dcd93757803ec7d965e966` |
| `05-overlay/build.py` | `e6bb28f4c07d08cb7c79909a187829fc369222f3de705c13eb3f64ec3a09ddae` |
| `05-overlay/index.html` | `8548b8d6cb55520f498b6c668779b0220fd0cc616ef654f088693b5c5a9233bb` |
| `job.env` | `e58f301215d6dc3b1155dc66d08ee830683c5b8db9a2835e94d0c91f2e67da3e` |

`naskah.txt` dan `fakta.md` tidak berubah antara baseline dan sekarang.
`words.json` berubah hanya pada metadata `tail` (0,4 → 0,134) agar sama dengan
`job.env TAIL`; timestamp kata tidak diubah. `script.json` ditambahkan dari
naskah yang sama (bukan TTS ulang).

## 2. Perbandingan cue lama vs baru

Metode: ambil blob lama `8d7c98e:production/kenapa-layar-rgb-printer-cmy/04-audio/words.json`,
normalisasi kata (NFKC, casefold, buang tanda baca), lalu sejajarkan dengan
`words.json` sekarang memakai `difflib.SequenceMatcher`. Bandingkan `start`
setiap kata yang cocok.

| Metrik | Hasil |
|---|---:|
| Kata lama | 123 |
| Kata baru | 124 |
| Kata cocok | 107 |
| Selisih `start` maksimum | **0,000 dtk** |
| Kata bergeser >0,05 dtk | **0** |

Perbedaan 16 kata adalah tokenisasi/ejaan, bukan pergeseran waktu:

- `sian` → `cyan`
- `cel` → `sel`
- `receptor` → `reseptor`
- `diga` → `tiga`
- `3` → `tiga`, `6` → `enam`, `2` → `dua`, `1` → `satu` (angka diucapkan)
- `sika 1 pixel` → `si k satu piksel`
- `3 supixel` → `tiga subpiksel`

Kesimpulan: klaim “cue tidak bergeser >0,05 dtk” **terbukti** untuk 107 kata
yang bisa dipasangkan. Kata yang berubah token tidak punya pasangan identik;
waktunya tidak bisa dibandingkan satu-satu, jadi tidak diklaim.

## 3. Pembanding render

Baseline frame/plate lama tidak disimpan di repo (frame di-ignore dan sudah
tertimpa render v2). Karena itu perbandingan “frame lama vs frame baru” tidak
bisa dilakukan tanpa merender ulang baseline, dan render ulang penuh bukan
sesuatu yang boleh dilakukan AI tanpa persetujuan manusia.

Yang bisa dan sudah dilakukan: scene produksi dirender ulang pada empat frame
ke folder sementara, lalu dibandingkan dengan frame plat yang dipakai v2.
Render memakai `--scale 0.25 --samples 16` (270×480); plat full-res
di-downscale ke ukuran yang sama dengan Lanczos.

| Frame | Waktu | Mean abs diff (0–255) | Max abs diff | p95 |
|---:|---:|---:|---:|---:|
| 1 | 0,00 dtk | 1,877 | 57 | 11 |
| 90 | 2,97 dtk | 1,445 | 50 | 7 |
| 900 | 29,97 dtk | 1,044 | 64 | 4 |
| 1500 | 49,97 dtk | 1,513 | 37 | 8 |

Selisih mean 1–2/255 konsisten dengan perbedaan sampling/anti-alias EEVEE,
bukan pergeseran objek atau kamera. Ini membuktikan scene saat ini
mereproduksi plat yang dipakai v2; ini **bukan** perbandingan terhadap plat
lama pra-migrasi yang tidak tersimpan. Perintahnya:

```bash
blender -b --python production/kenapa-layar-rgb-printer-cmy/02-blender/scene.py \
  -- list --frames 1,90,900,1500 --out-dir /tmp/opencode/migrasi-render \
  --scale 0.25 --samples 16
```

## 4. Rollback

- Baseline git: `3ea3daa`. Untuk mengembalikan sumber: `git revert` commit
  migrasi ini satu per satu, atau `git checkout 3ea3daa -- <file>` untuk file
  tertentu. Jangan `git reset --hard` karena output v1/v2 tidak di-commit.
- Output v1/v2 di `06-output/` tidak dihapus oleh migrasi ini. Film final
  adalah hardlink dari v2; jangan menimpa `film-final.mp4` tanpa finalisasi
  ulang.
- `script.json` bisa dibuat ulang kapan saja dari naskah:
  `python scripts/04_tts_align.py --production production/kenapa-layar-rgb-printer-cmy --script-only`.
  Perintah ini tidak menyentuh narasi atau `words.json`.
- `words.json` bisa dikembalikan dari git; timestamp-nya tidak diubah migrasi
  ini kecuali metadata `tail`.

## 5. Yang belum bisa dibuktikan

- Baseline frame/plate lama pra-migrasi tidak tersimpan; yang tersedia adalah
  perbandingan scene saat ini vs plat v2 (bagian 3), bukan piksel lama vs baru.
- Warna final vs plat sudah diukur dengan `qa_final.py --colour`: WARN
  (mean diff 64,7; maks 125,8; min 1,2). Selisih tinggi berasal dari overlay di
  band tengah; sample tanpa overlay hanya beda ~1,7/255. Ini deteksi regresi,
  bukan penilaian visual.
- Gate 1 dan Gate 4 manusia belum dijalankan untuk v2.
