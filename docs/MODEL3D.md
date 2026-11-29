# Model 3D open source

Tujuan: benda utama di scene diambil dari model open source yang sudah punya
bentuk, material, dan tekstur. Primitif hanya untuk set (lantai, meja, bidang),
teks 3D, dan elemen grafis. Ini bukan aturan estetika; ini aturan lisensi dan
kualitas: model hasil script sering terlihat seperti kubus, dan aset pihak
ketiga wajib dikreditkan.

## Alur

1. Cari model di sumber berlisensi jelas (lihat daftar di bawah).
2. Tambahkan entri ke `01-research/models.json` (atau lewat
   `tambah-polyhaven`).
3. Jalankan `siapkan` untuk mengunduh ke `02-blender/assets/models/<id>/`.
4. Di `02-blender/scene.py`, panggil `kit.model("<id>", ...)`.
5. Finalisasi menambahkan blok kredit ke `06-output/caption.txt`.

```bash
python scripts/model_kit.py -p production/<slug> tambah-polyhaven <slug> --id <id>
python scripts/model_kit.py -p production/<slug> validasi
python scripts/model_kit.py -p production/<slug> siapkan
blender -b --python production/<slug>/02-blender/scene.py
python scripts/model_kit.py -p production/<slug> kredit \
  --caption production/<slug>/06-output/caption.txt
```

`run.py` menjalankan `siapkan` otomatis sebelum tahap 3 kalau manifest berisi
model. `06_finalize.sh` menulis kredit otomatis. Perintah manual di atas untuk
menguji atau memperbarui satu bagian saja.

## Schema `01-research/models.json`

```json
{
  "schema": 1,
  "models": [
    {
      "id": "kettle",
      "title": "Vintage Electric Kettle",
      "author": "SV Garip",
      "license": "CC0-1.0",
      "source": "https://polyhaven.com/a/vintage_electric_kettle",
      "url": "https://dl.polyhaven.org/file/ph-assets/Models/gltf/1k/vintage_electric_kettle/vintage_electric_kettle_1k.gltf",
      "file": "vintage_electric_kettle_1k.gltf",
      "includes": {
        "vintage_electric_kettle.bin": "https://dl.polyhaven.org/file/ph-assets/Models/gltf/4k/vintage_electric_kettle/vintage_electric_kettle.bin",
        "textures/vintage_electric_kettle_diff_1k.jpg": "https://dl.polyhaven.org/file/ph-assets/Models/jpg/1k/vintage_electric_kettle/vintage_electric_kettle_diff_1k.jpg"
      },
      "changes": "Diskalakan dan ditempatkan untuk komposisi film.",
      "usage": "Badan ketel di shot 1–3.",
      "credit": true
    }
  ]
}
```

| Field | Wajib | Arti |
|---|---|---|
| `id` | ya | Nama pendek unik; huruf/angka/`.`/`_`/`-`. |
| `title` | ya | Judul aset di halaman sumber. |
| `author` | ya | Nama pembuat/penulis aset. |
| `license` | ya | `CC0-1.0`, `CC-BY-4.0`, `CC-BY-3.0`, `CC-BY-2.5`, atau `PUBLIC-DOMAIN`. |
| `source` | ya | URL halaman aset (bukan file langsung). |
| `url` | ya | URL file utama (`https://`, `file://`, atau `local:` untuk uji). |
| `file` | tidak | Nama file di cache; default dari basename URL. |
| `sha256` / `md5` | tidak | Checksum file utama; sangat dianjurkan. |
| `includes` | tidak | File pendamping glTF/OBJ: `{path: url}`. |
| `changes` | tidak | Perubahan yang dilakukan; dipakai di atribusi. |
| `usage` | tidak | Catatan pemakaian di scene/laporan. |
| `credit` | tidak | Default `true`. CC BY tidak boleh `false`. |

`local:` berarti path relatif ke folder produksi, mis.
`local:02-blender/assets/models/kettle/kettle.glb`. Cocok untuk aset yang
sudah diunduh manual dari arsip zip. File tetap disalin ke cache.

## Lisensi

