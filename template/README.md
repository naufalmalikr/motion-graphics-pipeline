# Template produksi

Folder ini adalah kerangka satu video. Jangan diedit langsung kalau hanya
mau membuat video baru — salin dulu lewat:

```bash
python run.py --new "judul video baru"
```

Atau salin manual:

```bash
cp -r template production/judul-video-baru
cd production/judul-video-baru/01-riset
mv naskah.txt.example naskah.txt
mv fakta.md.example fakta.md
mv caption.txt.example caption.txt
mv ../../laporan.md.example ../../laporan.md 2>/dev/null || true
# setelah P0-2: mv ../../TITIK_PERIKSA.md.example ../../TITIK_PERIKSA.md
```

Yang perlu diisi sebelum menjalankan pipeline:

| File | Isi |
|---|---|
| `01-riset/naskah.txt` | naskah **115–135 kata** (hard fail >150) |
| `01-riset/fakta.md` | fakta + sumber + label |
| `01-riset/ejaan.json` | istilah yang sering salah dibaca TTS |
| `01-riset/caption.txt` | caption + hashtag untuk posting |

## File wajib setelah P0

Setelah semua branch P0 digabung, `python run.py --new "judul"` juga
menghasilkan file kontrak berikut:

| File | Isi | Fase |
|---|---|---|
| `TITIK_PERIKSA.md` | checklist Gate 0–4 untuk produksi ini | **P0-2** |
| `laporan.md` | laporan produksi dari `laporan.md.example` | ada |
| `job.env` | satu sumber angka: `FPS`, `TAIL`, `TARGET_DUR`, `CAPTION_*`, `SPP` | **P1-1** — dari `job.env.example` |

`job.env` disalin dari `template/job.env.example` saat `python run.py --new`,
lalu dibaca `scripts/jobcfg.py`. Ubah angka di file itu, bukan di kode tahap.
`SCENE`/`OVERLAY` menunjuk file per produksi (lihat bawah). Selama file itu
tidak ada, `run.py` memakai script bersama di `scripts/` sebagai fallback.

## Scene dan overlay per produksi (P1-2)

Konten film tinggal di folder produksi; `scripts/` hanya menyimpan mesin dan
entry point bersama.

| File produksi | Isi | Contoh |
|---|---|---|
| `02-blender/scene.py` | scene Blender film ini (objek, kamera, light, marker) | `template/02-blender/scene.py.example` |
| `05-overlay/build.py` | konten overlay: cue, label, teks, kartu, animasi | `template/05-overlay/build.py.example` |

Salin manual hanya kalau produksi sudah ada (mis. mengambil ulang contoh):

```bash
cp ../../template/02-blender/scene.py.example 02-blender/scene.py
cp ../../template/05-overlay/build.py.example 05-overlay/build.py
```

`python run.py --new "judul"` sudah menyalin template dan mengganti akhiran
`.example`, jadi produksi baru langsung punya `02-blender/scene.py` dan
`05-overlay/build.py` versi minimal.

Keduanya membaca `job.env` lewat `scripts/jobcfg.py` (`FPS`, `DUR`, `FRAMES`,
`SPP`) dan mencari root repo sendiri (naik ke atas sampai menemukan
`scripts/`), jadi bisa dijalankan dari folder mana pun di dalam repo.

Sejak **P2-7**, keduanya bertumpuk di kit bersama:

| Kit | Isi |
|---|---|
| `scripts/scene_kit.py` | material, primitif, kamera/tracking, lampu, visibilitas shot, setup render, mode scene (`build/blend/none/still/list/anim`), dump `qa_scene.py` |
| `scripts/overlay_kit.py` | `safe_area`, `text_card`, `chip_row`, `stat_counter`, `progress_bar`, `label_tag` di atas `overlay_engine` |

Mesin overlay (`buat_chunks`, `caption_html`, `Timeline`, `label_clips`,
`css_dasar`, `dokumen_html`) tetap di `scripts/overlay_engine.py`; kit tidak
menyalin caption karaoke atau timeline. Caption tetap karaoke, maks **6 kata /
34 karakter** per blok. Kalau produksi belum punya `05-overlay/build.py`,
`scripts/05_build_overlay.py` memakai konten legacy RGB supaya produksi lama
tetap bisa direproduksi.


Batas keras yang tidak boleh dilanggar: durasi final **58–62 detik**
(hard fail >65 detik) dan naskah **115–135 kata** (hard fail >150 kata).

File yang di-commit per produksi hanya sumber: naskah, riset, caption,
`words.json`, scene (`02-blender/scene.py`), konten overlay
(`05-overlay/build.py`), hasil `05-overlay/index.html`, `TITIK_PERIKSA.md`
(setelah P0-2), dan laporan. Audio, frame, `.blend`, video, cover, dan
`06-output/` di-ignore karena bisa dibuat ulang.

`TITIK_PERIKSA.md` disalin dari template dan dipakai `run.py --pause` untuk
menampilkan checklist Gate 0–4. Isi tanda tangan setelah manusia benar-benar
memeriksa; jangan mengklaim gate lulus tanpa manusia.

Script pipeline bersama ada di `../../scripts/`, bukan di folder ini.
