# Template produksi

Folder ini adalah kerangka satu video. Jangan diedit langsung kalau hanya
mau membuat video baru — pakai:

```bash
python run.py --new "judul video baru"
```

`run.py --new` menyalin `template/` ke `production/<slug>/`, mengganti akhiran
`.example` menjadi nama file sebenarnya (kecuali `music.json.example`), lalu
langsung menghasilkan file kontrak yang dipakai pipeline: `CHECKPOINTS.md`,
`report.md`, `job.env`, `02-blender/scene.py`, `05-overlay/build.py`,
`01-research/labels.json`, `01-research/storyboard.md`, `01-research/spelling.json`,
`01-research/models.json`, dan `history.md`. Isi naskah/fakta/adegan/caption/model
dulu; jangan menjalankan tahap 2 sebelum Gate 0.

Kalau produksi sudah ada dan file kontraknya hilang atau rusak, salin ulang
dari template sebagai **perbaikan manual** (bukan cara normal membuat produksi
baru). Contoh dari folder produksi:

```bash
cp ../../template/CHECKPOINTS.md.example CHECKPOINTS.md
cp ../../template/job.env.example job.env
cp ../../template/report.md.example report.md
cp ../../template/02-blender/scene.py.example 02-blender/scene.py
cp ../../template/05-overlay/build.py.example 05-overlay/build.py
```

Yang perlu diisi sebelum menjalankan pipeline:

| File | Isi |
|---|---|
| `01-research/narration.txt` | naskah **150–158 kata** (hard fail >165) |
| `01-research/facts.md` | fakta + sumber + label |
| `01-research/storyboard.md` | rencana adegan per beat: SID, objek, aksi, peran; tiap beat wajib detail (benda, gerak, ilustrasi, bagian bergerak, kamera, objek sekitar) |
| `01-research/models.json` | model 3D open source + lisensi + sumber |
| `01-research/spelling.json` | istilah yang sering salah dibaca TTS |
| `01-research/caption.txt` | caption + hashtag untuk posting |

## File kontrak produksi (dibuat `run.py --new`)

| File | Isi | Sumber |
|---|---|---|
| `CHECKPOINTS.md` | checklist Gate 0–4 untuk produksi ini | `template/CHECKPOINTS.md.example` |
| `report.md` | laporan produksi | `template/report.md.example` |
| `job.env` | satu sumber angka: `FPS`, `TAIL`, `TARGET_DUR`, `CAPTION_*`, `BRAND_GUARD`, `SFX_DEFAULT`, `SPP`; `FRAMES`/`RENDER_FRAMES` dihitung `jobcfg.py` | `template/job.env.example` |
| `02-blender/scene.py` | scene minimal produksi | `template/02-blender/scene.py.example` |
| `05-overlay/build.py` | konten overlay minimal | `template/05-overlay/build.py.example` |
| `01-research/labels.json` | label + kata anchor | `template/01-research/labels.json.example` |
| `01-research/storyboard.md` | rencana adegan per beat | `template/01-research/storyboard.md.example` |

`SFX_DEFAULT=1` berarti finalisasi menulis `05-overlay/music.json` berisi
tick label + thump punchline kalau file itu belum ada. Aset SFX disalin dari
`template/05-overlay/assets/sfx/` (lokal, gitignored); lisensi dan sumbernya
ada di README folder itu.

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
`RENDER_FRAMES`, `SPP`) dan mencari root repo sendiri (naik ke atas sampai
menemukan `scripts/`), jadi bisa dijalankan dari folder mana pun di dalam repo.
`FRAMES` adalah jumlah frame video; scene merender `RENDER_FRAMES` = `FRAMES+1`
karena frame guard terakhir harus sama dengan frame 1 dan tidak diencode.

## Model 3D open source

`01-research/models.json` sudah ada (kosong) di produksi baru. Isi dengan model
open source sebelum menulis scene; file diunduh ke
`02-blender/assets/models/<id>/` dan tidak di-commit.

```bash
python scripts/model_kit.py -p production/<slug> \
  tambah-polyhaven vintage_electric_kettle --id kettle
python scripts/model_kit.py -p production/<slug> siapkan
```

Di `02-blender/scene.py`:

```python
ref = kit.model("kettle", location=(0, 0, 0), size=2.0)
```

Lisensi yang diterima: CC0, CC BY, Public Domain. Caption final otomatis
mendapat blok kredit. Detail: `docs/MODEL3D.md`. Jangan memakai kata brand
terlarang di naskah, caption, label, dan cover; template baru memakai
`BRAND_GUARD=1` untuk menolaknya.

Sejak **P2-7**, keduanya bertumpuk di kit bersama:

| Kit | Isi |
|---|---|
| `scripts/scene_kit.py` | material, primitif, kamera/tracking, lampu, visibilitas shot, setup render, mode scene (`build/blend/none/still/list/anim`), dump `qa_scene.py` |
| `scripts/overlay_kit.py` | `safe_area`, `text_card` (title + description), `chip_row` metalik, `stat_counter`, `progress_bar` di atas `overlay_engine` |

Mesin overlay (`buat_chunks`, `caption_html`, `Timeline`, `label_clips`,
`css_dasar`, `dokumen_html`) tetap di `scripts/overlay_engine.py`; kit tidak
menyalin caption karaoke atau timeline. Caption tetap karaoke, maks **6 kata /
34 karakter** per blok. Setiap produksi wajib punya `05-overlay/build.py`;
kalau tidak ada, build gagal dengan pesan jelas.


Batas keras yang tidak boleh dilanggar: durasi final **58–62 detik**
(hard fail >65 detik) dan naskah **150–158 kata** (hard fail >165 kata).

File yang di-commit per produksi hanya sumber: naskah, riset, caption,
`words.json`, `script.json`, scene (`02-blender/scene.py`), konten overlay
(`05-overlay/build.py`), hasil `05-overlay/index.html`, `CHECKPOINTS.md`,
dan laporan. Audio, frame, `.blend`, video, cover, dan `06-output/` di-ignore
karena bisa dibuat ulang; `06-output/judge/*.json` tetap di-commit sebagai
artefak keputusan kalau ada.

`CHECKPOINTS.md` disalin dari template dan dipakai `run.py --pause` untuk
menampilkan checklist Gate 0–4. Isi tanda tangan setelah manusia benar-benar
memeriksa; jangan mengklaim gate lulus tanpa manusia.

Script pipeline bersama ada di `../../scripts/`, bukan di folder ini.
