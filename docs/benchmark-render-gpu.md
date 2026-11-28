# Benchmark Beban GPU Render Plat

**Tanggal:** 28 November 2026
**Mesin:** Intel i7-8750H (12 thread), GTX 1050 Ti Max-Q 4 GB, 14 GB RAM, Blender 4.5.16 LTS, driver 580.178.04
**Scene:** `production/kenapa-rice-cooker-tahu-nasi-sudah-matang/02-blender/scene.blend`
**Pemicu:** pertanyaan manusia soal grafik GPU di GNOME Resources yang bergerigi saat render.

Semua angka di bawah diukur di mesin ini. Skrip benchmark ada di `/tmp/opencode/` (tidak masuk repo): `png_probe.py`, `glare_factorial.py`, `comp_ab.py`, `anim_ab.py`, `timeline.py`, `determinism.py`. Folder produksi tidak disentuh.

---

## 1. Jawaban singkat

Grafik bergerigi itu **bukan** proses terpisah per frame dan **bukan** bug. Satu frame terdiri dari tiga fase berurutan, dan GPU hanya dipakai di fase pertama:

| Fase | Waktu | GPU | VRAM |
|---|---|---|---|
| Raster EEVEE Next (16 samples) | **1.436 ms** (73,9%) | 99% | 1,3 GB |
| Compositor Glare `FOG_GLOW` `HIGH` | **284 ms** (14,6%) | 0% | ~60 MB |
| PNG encode (zlib) + tulis disk | **222 ms** (11,4%) | 0% | ~60 MB |
| **Total** | **1.942 ms** | duty 60–74% | — |

Cara angka raster diperoleh: `glare_high` (1.942 ms) dikurangi biaya PNG (222 ms, dari §3.1) dan biaya glare (284 ms, dari selisih `glare_high` − `comp_off`). Ini dekomposisi, bukan pengukuran tunggal — angka pastinya saling bergantung.

Sekitar 26% waktu frame adalah kerja CPU murni setelah GPU selesai. Karena VRAM dialokasikan saat raster dan dilepas saat readback, grafik Resources menunjukkan naik-turun 1,3 GB ↔ 60 MB setiap frame. Itu **normal dan bukan kebocoran** — 1,37 GB yang terlihat = 1,3 GiB, ~32% dari 4 GB.

## 2. Metodologi

Angka awal dari sampling `nvidia-smi` selama render produksi berjalan (PID 46937) hanya memberi duty cycle. Untuk memisahkan fase, dipakai rotasi config di dalam **satu** proses Blender: setiap frame dirender dengan config berbeda secara bergiliran, diulang beberapa ronde, lalu diambil median. Ini mencegah drift termal menempel pada satu config.

Yang sempat menyesatkan dan dikoreksi:

- Benchmark pertama mengirim `true`/`false` sebagai literal Python → `NameError` senyap, config tidak pernah diterapkan. Dibatalkan, diganti atribut Python langsung.
- Uji glare pertama memakai frame 1300/1310/1320 yang **kebetulan tidak punya piksel jenuh** (max = 234), sehingga semua config tampak byte-identik. Diulang di frame 600/720/840 yang punya highlight (sampai 85.022 piksel ≥ 250).
- Determinisme: frame yang sama dirender 3× menghasilkan 1–2 piksel beda 1 LSB (rounding GPU), bukan identik byte. Jadi perbandingan piksel memakai toleransi, bukan hash.

## 3. Hasil per eksperimen

### 3.1 Biaya tulis PNG (`png_probe.py`, 9 sampel/config)

| Config | Median | Ukuran file | Catatan |
|---|---|---|---|
| `compression=15` ke ext4 | 1.867 ms | 2,05 MB | setelan sekarang |
| `compression=6` | 1.770 ms | 5,94 MB | |
| `compression=1` | 1.766 ms | 5,94 MB | |
| `compression=0` | 1.775 ms | 5,94 MB | |
| `compression=15` ke **tmpfs** (`/dev/shm`) | 1.858 ms | — | **tidak menolong** |
| tanpa tulis (`write_still=False`) | 1.640 ms | — | batas bawah |

