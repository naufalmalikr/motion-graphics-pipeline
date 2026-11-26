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
`SCENE`/`OVERLAY` menunjuk file per produksi yang belum ada sampai **P1-2**;
selama file itu tidak ada, `run.py` memakai script bersama di `scripts/`.

Batas keras yang tidak boleh dilanggar: durasi final **58–62 detik**
(hard fail >65 detik) dan naskah **115–135 kata** (hard fail >150 kata).

File yang di-commit per produksi hanya sumber: naskah, riset, caption,
`words.json`, script overlay (`05-overlay/index.html`), `TITIK_PERIKSA.md`
(setelah P0-2), dan laporan. Audio, frame, `.blend`, video, cover, dan
`06-output/` di-ignore karena bisa dibuat ulang.

`TITIK_PERIKSA.md` disalin dari template dan dipakai `run.py --pause` untuk
menampilkan checklist Gate 0–4. Isi tanda tangan setelah manusia benar-benar
memeriksa; jangan mengklaim gate lulus tanpa manusia.

Script pipeline bersama ada di `../../scripts/`, bukan di folder ini.