| Lisensi | Atribusi | Boleh diubah | Catatan |
|---|---:|---:|---|
| CC0 1.0 | tidak wajib | ya | Pipeline tetap menulis kredit. |
| CC BY 4.0/3.0/2.5 | wajib | ya | Wajib sebut perubahan. |
| Public Domain | tidak wajib | ya | NASA, Smithsonian, dsb. |
| CC BY-SA | wajib | ya | **Ditolak**: share-alike membingungkan untuk video. |
| CC BY-NC | wajib | ya | **Ditolak**: kanal bisa dimonetisasi. |
| CC BY-ND | wajib | tidak | **Ditolak**: scene mengubah skala/potongan. |
| Tanpa lisensi jelas | — | — | **Ditolak**. |

Sumber yang lazim:

- **Poly Haven** — CC0, model + tekstur, API stabil.
- **ambientCG** — CC0, tekstur dan beberapa model.
- **Kenney** — CC0, kit game/low-poly.
- **Quaternius** — CC0, low-poly.
- **Poly Pizza** — campuran CC0/CC BY; cek per aset.
- **Smithsonian Open Access** — CC0.
- **NASA 3D Resources** — public domain (cek notis per aset).
- **Google Scanned Objects** — CC BY 4.0; wajib atribusi.

Jangan mengandalkan mesin pencari. Buka halaman aset, baca lisensinya, dan
simpan URL halaman itu di `source`. Kalau lisensi berubah di sumber, manifest
tetap catatan yang bisa diaudit.

## Impor di Blender

```python
ref = kit.model("kettle", location=(0, 0, 0), size=2.0)
# size = panjang sisi terpanjang; rotation dalam radian; align base/center/none
kit.visibilitas(ref.semua, [(0.0, 12.0)], ktx.frame_end, ktx.durasi)
```

Yang dilakukan `kit.model()`:

- impor GLB/glTF/OBJ/FBX/STL/USD dari cache;
- buang kamera/lampu bawaan model supaya tidak mengubah lighting produksi;
- hitung bounding box, pusatkan XY, taruh alas di z=0 (`align="base"`);
- skala ke `size`, rotasi, dan taruh di `location`;
- pertahankan material/tekstur asli kecuali `material=` diberikan;
- catat `id/title/author/license/source` di root dan dump scene.

Untuk cutaway, terapkan boolean ke mesh model seperti objek biasa. Untuk
animasi bagian, cari object name di `ref.objects` atau `bpy.data.objects`.

## Kredit di caption

Contoh blok yang ditulis otomatis:

```text
Kredit model 3D:
- "Vintage Electric Kettle" oleh SV Garip. Lisensi: CC0 1.0 (https://creativecommons.org/publicdomain/zero/1.0/). Sumber: https://polyhaven.com/a/vintage_electric_kettle. Diubah: Diskalakan dan ditempatkan untuk komposisi film.
```

Blok disisipkan sebelum baris hashtag. Kalau caption sudah memuat
`Kredit model 3D:`, blok tidak diduplikasi. `06-output/model-credits.txt`
disimpan sebagai salinan audit.

## Jebakan

| Gejala | Penyebab / solusi |
|---|---|
| `Model ... tidak ada di manifest` | `id` salah atau `models.json` belum diisi. |
| `belum ada di cache` | Jalankan `model_kit.py ... siapkan` (butuh internet). |
| Tekstur pink/hitam | `includes` glTF belum lengkap; tambahkan `textures/*` dan `.bin`. |
| Model raksasa/kecil | `size` adalah panjang terpanjang, bukan skala mentah. |
| Model miring | Rotasi glTF Y-up sudah ditangani importer; cek `rotation` manual. |
| Model menutupi layar | Kamera orthographic; turunkan `size` atau geser `location`. |
| Checksum gagal | File sumber berubah; perbarui `sha256`/`md5` setelah verifikasi. |
| Lisensi ditolak | Ganti aset; jangan memaksa NC/ND/SA. |
| Caption tidak berubah | Tidak ada model dengan `credit: true`, atau blok sudah ada. |

Model cache **tidak di-commit**. `scene.blend` yang disimpan mengacu ke file
cache; kalau cache dihapus, build ulang scene (`.blend` memang regenerable).
