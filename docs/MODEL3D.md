# Open-source 3D models

Goal: the main object in the scene comes from an open-source model that already
has shape, materials, and textures. Primitives are only for sets (floor, table,
planes), 3D text, and graphic elements. This is not an aesthetic rule; it is a
license and quality rule: script-generated models often look like cubes, and
third-party assets must be credited.

## Flow

1. Find a model from a clearly licensed source (see the list below).
2. Add an entry to `01-research/models.json` (or via
   `add-polyhaven`).
3. Run `prepare` to download it to `02-blender/assets/models/<id>/`.
4. In `02-blender/scene.py`, call `kit.model("<id>", ...)`.
5. Finalization adds the credit block to `06-output/caption.txt`.

```bash
python scripts/model_kit.py -p production/<slug> add-polyhaven <slug> --id <id>
python scripts/model_kit.py -p production/<slug> validate
python scripts/model_kit.py -p production/<slug> prepare
blender -b --python production/<slug>/02-blender/scene.py
python scripts/model_kit.py -p production/<slug> credit \
  --caption production/<slug>/06-output/caption.txt
```

`run.py` runs `prepare` automatically before stage 3 if the manifest contains
models. `06_finalize.sh` writes the credit automatically. The manual commands
above are for testing or updating only one part.

## `01-research/models.json` schema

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

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Short unique name; letters/digits/`.`/`_`/`-`. |
| `title` | yes | Asset title on the source page. |
| `author` | yes | Name of the asset creator/author. |
| `license` | yes | `CC0-1.0`, `CC-BY-4.0`, `CC-BY-3.0`, `CC-BY-2.5`, or `PUBLIC-DOMAIN`. |
| `source` | yes | Asset page URL (not the direct file). |
| `url` | yes | Main file URL (`https://`, `file://`, or `local:` for testing). |
| `file` | no | File name in the cache; defaults to the URL basename. |
| `sha256` / `md5` | no | Checksum of the main file; strongly recommended. |
| `includes` | no | Companion glTF/OBJ files: `{path: url}`. |
| `changes` | no | Changes made; used in attribution. |
| `usage` | no | Usage note in the scene/report. |
| `credit` | no | Default `true`. CC BY cannot be `false`. |

`local:` means a path relative to the production folder, e.g.
`local:02-blender/assets/models/kettle/kettle.glb`. Suitable for assets already
downloaded manually from a zip archive. The file is still copied to the cache.

## License

| License | Attribution | May be modified | Notes |
|---|---:|---:|---|
| CC0 1.0 | not required | yes | The pipeline still writes credit. |
| CC BY 4.0/3.0/2.5 | required | yes | Changes must be stated. |
| Public Domain | not required | yes | NASA, Smithsonian, etc. |
| CC BY-SA | required | yes | **Rejected**: share-alike is confusing for video. |
| CC BY-NC | required | yes | **Rejected**: the channel can be monetized. |
| CC BY-ND | required | no | **Rejected**: the scene changes scale/crops. |
| No clear license | — | — | **Rejected**. |

Common sources:

- **Poly Haven** — CC0, models + textures, stable API.
- **ambientCG** — CC0, textures and some models.
- **Kenney** — CC0, game/low-poly kits.
- **Quaternius** — CC0, low-poly.
- **Poly Pizza** — mix of CC0/CC BY; check per asset.
- **Smithsonian Open Access** — CC0.
- **NASA 3D Resources** — public domain (check the notice per asset).
- **Google Scanned Objects** — CC BY 4.0; attribution required.

Do not rely on search engines. Open the asset page, read its license, and save
that page URL in `source`. If the license changes at the source, the manifest is
still an auditable record.

## Import in Blender

```python
ref = kit.model("kettle", location=(0, 0, 0), size=2.0)
# size = longest side length; rotation in radians; align base/center/none
kit.visibility(ref.all, [(0.0, 12.0)], ktx.frame_end, ktx.duration)
```

What `kit.model()` does:

- imports GLB/glTF/OBJ/FBX/STL/USD from the cache;
- removes the model's built-in cameras/lights so they do not change the production lighting;
- computes the bounding box, centers XY, puts the base at z=0 (`align="base"`);
- scales to `size`, rotates, and places at `location`;
- keeps the original materials/textures unless `material=` is given;
- records `id/title/author/license/source` at the root and dumps the scene.

For a cutaway, apply a boolean to the model mesh like any other object. For part
animation, find the object name in `ref.objects` or `bpy.data.objects`.

## Credit in the caption

Example block written automatically:

```text
Kredit model 3D:
- "Vintage Electric Kettle" oleh SV Garip. Lisensi: CC0 1.0 (https://creativecommons.org/publicdomain/zero/1.0/). Sumber: https://polyhaven.com/a/vintage_electric_kettle. Diubah: Diskalakan dan ditempatkan untuk komposisi film.
```

The block is in Bahasa Indonesia because the posting caption is in Bahasa
Indonesia. The block is inserted before the hashtag line. If the caption already
contains `Kredit model 3D:`, the block is not duplicated.
`06-output/model-credits.txt` is saved as an audit copy.

## Pitfalls

| Symptom | Cause / fix |
|---|---|
| `Model ... tidak ada di ...` (model not in the manifest) | Wrong `id` or `models.json` not filled in. |
| `belum ada di cache` (not in the cache yet) | Run `model_kit.py ... prepare` (needs internet). |
| Pink/black textures | glTF `includes` is incomplete; add `textures/*` and `.bin`. |
| Model too large/small | `size` is the longest side, not a raw scale. |
| Tilted model | The importer already handles glTF Y-up rotation; check manual `rotation`. |
| Model covers the screen | Orthographic camera; lower `size` or shift `location`. |
| Checksum fails | The source file changed; update `sha256`/`md5` after verification. |
| License rejected | Replace the asset; do not force NC/ND/SA. |
| Caption unchanged | No model with `credit: true`, or the block already exists. |

The model cache is **not committed**. A saved `scene.blend` references the cache
files; if the cache is deleted, rebuild the scene (`.blend` is indeed
regenerable).