**Kesimpulan:** biaya PNG ~227 ms/frame (median `compression=15` 1.867 ms − tanpa tulis 1.640 ms) dan itu **CPU zlib**, bukan disk. Menulis ke RAM tidak mempercepat. Blender melompat dari zlib level maksimum ke hampir-stored di antara 15 dan 6: hemat ~97 ms tetapi file 2,9× lebih besar (2,05 → 5,94 MB, +7 GB untuk 1.801 frame). **Tidak layak.**

### 3.2 Biaya Glare (`glare_factorial.py`, frame terang, 9 sampel/config)

| Config | Median | Selisih vs comp_off |
|---|---|---|
| `comp_off` | 1.658 ms | — |
| `glare LOW` | 1.750 ms | +92 ms |
| `glare MEDIUM` | 1.806 ms | +148 ms |
| `glare HIGH` | 1.942 ms | **+284 ms** |

Perbandingan piksel vs `HIGH`:

| Config | Max beda | Piksel beda | Mean abs |
|---|---|---|---|
| `MEDIUM` | 15 | 74k–142k dari 2,07 jt | 0,026–0,053 |
| `LOW` | 34 | 113k–197k | 0,054–0,108 |
| `comp_off` | 41 | 296k–577k | 0,31–0,55 |

**Kesimpulan:** glare HIGH memang mengubah gambar (bukan no-op), tetapi selisihnya kecil dan hanya di area emissive. `MEDIUM` menghemat 136 ms/frame (7%) dengan deviasi maksimum 15/255. Ini keputusan **visual**, bukan keputusan angka — harus dilihat manusia.

### 3.3 Compositor CPU vs GPU (`comp_ab.py`, 18 sampel/config, 6 ronde)

| Device | Median | Mean | Min |
|---|---|---|---|
| CPU | 1.936 ms | 1.943 ms | 1.821 ms |
| GPU | 1.949 ms | 1.920 ms | 1.779 ms |

Perbedaan median 0,7% — **di dalam noise**. Piksel: identik sampai 1 LSB.

**Kesimpulan:** memindah compositor ke GPU **tidak** mempercepat di mesin ini. Hipotesis awal saya ("glare di CPU adalah penyebab utama") salah: glare memang mahal, tetapi memindahkannya ke GPU tidak menghilangkan biayanya karena GPU 1050 Ti sudah menjadi bottleneck di fase raster. Compositor GPU juga menambah 98 MB VRAM.

### 3.4 `use_persistent_data` (`anim_ab.py`, 16 frame, `animation=True`)

| Config | s/frame | GPU busy | VRAM hi/lo | VRAM drop >500 MB |
|---|---|---|---|---|
| off | 1,997 | 59,7% | 1.349 / 3 MB | 16 dari 16 frame |
| on | 1,918 | 60,5% | 1.349 / 51 MB | 16 dari 16 frame |

**Kesimpulan:** hemat ~4% (80 ms/frame), tetapi **tidak** menghentikan siklus isi-kosong VRAM. Penyebabnya bukan rebuild data antar frame, melainkan siklus alokasi/pelepasan buffer render per frame.

### 3.5 Biaya SPP (`spp_probe.py`, frame terang, 12 sampel/config)

Raster adalah 74% frame budget, jadi `taa_render_samples` adalah lever terbesar.

| SPP | Median | Hemat vs 16 | PSNR vs SPP=16 |
|---|---|---|---|
| 16 | 1.930 ms | — | — |
| 12 | 1.603 ms | **−327 ms (−17%)** | 45,8–50,5 dB |
| 8 | 1.264 ms | **−666 ms (−34%)** | 42,2–47,1 dB |

PSNR 45+ dB berarti perbedaan praktis tak terlihat; itu setara kompresi lossy kelas tinggi. Selisih piksel maksimum 51–77/255 hanya di tepi geometri (aliasing TAA). Ini pengukuran, bukan jaminan: tetap perlu mata manusia.

**Kesimpulan:** ini lever terbesar yang tersedia tanpa menyentuh arsitektur. Tetapi SPP juga menyentuh **kualitas visual**, jadi tetap keputusan manusia — dan pada produksi yang sudah dirender, mengubahnya berarti render ulang penuh.

### 3.6 Timeline per frame (`timeline.py`, 3 sampel VRAM per fase)

