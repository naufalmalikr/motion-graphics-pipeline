# Template produksi

Folder ini adalah kerangka satu video. Jangan diedit langsung kalau hanya
mau membuat video baru — salin dulu lewat:

```bash
python run.py new judul-video-baru
```

Atau salin manual:

```bash
cp -r template production/judul-video-baru
cd production/judul-video-baru/01-riset
mv naskah.txt.example naskah.txt
mv fakta.md.example fakta.md
mv caption.txt.example caption.txt
mv ../../laporan.md.example ../../laporan.md 2>/dev/null || true
```

Yang perlu diisi sebelum menjalankan pipeline:

| File | Isi |
|---|---|
| `01-riset/naskah.txt` | naskah 95–160 kata |
| `01-riset/fakta.md` | fakta + sumber + label |
| `01-riset/ejaan.json` | istilah yang sering salah dibaca TTS |
| `01-riset/caption.txt` | caption + hashtag untuk posting |

File yang di-commit per produksi hanya sumber: naskah, riset, caption,
`words.json`, script overlay (`05-overlay/index.html`), dan laporan.
Audio, frame, `.blend`, video, dan cover di-ignore karena bisa dibuat ulang.

Script pipeline bersama ada di `../../scripts/`, bukan di folder ini.
