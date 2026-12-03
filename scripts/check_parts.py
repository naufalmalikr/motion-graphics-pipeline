#!/usr/bin/env python3
"""check_parts.py — validate the Blender → Three.js contract (parts ↔ GLB).

The GLB is the only thing Blender hands to the renderer. If a mesh is renamed,
the runtime silently loses that part and a shot renders without it; that was
the most expensive failure mode in the POC. This validator makes the contract
explicit and cheap to check without Blender or Chrome.

It reads the GLB container directly (12-byte header + the first chunk with
type `0x4E4F534A` = "JSON"), so it needs nothing beyond the stdlib.

Checks:

1. `parts.json` exists, parses, `schema == 1`, and its `glb` resolves next to
   the file.
2. Every `required` name and every `objects` name exists in the GLB node list;
   node names are unique.
3. Object names match `^[A-Z][A-Za-z0-9_]*$`.
4. No orphan in either direction: every mesh node appears in `objects` and
   every `objects` key exists in the GLB. Nodes that carry no mesh and are not
   listed are transform parents (empties, armature roots) and are ignored.
5. `pivot` and every `anchors` value are finite and inside the bbox ±1 mm.
6. `bbox` has min ≤ max on every axis.
7. `role == "morph"` has at least one morph target, and every name in
   `morph_targets` exists in `mesh.extras.targetNames`. When the GLB omits
   `targetNames`, only the count is compared and a WARN is reported.
8. `shape_keys` and `morph_targets` lengths agree when both are non-empty.

Usage:

    python scripts/check_parts.py --production production/<slug>
    python scripts/check_parts.py --parts <path> --glb <path>
    python scripts/check_parts.py ... --json

Exit 1 on any FAIL. With `--production` the report is written to
`06-output/qa/parts.json`.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import struct
import sys
from pathlib import Path

try:  # imported as `scripts.check_parts` (unit tests)
    from scripts import prodpaths
except ImportError:  # run directly: python scripts/check_parts.py
    import prodpaths

NAME_PATTERN = re.compile(r"^[A-Z][A-Za-z0-9_]*$")
ROLES = ("hide", "ghost", "static", "morph")
BBOX_TOLERANCE = 0.001  # 1 mm of slack for float round-trips

GLB_MAGIC = b"glTF"
GLB_VERSION = 2
CHUNK_JSON = 0x4E4F534A


# ============================================================
# GLB reading
# ============================================================
def read_gltf_json(path) -> dict:
    """Return the JSON chunk of a binary glTF file.

    The container is: 12-byte header (magic, version, length) followed by
    chunks of (length, type, data). The first chunk must be the JSON chunk.
    """
    data = Path(path).read_bytes()
    if len(data) < 12:
        raise ValueError(f"{path}: too short to be a GLB ({len(data)} bytes)")
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != GLB_MAGIC:
        raise ValueError(f"{path}: not a GLB (magic {magic!r})")
    if version != GLB_VERSION:
        raise ValueError(
            f"{path}: GLB version {version}, expected {GLB_VERSION}"
        )
    if length != len(data):
        raise ValueError(
            f"{path}: header says {length} bytes, file has {len(data)}"
        )
    offset = 12
    while offset + 8 <= len(data):
        chunk_len, chunk_type = struct.unpack_from("<II", data, offset)
        offset += 8
        chunk = data[offset:offset + chunk_len]
        offset += chunk_len
        if chunk_type == CHUNK_JSON:
            try:
                text = chunk.rstrip(b" \x00").decode("utf-8")
                return json.loads(text)
            except (UnicodeDecodeError, json.JSONDecodeError) as err:
                raise ValueError(
                    f"{path}: invalid GLB JSON chunk: {err}"
                ) from err
    raise ValueError(f"{path}: no JSON chunk found")


# ============================================================
# Pure validation
# ============================================================
def _result(check_id: str, name: str, status: str, detail: str) -> dict:
    return {"id": check_id, "name": name, "status": status, "detail": detail}


def _nodes(glb: dict) -> list[dict]:
    nodes = glb.get("nodes")
    return nodes if isinstance(nodes, list) else []


def _mesh_of(glb: dict, node: dict) -> dict:
    """The glTF mesh behind a node ({} for a transform-only node)."""
    index = node.get("mesh")
    meshes = glb.get("meshes")
    if not isinstance(index, int) or not isinstance(meshes, list):
        return {}
    if not 0 <= index < len(meshes):
        return {}
    mesh = meshes[index]
    return mesh if isinstance(mesh, dict) else {}


def _morph_count(mesh: dict) -> int:
    count = 0
    for primitive in mesh.get("primitives") or []:
        targets = primitive.get("targets")
        if isinstance(targets, list):
            count = max(count, len(targets))
    return count


def _morph_names(mesh: dict) -> list[str] | None:
    """`mesh.extras.targetNames`; None when the exporter omitted it."""
    extras = mesh.get("extras")
    if not isinstance(extras, dict):
        return None
    names = extras.get("targetNames")
    if isinstance(names, list):
        return [str(n) for n in names]
    return None


def _finite(value) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(float(value)))


def _point(value) -> bool:
    return (isinstance(value, (list, tuple)) and len(value) == 3
            and all(_finite(v) for v in value))


def _inside(point, bbox, tolerance: float = BBOX_TOLERANCE) -> bool:
    return all(float(bbox[0][i]) - tolerance <= float(point[i])
               <= float(bbox[1][i]) + tolerance for i in range(3))


def _node_matrix(node: dict):
    """Node local matrix (4x4 row-major) from matrix/TRS, or None if unusable.

    glTF stores `matrix` column-major. TRS is composed T * R * S, which is the
    order the exporter uses for these objects.
    """
    m = node.get("matrix")
    if isinstance(m, list) and len(m) == 16 and all(_finite(v) for v in m):
        # column-major -> rows
        return [[float(m[c * 4 + r]) for c in range(4)] for r in range(4)]

    t = _node_translation(node)
    r = node.get("rotation") or [0.0, 0.0, 0.0, 1.0]
    s = node.get("scale") or [1.0, 1.0, 1.0]
    if not (isinstance(r, list) and len(r) == 4 and all(_finite(v) for v in r)):
        return None
    if not (isinstance(s, list) and len(s) == 3 and all(_finite(v) for v in s)):
        return None
    x, y, z, w = (float(v) for v in r)
    sx, sy, sz = (float(v) for v in s)
    # Rotation matrix from quaternion, then scale each basis column.
    rot = [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]
    return [
        [rot[0][0] * sx, rot[0][1] * sy, rot[0][2] * sz, t[0]],
        [rot[1][0] * sx, rot[1][1] * sy, rot[1][2] * sz, t[1]],
        [rot[2][0] * sx, rot[2][1] * sy, rot[2][2] * sz, t[2]],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _transform_aabb(lo, hi, matrix):
    """World AABB of a local AABB after an affine transform (8 corners)."""
    corners = []
    for cx in (lo[0], hi[0]):
        for cy in (lo[1], hi[1]):
            for cz in (lo[2], hi[2]):
                corners.append([
                    matrix[r][0] * cx + matrix[r][1] * cy
                    + matrix[r][2] * cz + matrix[r][3]
                    for r in range(3)
                ])
    return (
        [min(c[i] for c in corners) for i in range(3)],
        [max(c[i] for c in corners) for i in range(3)],
    )


def _node_translation(node: dict) -> list[float]:
    """Node translation (glTF default [0,0,0]).

    The exporter writes each object's pivot as its node translation and bakes
    the mesh vertices relative to it.
    """
    t = node.get("translation")
    if isinstance(t, list) and len(t) == 3 and all(_finite(v) for v in t):
        return [float(v) for v in t]
    return [0.0, 0.0, 0.0]


def _has_rotation_or_scale(node: dict) -> bool:
    for key in ("rotation", "scale", "matrix"):
        value = node.get(key)
        if key == "scale" and value == [1, 1, 1]:
            continue
        if key == "rotation" and value == [0, 0, 0, 1]:
            continue
        if value is not None:
            return True
    return False


def _mesh_local_bbox(glb: dict, mesh: dict):
    """Local-space AABB from every POSITION accessor min/max, or None.

    The accessor min/max are written by the exporter, not computed here, so
    this is a second independent statement of the geometry: if parts.json
    disagrees with it, one of the two is lying.
    """
    accessors = glb.get("accessors")
    if not isinstance(accessors, list):
        return None
    lo = [math.inf, math.inf, math.inf]
    hi = [-math.inf, -math.inf, -math.inf]
    found = False
    for primitive in mesh.get("primitives") or []:
        attributes = primitive.get("attributes") or {}
        index = attributes.get("POSITION")
        if not isinstance(index, int) or not 0 <= index < len(accessors):
            continue
        acc = accessors[index]
        acc_min, acc_max = acc.get("min"), acc.get("max")
        if not (_point(acc_min) and _point(acc_max)):
            continue
        found = True
        for i in range(3):
            lo[i] = min(lo[i], float(acc_min[i]))
            hi[i] = max(hi[i], float(acc_max[i]))
    return (lo, hi) if found else None


def validate(parts: dict, glb: dict) -> list[dict]:
    """Validate a parsed parts.json against a parsed GLB. No I/O."""
    results: list[dict] = []

    def add(check_id, name, status, detail):
        results.append(_result(check_id, name, status, detail))

    # --- schema -------------------------------------------------
    if not isinstance(parts, dict):
        add("schema", "parts.json is an object", "FAIL",
            f"got {type(parts).__name__}")
        return results
    if parts.get("schema") != 1:
        add("schema", "parts.schema == 1", "FAIL",
            f"got {parts.get('schema')!r}")
    else:
        add("schema", "parts.schema == 1", "PASS", "schema 1")

    glb_rel = parts.get("glb")
    if not isinstance(glb_rel, str) or not glb_rel:
        add("glb_field", "parts.glb is a relative path", "FAIL",
            f"got {glb_rel!r}")
    else:
        add("glb_field", "parts.glb is a relative path", "PASS", glb_rel)

    objects = parts.get("objects")
    if not isinstance(objects, dict):
        add("objects", "parts.objects is an object", "FAIL",
            f"got {type(objects).__name__}")
        return results
    required = parts.get("required", [])
    if not isinstance(required, list):
        add("required", "parts.required is a list", "FAIL",
            f"got {type(required).__name__}")
        required = []
    elif not required:
        # An empty list makes the four checks below vacuous: they all report
        # PASS over zero names. author_kit always writes at least one required
        # part, so an empty list means the contract was never stated.
        add("required", "parts.required is not empty", "FAIL",
            "no required parts listed; the name/mesh checks would check nothing")

    # --- node names ---------------------------------------------
    nodes = _nodes(glb)
    node_names = [str(n.get("name", "")) for n in nodes]
    mesh_nodes = {str(n.get("name", "")): n for n in nodes
                  if isinstance(n.get("mesh"), int)}

    duplicates = sorted({n for n in node_names
                         if n and node_names.count(n) > 1})
    add("nodes_unique", "GLB node names are unique",
        "FAIL" if duplicates else "PASS",
        f"duplicated: {', '.join(duplicates)}" if duplicates
        else f"{len(node_names)} nodes")

    missing_required = [str(n) for n in required if str(n) not in node_names]
    add("nodes_required", "every required name exists in the GLB",
        "FAIL" if missing_required else "PASS",
        f"missing: {', '.join(missing_required)}"
        if missing_required else f"{len(required)} required name(s)")

    non_mesh_required = [str(n) for n in required
                         if str(n) in node_names and str(n) not in mesh_nodes]
    add("required_mesh", "every required name is a mesh node",
        "FAIL" if non_mesh_required else "PASS",
        f"not meshes: {', '.join(non_mesh_required)}" if non_mesh_required
        else "all required names are meshes")

    missing_objects = [n for n in objects if n not in node_names]
    add("nodes_objects", "every parts object exists in the GLB",
        "FAIL" if missing_objects else "PASS",
        f"missing: {', '.join(missing_objects)}" if missing_objects
        else f"{len(objects)} object(s)")

    non_mesh_objects = [n for n in objects
                        if n in node_names and n not in mesh_nodes]
    add("objects_mesh", "every parts object is a mesh node",
        "FAIL" if non_mesh_objects else "PASS",
        f"not meshes: {', '.join(non_mesh_objects)}" if non_mesh_objects
        else "all listed objects are meshes")

    orphans = sorted(set(mesh_nodes) - set(objects))
    add("nodes_orphans", "every GLB mesh node is listed in parts.objects",
        "FAIL" if orphans else "PASS",
        f"unlisted mesh nodes: {', '.join(orphans)}" if orphans
        else "no orphan mesh nodes")

    unexpected = sorted(set(objects) - set(mesh_nodes))
    add("objects_orphans", "every parts object is a GLB mesh node",
        "FAIL" if unexpected else "PASS",
        f"non-mesh or missing: {', '.join(unexpected)}" if unexpected
        else "no unbacked parts objects")

    # --- name pattern -------------------------------------------
    bad_names = sorted(
        {str(n) for n in [*objects, *required]
         if not NAME_PATTERN.match(str(n))}
    )
    add("names_pattern", "names match ^[A-Z][A-Za-z0-9_]*$",
        "FAIL" if bad_names else "PASS",
        f"bad names: {', '.join(bad_names)}" if bad_names
        else f"{len(objects)} name(s) valid")

    # --- bbox + pivot + anchors ---------------------------------
    node_by_name = {str(n.get("name")): n for n in _nodes(glb)
                    if isinstance(n, dict) and n.get("name")}
    for name, entry in objects.items():
        name = str(name)
        if not isinstance(entry, dict):
            add(f"entry:{name}", f"{name}: object entry", "FAIL",
                f"got {type(entry).__name__}")
            continue

        role = entry.get("role", "static")
        if role not in ROLES:
            add(f"role:{name}", f"{name}: role", "FAIL",
                f"unknown role {role!r}")
        else:
            add(f"role:{name}", f"{name}: role", "PASS", role)

        bbox = entry.get("bbox")
        bbox_ok = (isinstance(bbox, list) and len(bbox) == 2
                   and all(_point(corner) for corner in bbox))
        if not bbox_ok:
            add(f"bbox:{name}", f"{name}: bbox is two finite points", "FAIL",
                f"got {bbox!r}")
        elif any(float(bbox[0][i]) > float(bbox[1][i]) for i in range(3)):
            add(f"bbox:{name}", f"{name}: bbox min <= max", "FAIL",
                f"min {bbox[0]} > max {bbox[1]}")
        else:
            add(f"bbox:{name}", f"{name}: bbox min <= max", "PASS",
                f"min {bbox[0]} max {bbox[1]}")

        # --- bbox provenance: does the claimed bbox match the GLB geometry?
        # Without this, a parts.json that consistently fabricates bbox+pivot
        # passes: the pivot is "inside" a box that describes nothing.
        node = node_by_name.get(name)
        matrix = None
        if node is None or not isinstance(node, dict):
            add(f"bbox_glb:{name}", f"{name}: bbox matches GLB geometry",
                "WARN", "no node with this name in the GLB")
        elif not bbox_ok:
            add(f"bbox_glb:{name}", f"{name}: bbox matches GLB geometry",
                "WARN", "claimed bbox is invalid, cannot compare")
        elif (matrix := _node_matrix(node)) is None:
            add(f"bbox_glb:{name}", f"{name}: bbox matches GLB geometry",
                "WARN", "node TRS/matrix is unusable")
        else:
            local = _mesh_local_bbox(glb, _mesh_of(glb, node))
            if local is None:
                add(f"bbox_glb:{name}", f"{name}: bbox matches GLB geometry",
                    "WARN", "GLB primitive has no POSITION min/max")
            else:
                alo, ahi = _transform_aabb(local[0], local[1], matrix)
                clo, chi = bbox[0], bbox[1]
                # Compare against the tolerance the pivot check already uses,
                # scaled by the object's own size so a 1 cm part is not held to
                # the same absolute slack as a 2 m cabinet.
                size = max(ahi[i] - alo[i] for i in range(3))
                tol = max(BBOX_TOLERANCE, size * 0.002)
                worst = max(
                    max(abs(float(clo[i]) - alo[i]), abs(float(chi[i]) - ahi[i]))
                    for i in range(3)
                )
                if worst <= tol:
                    add(f"bbox_glb:{name}",
                        f"{name}: bbox matches GLB geometry", "PASS",
                        f"max delta {worst:.6f} m <= {tol:.6f} m")
                else:
                    add(f"bbox_glb:{name}",
                        f"{name}: bbox matches GLB geometry", "FAIL",
                        f"parts.json bbox is off by {worst:.4f} m (>{tol:.4f}); "
                        f"GLB says {[[round(v, 4) for v in alo], [round(v, 4) for v in ahi]]}")

        pivot = entry.get("pivot")
        if not _point(pivot):
            add(f"pivot:{name}", f"{name}: pivot is finite", "FAIL",
                f"not three finite floats: {pivot!r}")
        elif not bbox_ok:
            add(f"pivot:{name}", f"{name}: pivot inside bbox", "FAIL",
                "bbox is invalid")
        elif _inside(pivot, bbox):
            add(f"pivot:{name}", f"{name}: pivot inside bbox", "PASS",
                f"{[round(float(v), 4) for v in pivot]}")
        else:
            add(f"pivot:{name}", f"{name}: pivot inside bbox", "FAIL",
                f"{pivot} outside {bbox} (+{BBOX_TOLERANCE} m)")

        anchors = entry.get("anchors", {})
        if not isinstance(anchors, dict):
            add(f"anchors:{name}", f"{name}: anchors is an object", "FAIL",
                f"got {type(anchors).__name__}")
            continue
        bad_anchor = [key for key, value in anchors.items()
                      if not _point(value) or not bbox_ok
                      or not _inside(value, bbox)]
        add(f"anchors:{name}", f"{name}: anchors finite and inside bbox",
            "FAIL" if bad_anchor else "PASS",
            f"bad: {', '.join(bad_anchor)}" if bad_anchor
            else f"{len(anchors)} anchor(s)")

        # --- morph targets --------------------------------------
        shape_keys = entry.get("shape_keys", [])
        morph_targets = entry.get("morph_targets", [])
        if not isinstance(shape_keys, list):
            shape_keys = []
        if not isinstance(morph_targets, list):
            morph_targets = []

        node = mesh_nodes.get(name)
        mesh = _mesh_of(glb, node) if node else {}
        count = _morph_count(mesh)
        names = _morph_names(mesh)

        if role == "morph" and count == 0:
            add(f"morph:{name}", f"{name}: morph role has a morph target",
                "FAIL", "mesh has 0 morph targets in the GLB")
        elif names is None:
            # Older exporters omit mesh.extras.targetNames. Compare counts so
            # the check is still meaningful, but a name mismatch cannot be
            # proven — say so instead of pretending this is a full pass.
            status = "PASS" if len(morph_targets) == count else "FAIL"
            detail = (f"GLB has no extras.targetNames; count "
                      f"{len(morph_targets)} listed vs {count} in GLB")
            if status == "PASS" and (role == "morph" or morph_targets):
                status = "WARN"
            add(f"morph:{name}", f"{name}: morph_targets exist in GLB",
                status, detail)
        else:
            missing = [t for t in morph_targets if t not in names]
            add(f"morph:{name}", f"{name}: morph_targets exist in GLB",
                "FAIL" if missing else "PASS",
                f"missing: {', '.join(map(str, missing))}" if missing
                else f"{len(morph_targets)} target(s): "
                     f"{', '.join(names) or '(none)'}")

        if shape_keys and morph_targets:
            add(f"keys:{name}", f"{name}: shape_keys and morph_targets agree",
                "PASS" if len(shape_keys) == len(morph_targets) else "FAIL",
                f"{len(shape_keys)} shape key(s) vs "
                f"{len(morph_targets)} morph target(s)")

    return results


# ============================================================
# CLI
# ============================================================
def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Validate parts.json against the exported GLB.",
    )
    p.add_argument("--production", metavar="DIR",
                   help="production folder (default MGP_PRODUCTION / cwd)")
    p.add_argument("--parts", metavar="PATH", help="explicit parts.json path")
    p.add_argument("--glb", metavar="PATH", help="explicit GLB path")
    p.add_argument("--json", action="store_true", help="print JSON to stdout")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.parts:
        root = None
        parts_path = Path(args.parts)
    else:
        root = (Path(args.production).resolve() if args.production
                else prodpaths.production_root())
        parts_path = root / "02-three" / "parts.json"
    if root is None and not args.glb:
        print("ERROR: --parts needs --glb (or use --production).",
              file=sys.stderr)
        return 2

    results: list[dict] = []

    def add(check_id, name, status, detail):
        results.append(_result(check_id, name, status, detail))

    parts = None
    if not parts_path.is_file():
        add("parts_exists", "parts.json exists", "FAIL", str(parts_path))
    else:
        try:
            parts = json.loads(parts_path.read_text(encoding="utf-8"))
            add("parts_exists", "parts.json exists", "PASS", str(parts_path))
        except (OSError, json.JSONDecodeError) as err:
            add("parts_exists", "parts.json parses", "FAIL", str(err))

    glb_path = Path(args.glb) if args.glb else None
    if glb_path is None and isinstance(parts, dict) and parts.get("glb"):
        glb_path = parts_path.parent / str(parts["glb"])

    glb = None
    if glb_path is None:
        add("glb_exists", "GLB path resolves", "FAIL", "no glb in parts.json")
    elif not glb_path.is_file():
        add("glb_exists", "GLB file exists", "FAIL", str(glb_path))
    else:
        try:
            glb = read_gltf_json(glb_path)
            size = glb_path.stat().st_size
            add("glb_exists", "GLB file exists", "PASS",
                f"{glb_path} ({size} bytes)")
        except (OSError, ValueError) as err:
            add("glb_exists", "GLB parses", "FAIL", str(err))

    if isinstance(parts, dict) and isinstance(glb, dict):
        results.extend(validate(parts, glb))

    fails = [r for r in results if r["status"] == "FAIL"]
    warns = [r for r in results if r["status"] == "WARN"]
    report = {
        "ok": not fails,
        "parts": str(parts_path),
        "glb": str(glb_path) if glb_path else None,
        "counts": {"pass": len(results) - len(fails) - len(warns),
                   "warn": len(warns), "fail": len(fails)},
        "checks": results,
    }

    if root is not None:
        out = root / "06-output" / "qa" / "parts.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
    else:
        out = None

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        label = root.name if root else parts_path.parent.name
        print(f"=== parts contract: {label} ===")
        for item in results:
            print(f"{item['status']:<4} {item['id']:<20} {item['detail']}")
        print(f"summary: {report['counts']['pass']} pass, "
              f"{report['counts']['warn']} warn, "
              f"{report['counts']['fail']} fail")
        print(f"verdict: {'PASS' if not fails else 'FAIL'}")
        if out is not None:
            print(f"report: {out}")

    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