```
frame 1250: total 2,18s | GPU selesai 1,74s (80%) | CPU tail 0,44s (20%)
frame 1251: total 1,72s | GPU selesai 1,26s (73%) | CPU tail 0,46s (27%)
frame 1252: total 1,75s | GPU selesai 1,32s (75%) | CPU tail 0,43s (25%)
frame 1253..1256: pola sama, 72–75% GPU
```

Di dalam tail 0,44 dtk, VRAM sudah di 61 MB dan GPU 0%. Ini mengonfirmasi bahwa tail = compositor + PNG, seluruhnya CPU.

## 4. Yang tidak bisa diperbaiki dari sisi pipeline

Batas kerasnya adalah **raster EEVEE itu sendiri**: pada 16 samples, raster memakan 1.436 ms untuk 1080×1920 di GTX 1050 Ti. Raster berskala hampir linear dengan SPP (16 → 12 menghemat 327 ms; 12 → 8 menghemat 339 ms), jadi ia benar-benar bottleneck, bukan overhead yang bisa dihilangkan.

- Duty cycle GPU **maksimum ~74%** pada SPP 16, bukan 100%.
- Grafik bergerigi akan **selalu** terlihat selama compositor dan PNG ada di CPU.
- "Memadatkan beban GPU" sampai grafik rata tidak mungkin tanpa mengubah arsitektur render (render ke EXR lalu compositing terpisah, atau engine lain). Itu di luar batas AGENTS.md §5 "jangan merombak arsitektur render".

## 5. Rekomendasi, urut dampak

| # | Perubahan | Hemat | Ukuran plate | Risiko | Keputusan |
|---|---|---|---|---|---|
| 1 | `SPP 16 → 12` | ~327 ms (17%) | sama | **visual**; PSNR 46–50 dB | **wajib tinjauan manusia** |
| 2 | Glare `HIGH` → `MEDIUM` | ~136 ms (7%) | sama | **visual**; max diff 15/255 di area emissive | **wajib tinjauan manusia** |
| 3 | `use_persistent_data = True` | ~80 ms (4%) | sama | rendah | boleh diusulkan |
| 4 | Compositor GPU | 0% | sama | +98 MB VRAM | **jangan** — tidak ada bukti manfaat |
| 5 | `compression` 15 → 6 | ~97 ms (5%) | **2,9×** (2,05 → 5,94 MB) | +7 GB disk | **jangan** — hemat kecil, biaya besar |
| 6 | PNG → format lain (EXR/JPEG) | ~200 ms | berubah | mengubah pipeline encode | di luar lingkup |

Kombinasi 1+2+3: ~543 ms/frame → 1,40 dtk/frame → 1.801 frame ≈ **42 menit** (dari 58 menit). Sekitar 28% lebih cepat.

**Peringatan soal penjumlahan:** angka di atas diukur terpisah dan **tidak sepenuhnya aditif**. Menurunkan SPP juga memperkecil input glare, jadi hemat glare bisa ikut menyusut. Angkanya batas atas optimistis; ukur ulang pada scene nyata dengan kombinasi penuh sebelum mempercayai estimasi ini.

Perubahan 3 bersifat mekanis dan bisa langsung dipakai produksi berikutnya. Perubahan 1 dan 2 mengubah **gambar**, jadi harus lolos tinjauan still manusia sebelum dipakai. Perubahan 4 dan 5 terukur tidak layak.

**Catatan penting:** semua angka di atas dari **satu** produksi dan **satu** mesin. Scene lain dengan lebih banyak emissive/transparansi bisa punya proporsi berbeda. Ukur ulang 10 frame sebelum render penuh.

## 6. Yang tidak diklaim

- AI tidak bisa menilai apakah `glare MEDIUM` masih "cukup bagus" secara visual. Deviasi 15/255 adalah angka, bukan selera.
- Benchmark tidak menguji scene dengan volumetrik, motion blur, atau ray tracing aktif (produksi ini `raytracing=False`).
- Angka waktu dari `/tmp` dan `nvidia-smi`; beban latar (Chrome, dsb.) tidak dikontrol ketat. Median dari banyak ronde dipakai untuk meredamnya.
- Tidak ada klaim bahwa hasil ini berlaku untuk GPU lain.
