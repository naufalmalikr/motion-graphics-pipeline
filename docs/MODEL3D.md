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
4. In `02-blender/author.py`, call `kit.model("<id>", ...)`; split/join it into
   named parts, set pivots, then export.
5. Finalization adds the credit block to `06-output/caption.txt`.

```bash
python scripts/model_kit.py -p production/<slug> add-polyhaven <slug> --id <id>
python scripts/model_kit.py -p production/<slug> validate
python scripts/model_kit.py -p production/<slug> prepare
blender -b --python production/<slug>/02-blender/author.py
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

## Import in Blender (authoring only)

Blender imports the model, makes it part of the one exported GLB, and stops.
Authoring uses the pipeline default **Blender 5.3.1+**; older versions are
rejected by the stage 3 preflight and by `author_kit` itself. There is no
camera, light, or render step: the plate is rendered later by Chrome + Three.js
from `02-three/parts.json`.

```python
ref = kit.model("kettle", location=(0, 0, 0), size=2.0)
# size = longest side length; rotation in radians; align base/center/none

# The imported node is usually one mesh with several materials. Split it into
# the parts a shot needs to move, and give each a stable name:
body = kit.join([o for o in kit.model_objects(ref) if "body" in o.name], "Kettle_Body")
kit.origin_to(body, kit.bbox_center(body))   # → the Three.js rotation pivot
```

What `kit.model()` does:

- imports GLB/glTF/OBJ/FBX/STL/USD from the cache;
- removes the model's built-in cameras/lights so they do not land in the GLB;
- computes the bounding box, centers XY, puts the base at z=0 (`align="base"`);
- scales to `size`, rotates, and places at `location`;
- keeps the original materials/textures unless `material=` is given;
- records `id/title/author/license/source` at the root and in the scene's
  `models_used_json` for the report.

For a cutaway, apply a boolean to the model mesh with `kit.cut(target, cutter)`.
For part animation, split the mesh by material, join it under a stable name, and
call `kit.origin_to` so the pivot sits inside the part. `kit.bake_modifiers()`
must run before `kit.shape_key()`: the glTF exporter cannot apply a modifier to
a mesh that already has shape keys.

## `02-three/parts.json` (produced by `author_kit.write_parts`)

Document *shape* only — the numbers below are illustrative, not a measurement:

```json
{
  "schema": 1,
  "glb": "assets/scene.glb",
  "units": "m",
  "up": "Y",
  "front": "+Z",
  "required": ["Unit_Body", "Unit_Fan"],
  "objects": {
    "Unit_Body": {
      "role": "static",
      "pivot": [0.0, 0.5, 0.0],
      "bbox": [[-1.0, 0.0, -1.0], [1.0, 1.0, 1.0]],
      "anchors": {"indoor": [0.0, 0.5, 1.0]},
      "morph_targets": [],
      "shape_keys": []
    }
  }
}
```

| Field | Meaning |
|---|---|
| `schema` | must be `1`; `check_parts.py` and the runtime read it. |
| `glb` | path to the GLB **relative to `02-three/`**; there is exactly one. |
| `units` / `up` / `front` | `m` / `Y` / `+Z`; the exporter converts Blender Z-up once. |
| `required` | mesh names the shots depend on; a missing name fails before the GLB is written. |
| `objects.<name>.role` | `hide`, `ghost`, `static`, or `morph` (`morph` needs ≥1 shape key). |
| `objects.<name>.pivot` | object origin in glTF space; must be inside the bbox (±1 mm). |
| `objects.<name>.bbox` | `[[min], [max]]` in glTF space. |
| `objects.<name>.anchors` | named points inside the bbox, e.g. `Unit_Body.indoor`. |
| `objects.<name>.morph_targets` / `shape_keys` | shape-key names; must match the GLB's morph targets. |

GLB contract: **one file**, named mesh nodes, **no animation**, no cameras or
lights, Y-up, metres, materials and textures preserved, shape keys exported as
morph targets. Names must match `^[A-Z][A-Za-z0-9_]*$` and must not depend on
import order.

`python scripts/check_parts.py --production production/<slug>` validates
`parts.json` against the GLB container directly (stdlib only): names unique and
present on both sides, no orphan mesh, bbox min ≤ max, pivot/anchors finite and
inside the bbox, morph names present. Exit 1 on any FAIL, report in
`06-output/qa/parts.json`. A renamed or missing pivot is the silent failure it
exists to catch: the shot would render without that part.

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
| `Model ... is not in the manifest` | Wrong `id` or `models.json` not filled in. |
| Cache entry missing | Run `model_kit.py ... prepare` (needs internet). |
| Pink/black textures | glTF `includes` is incomplete; add `textures/*` and `.bin`. |
| Model too large/small | `size` is the longest side, not a raw scale. |
| Tilted model | The importer already handles glTF Y-up rotation; check manual `rotation`. |
| Model covers the screen | Perspective camera at 26°; lower `size` or shift `location`. Remember `fill` is a fraction of **height**; width is only `fill × 0.5625` on a 9:16 plate. |
| Checksum fails | The source file changed; update `sha256`/`md5` after verification. |
| License rejected | Replace the asset; do not force NC/ND/SA. |
| Caption unchanged | No model with `credit: true`, or the block already exists. |
| Part missing in a shot | A renamed/unsplit node; `check_parts.py` reports the orphan or the missing `required` name. |
| Part rotates around the wrong point | Pivot outside the mesh (common for asset packs); call `kit.origin_to(part, kit.bbox_center(part))` after import. |
| Shape key has no effect | A modifier was applied after `shape_key()`; call `kit.bake_modifiers()` first. |

The model cache is **not committed**. `author.py` reads it at authoring time and
the imported geometry becomes part of `02-three/assets/scene.glb` (also not
committed, regenerated by stage 3); deleting the cache means re-running
`prepare` and stage 3.
