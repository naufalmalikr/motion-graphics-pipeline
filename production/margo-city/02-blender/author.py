"""Author stage for margo-city: keep the user's finished GLB untouched.

The source model `02-blender/MARGO_MODEL.glb` is final and must not be edited.
This script only makes the derived pipeline copy:
- node names are capitalised to satisfy the parts.json contract
  (`^[A-Z][A-Za-z0-9_]*$`); geometry, materials, textures, transforms and mesh
  data are byte-identical;
- `02-three/parts.json` is generated from the GLB itself (bbox, pivots).

Run: blender -b --python 02-blender/author.py
"""

import json
import math
import struct
import sys
from pathlib import Path

FILE = Path(__file__).resolve()
PROD = FILE.parent.parent
SOURCE = PROD / "02-blender" / "MARGO_MODEL.glb"
OUT_GLB = PROD / "02-three" / "assets" / "scene.glb"
OUT_PARTS = PROD / "02-three" / "parts.json"

REQUIRED = [
    "Crown_collar",
    "Crown_rib_00",
    "Roundabout_plaza_2",
    "Front_forecourt",
    "Deck_slab",
    "Ext_box",
    "Hotel_tower",
    "Detos_main",
    "Terrain_base",
]

GLB_MAGIC = b"glTF"
CHUNK_JSON = 0x4E4F534A


def read_glb(path: Path):
    data = path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != GLB_MAGIC or version != 2 or length != len(data):
        raise SystemExit(f"ERROR: {path} is not a valid GLB v2")
    chunks = []
    offset = 12
    while offset + 8 <= len(data):
        chunk_len, chunk_type = struct.unpack_from("<II", data, offset)
        offset += 8
        chunks.append((chunk_type, data[offset:offset + chunk_len]))
        offset += chunk_len
    if not chunks or chunks[0][0] != CHUNK_JSON:
        raise SystemExit("ERROR: GLB has no JSON chunk")
    gltf = json.loads(chunks[0][1].rstrip(b" \x00").decode("utf-8"))
    return gltf, chunks[1:]


def write_glb(path: Path, gltf: dict, rest: list) -> None:
    raw = json.dumps(gltf, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    raw += b" " * ((4 - len(raw) % 4) % 4)
    chunks = [(CHUNK_JSON, raw), *rest]
    body = b"".join(struct.pack("<II", len(data), kind) + data for kind, data in chunks)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<4sII", GLB_MAGIC, 2, 12 + len(body)) + body)


def node_matrix(node: dict):
    m = node.get("matrix")
    if isinstance(m, list) and len(m) == 16:
        return [[float(m[c * 4 + r]) for c in range(4)] for r in range(4)]
    t = node.get("translation") or [0.0, 0.0, 0.0]
    r = node.get("rotation") or [0.0, 0.0, 0.0, 1.0]
    s = node.get("scale") or [1.0, 1.0, 1.0]
    x, y, z, w = (float(v) for v in r)
    sx, sy, sz = (float(v) for v in s)
    rot = [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]
    return [
        [rot[0][0] * sx, rot[0][1] * sy, rot[0][2] * sz, float(t[0])],
        [rot[1][0] * sx, rot[1][1] * sy, rot[1][2] * sz, float(t[1])],
        [rot[2][0] * sx, rot[2][1] * sy, rot[2][2] * sz, float(t[2])],
        [0.0, 0.0, 0.0, 1.0],
    ]


def transform_aabb(lo, hi, m):
    corners = [
        [m[r][0] * cx + m[r][1] * cy + m[r][2] * cz + m[r][3] for r in range(3)]
        for cx in (lo[0], hi[0]) for cy in (lo[1], hi[1]) for cz in (lo[2], hi[2])
    ]
    return (
        [round(min(c[i] for c in corners), 4) for i in range(3)],
        [round(max(c[i] for c in corners), 4) for i in range(3)],
    )


def mesh_bbox(gltf: dict, node: dict):
    meshes = gltf.get("meshes") or []
    accessors = gltf.get("accessors") or []
    idx = node.get("mesh")
    if not isinstance(idx, int) or not 0 <= idx < len(meshes):
        return None
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    found = False
    for prim in meshes[idx].get("primitives") or []:
        a = (prim.get("attributes") or {}).get("POSITION")
        if not isinstance(a, int) or not 0 <= a < len(accessors):
            continue
        acc = accessors[a]
        if "min" not in acc or "max" not in acc:
            continue
        found = True
        for i in range(3):
            lo[i] = min(lo[i], float(acc["min"][i]))
            hi[i] = max(hi[i], float(acc["max"][i]))
    return (lo, hi) if found else None


def main():
    if not SOURCE.is_file():
        raise SystemExit(f"ERROR: source model not found: {SOURCE}")
    gltf, rest = read_glb(SOURCE)
    nodes = gltf.get("nodes") or []
    used = set()
    for node in nodes:
        old = str(node.get("name", ""))
        new = old[:1].upper() + old[1:]
        if not new or not new[0].isupper() or not all(c.isalnum() or c == "_" for c in new):
            raise SystemExit(f"ERROR: cannot normalise node name {old!r} -> {new!r}")
        if new in used:
            raise SystemExit(f"ERROR: duplicate node name after normalisation: {new}")
        used.add(new)
        node["name"] = new

    objects = {}
    for node in nodes:
        if not isinstance(node.get("mesh"), int):
            continue
        name = node["name"]
        local = mesh_bbox(gltf, node)
        if local is None:
            raise SystemExit(f"ERROR: {name} has no POSITION min/max")
        lo, hi = transform_aabb(local[0], local[1], node_matrix(node))
        if any(lo[i] > hi[i] for i in range(3)):
            raise SystemExit(f"ERROR: bad bbox for {name}: {lo}..{hi}")
        pivot = [round((lo[i] + hi[i]) / 2, 4) for i in range(3)]
        objects[name] = {
            "role": "static",
            "pivot": pivot,
            "bbox": [lo, hi],
            "anchors": {},
            "morph_targets": [],
            "shape_keys": [],
        }

    missing = [n for n in REQUIRED if n not in objects]
    if missing:
        raise SystemExit(f"ERROR: required parts missing: {missing}")

    write_glb(OUT_GLB, gltf, rest)
    parts = {
        "schema": 1,
        "glb": "assets/scene.glb",
        "units": "m",
        "up": "Y",
        "front": "+Z",
        "required": REQUIRED,
        "objects": objects,
    }
    OUT_PARTS.write_text(json.dumps(parts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"[OK] {OUT_GLB.relative_to(PROD)} ({OUT_GLB.stat().st_size} bytes, {len(objects)} meshes)")
    print(f"[OK] {OUT_PARTS.relative_to(PROD)} ({OUT_PARTS.stat().st_size} bytes)")


main()
