#!/usr/bin/env python3
"""author_kit.py — Blender authoring kit: geometry in, GLB + parts.json out.

Blender is no longer the plate renderer. It builds the shapes, materials,
object names, pivots, and shape keys, exports one GLB, and stops. Camera,
lights, animation, and rendering belong to the Three.js runtime (`02-three/`),
so this module deliberately has no camera/lamp/marker/visibility/render code.

The kit holds what every production shares:

- production configuration (`job.env` through `jobcfg.py`) and asset paths;
- Principled/emission materials and primitives;
- open-source model import from the `model_kit` cache;
- geometry ops (`join`, `cut`, `bevel`, `shape_key`, `origin_to`,
  `bake_modifiers`) and the GLB export;
- the `02-three/parts.json` contract (object roles, pivots, bboxes, anchors,
  morph targets) that `scripts/check_parts.py` and the Three.js runtime read.

Film content lives in `production/<slug>/02-blender/author.py`:

    from author_kit import run

    def build(kit, ctx):
        kit.world((0.85, 0.87, 0.90), 1.0)
        ...

    if __name__ == "__main__":
        run(build, __file__)

Authoring must not know narration timing. `ctx.duration` comes from
`jobcfg.DUR` (`OFFSET + words.dur + TAIL`) and exists only so the modeller can
size the set; `words.json` is not required and no frame is ever rendered here.
`02-three/timeline.json` owns shot timing (see `scripts/three_timeline.py`).

This module does **not** need Blender at import time: `bpy` is imported
optionally, and pure functions (repo discovery, axis conversion) can be tested
in unit tests without Blender. Functions that touch `bpy` raise a clear error
when run outside Blender.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

try:  # Blender provides bpy; unit tests/QA do not.
    import bpy
except ImportError:  # pragma: no cover - non-Blender path only
    bpy = None


MODE_AUTHOR = ("build", "none")

# Object roles understood by the Three.js runtime. Anything else is a typo
# that would silently lose a shot, so it is rejected at authoring time.
ROLES = ("hide", "ghost", "static", "morph")

# Name contract shared with check_parts.py: stable names that do not depend on
# import order (the POC's most expensive failure was a renamed part).
NAME_PATTERN = r"^[A-Z][A-Za-z0-9_]*$"


# ============================================================
# Pure functions (testable without Blender)
# ============================================================
def _need_bpy() -> None:
    if bpy is None:
        raise SystemExit(
            "ERROR: author_kit needs Blender (bpy). Run it via "
            "`blender -b --python <author.py>`."
        )


def _check_blender_version() -> None:
    """Fail fast when a directly invoked Blender is older than the pin.

    `run.py` checks `blender --version` before stage 3, but the documented
    direct command (`blender -b --python .../author.py`) skips that preflight.
    Keep both paths on the same minimum so a stale Blender cannot author a
    GLB with different exporter/bpy behaviour.
    """
    from blender_version import MIN_VERSION, MIN_VERSION_TEXT, version_text

    running = tuple(int(part) for part in bpy.app.version[:3])
    if running < MIN_VERSION:
        raise SystemExit(
            f"ERROR: Blender {MIN_VERSION_TEXT}+ is required for authoring "
            f"(running {version_text(running)}); use the pipeline default "
            f"Blender {MIN_VERSION_TEXT}."
        )


def find_repo(start: Path) -> Path:
    """Walk up until `scripts/jobcfg.py` is found (the repo root)."""
    for p in [Path(start), *Path(start).parents]:
        if (p / "scripts" / "jobcfg.py").is_file():
            return p
    raise SystemExit(
        "ERROR: scripts/jobcfg.py not found. "
        "Run this file from inside the motion-graphics-pipeline repo."
    )


def script_arguments(argv=None) -> list[str]:
    """Arguments after `--` (Blender's, not the script's).

    Without `--` there are no script arguments at all; do not treat Blender
    arguments (`-b`, `--python`, file paths) as the authoring mode.
    """
    argv = list(sys.argv if argv is None else argv)
    if "--" not in argv:
        return []
    return argv[argv.index("--") + 1:]


def gltf_point(v) -> list[float]:
    """Blender point → glTF point: (x, y, z)_blender → (x, z, −y)_gltf.

    Blender is Z-up; glTF/three.js is Y-up with -Z forward. This is the single
    place the axis conversion lives, so parts.json and the runtime cannot
    disagree.
    """
    x, y, z = (float(v[0]), float(v[1]), float(v[2]))
    # `+ 0.0` normalises -0.0 so the JSON does not contain a signed zero.
    return [x + 0.0, z + 0.0, -y + 0.0]


def gltf_bbox(minimum, maximum) -> list[list[float]]:
    """Axis-aligned Blender bbox → glTF bbox [[min], [max]].

    The conversion is a 90° rotation, so an axis-aligned box stays
    axis-aligned; converting the two corners and re-sorting min/max is exact.
    """
    a = gltf_point(minimum)
    b = gltf_point(maximum)
    return [[min(a[i], b[i]) for i in range(3)],
            [max(a[i], b[i]) for i in range(3)]]


def author_parser() -> argparse.ArgumentParser:
    """Authoring argument parser; no argument means `build`."""
    p = argparse.ArgumentParser(
        prog="author.py",
        description="Build the production shapes and export GLB + parts.json.",
    )
    p.add_argument("mode", nargs="?", default="build", choices=MODE_AUTHOR,
                   help="build (default) writes GLB + parts.json; "
                        "none builds in memory only")
    p.add_argument("--required", default="",
                   help="comma-separated mesh names the shots depend on")
    p.add_argument("--preview", action="store_true",
                   help="also render 02-blender/preview.png from the viewport")
    p.add_argument("--dump", metavar="PATH",
                   help="write a JSON snapshot (names/bbox/pivots)")
    return p


# ============================================================
# Context
# ============================================================
@dataclass(frozen=True)
class Context:
    """What authoring content needs once the kit is ready.

    Deliberately has no `cues`: the model does not know narration timing.
    """

    kit: "Kit"
    scene: object
    root: Path
    frame_video: int
    duration: float
    source: str


@dataclass(frozen=True)
class ModelRef:
    """`Kit.model()` result: empty root, imported objects, license meta."""

    root: object
    objects: tuple
    model: object
    path: Path
    # Mesh children only, in import order. Kept here so the caller can split
    # by material without walking `bpy.data.objects` again.
    meshes: tuple = field(default_factory=tuple)

    @property
    def id(self) -> str:
        return self.model.id

    @property
    def all(self) -> tuple:
        """Root + objects, ready for parenting/renaming."""
        return (self.root, *self.objects)


class Kit:
    """One production authoring scene: configuration, paths, and primitives.

    `file` is the path to `production/<slug>/02-blender/author.py` (or
    `template/02-blender/author.py.example`). The production is derived from
    the file location: `file.parents[1]` must contain `01-research/`.
    """

    def __init__(self, file, argv=None):
        self.file = Path(file).resolve()
        self.repo_root = find_repo(self.file.parent)
        scripts = self.repo_root / "scripts"
        if str(scripts) not in sys.path:
            sys.path.insert(0, str(scripts))

        from jobcfg import load as load_jobcfg

        self.root = self.file.parents[1]
        if not (self.root / "01-research").is_dir():
            raise SystemExit(
                f"ERROR: {self.root} is not a production folder "
                "(01-research/ is missing).\n"
                "       A per-production author file must live in "
                "production/<slug>/02-blender/."
            )

        self.blend_dir = self.root / "02-blender"
        self.three_dir = self.root / "02-three"
        self.preview_png = self.blend_dir / "preview.png"
        self.glb_out = self.three_dir / "assets" / "scene.glb"
        self.parts_out = self.three_dir / "parts.json"
        self.models_used: list[dict] = []

        self.konfigurasi = load_jobcfg(self.root)
        self.cli = author_parser().parse_args(script_arguments(argv))
        self.mode = self.cli.mode

        # Preview only: the plate resolution now belongs to the Three.js
        # runtime, so these numbers are never used for a plate render. Phase 3
        # adds PLATE_WIDTH/PLATE_HEIGHT to jobcfg.DEFAULTS; read them when
        # present so this module works both before and after that change.
        self.res_x = int(self.konfigurasi.get(
            "PLATE_WIDTH", os.environ.get("PLATE_WIDTH", 1080)))
        self.res_y = int(self.konfigurasi.get(
            "PLATE_HEIGHT", os.environ.get("PLATE_HEIGHT", 1920)))
        self.fps = int(self.konfigurasi["FPS"])

        self.required: list[str] = [
            s.strip() for s in str(self.cli.required).split(",") if s.strip()
        ]
        self.roles: dict[str, str] = {}
        self.anchors: dict[str, dict[str, tuple]] = {}

    # ------------------------------------------------------------
    # Asset paths
    # ------------------------------------------------------------
    def path_asset(self, *part) -> Path:
        """Path relative to the production folder (`04-audio/words.json`)."""
        return self.root.joinpath(*part)

    # ------------------------------------------------------------
    # Open-source 3D models
    # ------------------------------------------------------------
    def list_models(self):
        """All models from `01-research/models.json` (may be empty)."""
        import model_kit
        return model_kit.load(self.root)

    def has_model(self, model_id: str) -> bool:
        """True when the model is registered in the production manifest."""
        return any(m.id == model_id for m in self.list_models())

    def model(self, model_id: str, location=(0, 0, 0), size=1.0,
              scale=1.0, rotation=(0, 0, 0), name=None, material=None,
              align_data="base", center=True) -> ModelRef:
        """Import a cached open-source model, normalize it, and place it.

        `size` is the longest side length after scaling (scalar), or a tuple
        `(x, y, z)` for non-uniform scaling. `align_data`: `base` (bottom at
        z=0), `center` (center at z=0), or `none`. `rotation` is in radians
        (Euler XYZ). Original materials are kept unless `material` is given.

        The model must already be prepared:
            python scripts/model_kit.py -p production/<slug> prepare

        Imported origins are often outside the mesh bbox (many asset packs keep
        geometry offset from the object origin). `parts.json` requires a pivot
        inside the bbox, so call `kit.origin_to()` on a part after import.
        """
        _need_bpy()
        import model_kit

        entry = model_kit.find(self.root, model_id)
        path = entry.path(self.root)
        if not path.is_file():
            raise SystemExit(
                f"ERROR: model {model_id!r} is not in the cache yet: {path}\n"
                "       Run: python scripts/model_kit.py "
                f"-p {self.root} prepare"
            )

        before = set(bpy.data.objects)
        bpy.ops.object.select_all(action="DESELECT")
        _import_model_file(path)
        bpy.context.view_layer.update()

        new = [o for o in bpy.data.objects if o not in before]
        # Cameras/lights from the model are meaningless for an authoring-only
        # export, but they would still land in the GLB without this.
        for obj in list(new):
            if obj.type in {"CAMERA", "LIGHT"}:
                bpy.data.objects.remove(obj, do_unlink=True)
        new = [o for o in new if o.name in bpy.data.objects]
        meshes = [o for o in new if o.type == "MESH"]
        if not meshes:
            raise SystemExit(
                f"ERROR: model {model_id!r} produced no mesh: {path}"
            )

        from mathutils import Vector

        minimum = [float("inf")] * 3
        maximum = [float("-inf")] * 3
        for obj in meshes:
            for angle in obj.bound_box:
                point = obj.matrix_world @ Vector(angle)
                for i in range(3):
                    minimum[i] = min(minimum[i], point[i])
                    maximum[i] = max(maximum[i], point[i])
        dimension = [maximum[i] - minimum[i] for i in range(3)]
        if any(d <= 0 for d in dimension):
            raise SystemExit(
                f"ERROR: invalid bbox for model {model_id!r}: {dimension}"
            )

        if isinstance(size, (tuple, list)):
            if len(size) != 3:
                raise SystemExit("ERROR: size tuple must be (x, y, z).")
            factor = tuple(float(size[i]) / dimension[i] for i in range(3))
        else:
            factor = (float(size) / max(dimension),) * 3
        if scale != 1.0:
            factor = tuple(f * float(scale) for f in factor)

        if align_data not in ("base", "center", "none"):
            raise SystemExit("ERROR: align must be base, center, or none.")
        offset = [0.0, 0.0, 0.0]
        if center:
            offset[0] = -(minimum[0] + maximum[0]) / 2
            offset[1] = -(minimum[1] + maximum[1]) / 2
        if align_data == "base":
            offset[2] = -minimum[2]
        elif align_data == "center":
            offset[2] = -(minimum[2] + maximum[2]) / 2

        # Shift the top-level objects before parenting; their children follow.
        level_top = [o for o in new if o.parent not in new]
        for obj in level_top:
            obj.location.x += offset[0]
            obj.location.y += offset[1]
            obj.location.z += offset[2]

        root = self.empty(name or f"model_{model_id}")
        for obj in level_top:
            obj.parent = root
        root.scale = factor
        root.rotation_euler = rotation
        root.location = location

        if material is not None:
            for obj in meshes:
                obj.data.materials.clear()
                obj.data.materials.append(material)

        meta = entry.meta()
        root["model_id"] = entry.id
        root["model_title"] = entry.title
        root["model_author"] = entry.author
        root["model_license"] = entry.license
        root["model_source"] = entry.source
        root["model_credit"] = entry.credit
        if not any(m.get("id") == entry.id for m in self.models_used):
            self.models_used.append(meta)
        bpy.context.scene["models_used_json"] = json.dumps(
            self.models_used, ensure_ascii=False
        )
        bpy.context.view_layer.update()
        print(
            f"[OK] 3D model: {entry.id} — {entry.title} "
            f"({entry.license_name})"
        )
        return ModelRef(root=root, objects=tuple(new), model=entry, path=path,
                        meshes=tuple(meshes))

    def model_objects(self, ref: ModelRef) -> tuple:
        """Mesh objects of `Kit.model()`; lets the caller split by material."""
        return tuple(o for o in ref.objects if o.type == "MESH")

    # ------------------------------------------------------------
    # Base scene
    # ------------------------------------------------------------
    def reset(self):
        """Clear the scene (factory settings) and return the active scene."""
        _need_bpy()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        return bpy.context.scene

    def world(self, color, strength=0.55):
        """Single-color background world. Only makes `preview.png` readable.

        The plate background belongs to the Three.js stage now; do not use this
        to try to match `COL_BG`.
        """
        _need_bpy()
        scene = bpy.context.scene
        world = bpy.data.worlds.new("World")
        scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes["Background"]
        bg.inputs[0].default_value = (*color, 1.0)
        bg.inputs[1].default_value = strength
        return world

    # ------------------------------------------------------------
    # Material
    # ------------------------------------------------------------
    def material(self, name, color, roughness=0.45, metallic=0.0,
                 emission=0.0):
        """Principled material; `emission` > 0 reuses the same color."""
        _need_bpy()
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if emission > 0:
            bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission
        return mat

    def emission(self, name, color, strength=1.0):
        """Pure emissive material; black base so light does not mix in."""
        _need_bpy()
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.5
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
        return mat

    # ------------------------------------------------------------
    # Primitives + objects
    # ------------------------------------------------------------
    def cube(self, size, location, material=None, rot=(0, 0, 0), bevel=0.0):
        """Cube scaled by `size` (x, y, z), optional 3-segment bevel."""
        _need_bpy()
        bpy.ops.mesh.primitive_cube_add(size=1, location=location,
                                        rotation=rot)
        obj = bpy.context.object
        obj.scale = size
        if bevel > 0:
            bpy.ops.object.transform_apply(location=False, rotation=False,
                                           scale=True)
            mod = obj.modifiers.new("bevel", 'BEVEL')
            mod.width = bevel
            mod.segments = 3
            mod.limit_method = 'ANGLE'
        if material:
            obj.data.materials.append(material)
        return obj

    def plane(self, size, location, material=None):
        """Flat plane (floor/set)."""
        _need_bpy()
        bpy.ops.mesh.primitive_plane_add(size=size, location=location)
        obj = bpy.context.object
        if material:
            obj.data.materials.append(material)
        return obj

    def cylinder(self, radius, depth, location, vertices=48, material=None,
                 rot=(0, 0, 0)):
        _need_bpy()
        bpy.ops.mesh.primitive_cylinder_add(
            radius=radius, depth=depth, location=location,
            vertices=vertices, rotation=rot,
        )
        obj = bpy.context.object
        if material:
            obj.data.materials.append(material)
        return obj

    def torus(self, major_radius, minor_radius, location, material=None,
              rot=(0, 0, 0)):
        _need_bpy()
        bpy.ops.mesh.primitive_torus_add(
            major_radius=major_radius, minor_radius=minor_radius,
            location=location, rotation=rot,
        )
        obj = bpy.context.object
        if material:
            obj.data.materials.append(material)
        return obj

    def sphere(self, radius, location, material=None):
        _need_bpy()
        bpy.ops.mesh.primitive_uv_sphere_add(radius=radius,
                                             location=location)
        obj = bpy.context.object
        if material:
            obj.data.materials.append(material)
        return obj

    def text(self, content, location, material=None, size=1.0, rot=(0, 0, 0)):
        """3D text object (product embossing, never a label/caption).

        Converted to a mesh immediately: the glTF exporter would turn a CURVE
        into a mesh node anyway, and `parts.json` only lists real meshes — a
        curve left unconverted becomes an orphan node in the GLB.
        """
        _need_bpy()
        bpy.ops.object.text_add(location=location, rotation=rot)
        obj = bpy.context.object
        obj.data.body = content
        obj.data.size = size
        if material:
            obj.data.materials.append(material)
        bpy.ops.object.convert(target='MESH')
        obj = bpy.context.object
        return obj

    def empty(self, name, location=(0, 0, 0)):
        """Empty object: a transform parent, excluded from parts.json."""
        _need_bpy()
        root = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(root)
        root.location = location
        return root

    def parent_all(self, objects, root):
        for obj in objects:
            if obj is None:
                continue
            obj.parent = root
        return objects

    # ------------------------------------------------------------
    # Geometry ops
    # ------------------------------------------------------------
    def join(self, objects, name):
        """Join meshes into one object with a stable name."""
        _need_bpy()
        objects = [o for o in objects if o is not None]
        if not objects:
            raise SystemExit("ERROR: join() needs at least one object.")
        self._object_mode()
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objects[0]
        bpy.ops.object.join()
        obj = bpy.context.object
        obj.name = name
        obj.data.name = name
        return obj

    def cut(self, target, cutter):
        """Boolean difference, then delete the cutter and apply the result."""
        _need_bpy()
        self._object_mode()
        mod = target.modifiers.new("cut", 'BOOLEAN')
        mod.operation = 'DIFFERENCE'
        mod.object = cutter
        bpy.context.view_layer.objects.active = target
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cutter, do_unlink=True)
        return target

    def bevel(self, obj, width, segments=3):
        """Add a bevel modifier (applied on export unless baked earlier)."""
        _need_bpy()
        mod = obj.modifiers.new("bevel", 'BEVEL')
        mod.width = width
        mod.segments = segments
        mod.limit_method = 'ANGLE'
        return obj

    def shape_key(self, obj, name):
        """Add Basis (once) + one shape key; return the new key.

        glTF exports shape keys as morph targets, so the key name becomes the
        morph target name in parts.json. Keep the name stable.
        """
        _need_bpy()
        if obj.data.shape_keys is None:
            obj.shape_key_add(name="Basis", from_mix=False)
        key = obj.shape_key_add(name=name, from_mix=False)
        return key

    def origin_to(self, obj, point):
        """Move the origin to a world point so `rotation` pivots there."""
        _need_bpy()
        self._object_mode()
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.context.scene.cursor.location = tuple(point)
        bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
        return obj

    def bbox_center(self, obj):
        """World-space center of `obj`, ready for `origin_to()`.

        `parts.json` requires the pivot inside the object bbox; imported model
        origins often are not, so this is the usual fix after `kit.model()`.
        """
        _need_bpy()
        minimum, maximum = _world_bbox(obj)
        return tuple((minimum[i] + maximum[i]) / 2 for i in range(3))

    def bake_modifiers(self, obj):
        """Apply every modifier BEFORE adding shape keys.

        The glTF exporter cannot apply modifiers on a mesh that already has
        shape keys (the POC trap, ARCHITECTURE.md §3.4: the mesh exports
        without the boolean/bevel and nothing warns). So bake first, then
        call `shape_key()`. For a mesh that already has keys this refuses
        instead of silently exporting the wrong shape.
        """
        _need_bpy()
        if obj.data.shape_keys is not None:
            raise SystemExit(
                f"ERROR: {obj.name!r} already has shape keys; call "
                "bake_modifiers() before shape_key()."
            )
        self._object_mode()
        bpy.context.view_layer.objects.active = obj
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
        return obj

    # ------------------------------------------------------------
    # Contract: required parts, roles, anchors
    # ------------------------------------------------------------
    def require(self, *names):
        """Declare mesh names the shots depend on (validated before export)."""
        for name in names:
            name = str(name)
            if name not in self.required:
                self.required.append(name)
        return self

    def role(self, obj, role):
        """Set an object role: hide | ghost | static | morph."""
        if role not in ROLES:
            raise SystemExit(
                f"ERROR: role {role!r} is not one of {', '.join(ROLES)}."
            )
        self.roles[_name_of(obj)] = role
        return obj

    def anchor(self, obj, name, point):
        """Register a named Blender-space point; converted on export."""
        self.anchors.setdefault(_name_of(obj), {})[str(name)] = tuple(point)
        return obj

    # ------------------------------------------------------------
    # Export + parts.json
    # ------------------------------------------------------------
    def export_glb(self, path, *, objects=None):
        """Export one GLB. No animation: the runtime animates.

        `export_apply=True` bakes modifiers, but the glTF exporter cannot apply
        them on a mesh that has shape keys — call `bake_modifiers()` before
        `shape_key()` for morphing parts (see the same trap in
        `bake_modifiers`).
        """
        _need_bpy()
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if objects:
            bpy.ops.object.select_all(action="DESELECT")
            for obj in objects:
                obj.select_set(True)
        bpy.ops.export_scene.gltf(
            filepath=str(path),
            export_format="GLB",
            export_apply=True,
            export_yup=True,
            export_morph=True,
            export_morph_normal=True,
            export_animations=False,
            export_extras=True,
            export_cameras=False,
            export_lights=False,
            use_selection=bool(objects),
        )
        return path

    def write_parts(self, path, glb_rel) -> dict:
        """Build and write `parts.json` for the current scene.

        `bbox`/`pivot`/`anchors` use the glTF frame: (x, y, z)_blender →
        (x, z, −y)_gltf. Empties (transform parents) are excluded; mesh
        children keep their own node names, which is what the runtime sees.
        """
        parts = self.parts_document(glb_rel)
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(parts, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return parts

    def parts_document(self, glb_rel) -> dict:
        """The `parts.json` dict for the current scene, validated, not written.

        Split from `write_parts` so `run()` can fail on a contract violation
        before it writes a GLB that the renderer would silently mis-read.
        """
        _need_bpy()
        objects: dict[str, dict] = {}
        for obj in sorted(bpy.data.objects, key=lambda o: o.name):
            if obj.type != "MESH":
                continue
            name = obj.name
            minimum, maximum = _world_bbox(obj)
            shape_keys = _shape_key_names(obj)
            role = self.roles.get(name, "static")
            if role not in ROLES:
                raise SystemExit(
                    f"ERROR: object {name!r} has role {role!r}; "
                    f"expected one of {', '.join(ROLES)}."
                )
            objects[name] = {
                "role": role,
                "pivot": gltf_point(obj.matrix_world.translation),
                "bbox": gltf_bbox(minimum, maximum),
                "anchors": {
                    key: gltf_point(value)
                    for key, value in self.anchors.get(name, {}).items()
                },
                "morph_targets": list(shape_keys),
                "shape_keys": list(shape_keys),
            }

        missing = [n for n in self.required if n not in objects]
        if missing:
            raise SystemExit(
                "ERROR: required object(s) missing from the scene: "
                f"{', '.join(missing)}.\n"
                "       Rename the mesh or fix --required/kit.require()."
            )
        bad = [n for n in [*objects, *self.required]
               if not re.fullmatch(NAME_PATTERN, n)]
        if bad:
            raise SystemExit(
                "ERROR: object name(s) must match "
                f"{NAME_PATTERN}: {', '.join(bad)}.\n"
                "       Use a stable Capitalised_Name, not an import-order "
                "suffix."
            )

        # The same contract check_parts.py enforces, but here it fails while the
        # scene is still in memory and names the fix. Imported model origins
        # are often outside the mesh bbox.
        outside = [
            name for name, entry in objects.items()
            if not _inside(entry["pivot"], entry["bbox"])
        ]
        if outside:
            raise SystemExit(
                "ERROR: pivot outside the object bbox: "
                f"{', '.join(outside)}.\n"
                "       Call kit.origin_to(obj, kit.bbox_center(obj)) after "
                "import so rotation pivots on the part."
            )

        no_target = [name for name, entry in objects.items()
                     if entry["role"] == "morph" and not entry["shape_keys"]]
        if no_target:
            raise SystemExit(
                "ERROR: role 'morph' needs at least one shape key: "
                f"{', '.join(no_target)}.\n"
                "       Add kit.shape_key(obj, 'Bend') after bake_modifiers()."
            )

        return {
            "schema": 1,
            "glb": str(glb_rel),
            "units": "m",
            "up": "Y",
            "front": "+Z",
            "required": list(self.required),
            "objects": objects,
        }

    def dump_snapshot(self, path) -> dict:
        """Debug snapshot: names, bbox, and pivots in glTF coordinates."""
        _need_bpy()
        rows = []
        for obj in sorted(bpy.data.objects, key=lambda o: o.name):
            if obj.type != "MESH":
                continue
            minimum, maximum = _world_bbox(obj)
            rows.append({
                "name": obj.name,
                "role": self.roles.get(obj.name, "static"),
                "pivot": gltf_point(obj.matrix_world.translation),
                "bbox": gltf_bbox(minimum, maximum),
                "shape_keys": _shape_key_names(obj),
            })
        data = {"schema": 1, "objects": rows}
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
        return data

    # ------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------
    @staticmethod
    def _object_mode() -> None:
        active = bpy.context.object
        if active is not None and active.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")

    def _preview(self) -> None:
        """Low-res viewport still for model debug (never a plate frame).

        `render.opengl` needs a scene viewpoint, so a throwaway one is built
        from the scene bbox and deleted afterwards. Author files still contain
        no viewpoint code: shots are framed by the Three.js runtime.
        """
        scene = bpy.context.scene
        meshes = [o for o in bpy.data.objects if o.type == "MESH"]
        if not meshes:
            print("[!] --preview: no mesh objects; skipped.")
            return
        minimum = [math.inf] * 3
        maximum = [-math.inf] * 3
        for obj in meshes:
            low, high = _world_bbox(obj)
            for i in range(3):
                minimum[i] = min(minimum[i], low[i])
                maximum[i] = max(maximum[i], high[i])
        center = [(minimum[i] + maximum[i]) / 2 for i in range(3)]
        span = max(maximum[0] - minimum[0], maximum[1] - minimum[1],
                   maximum[2] - minimum[2], 1e-3)

        from mathutils import Vector

        cam_data = bpy.data.cameras.new("__preview")
        view = bpy.data.objects.new("__preview", cam_data)
        scene.collection.objects.link(view)
        view.data.type = 'ORTHO'
        view.data.ortho_scale = span * 1.5
        eye = Vector((center[0] + span, center[1] - span * 1.6,
                      center[2] + span * 0.9))
        view.location = eye
        view.rotation_euler = (Vector(center) - eye).to_track_quat(
            '-Z', 'Y').to_euler()
        scene.camera = view

        scene.render.resolution_x = 360
        scene.render.resolution_y = max(1, round(360 * self.res_y / self.res_x))
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = 'PNG'
        scene.render.filepath = str(self.preview_png)
        self.preview_png.parent.mkdir(parents=True, exist_ok=True)
        try:
            bpy.context.view_layer.update()
            bpy.ops.render.opengl(write_still=True)
        except Exception as err:  # noqa: BLE001 - background Blender has no GL
            print(f"[!] --preview skipped (viewport render failed): {err}")
            return
        finally:
            scene.camera = None
            bpy.data.objects.remove(view, do_unlink=True)
        print(f"[OK] preview: {self.preview_png}")

    # ------------------------------------------------------------
    # Mode
    # ------------------------------------------------------------
    def run(self, build) -> None:
        """Run `build(kit, context)` and, in build mode, export GLB + parts."""
        _need_bpy()
        _check_blender_version()
        scene = self.reset()

        duration = float(self.konfigurasi["DUR"])
        source = "jobcfg (OFFSET + words.dur + TAIL)"
        frame_video = max(1, round(duration * self.fps))

        context = Context(
            kit=self, scene=scene, root=self.root,
            frame_video=frame_video, duration=duration, source=source,
        )
        build(self, context)

        # Validate the whole contract in memory before writing anything: a
        # missing required name, a bad pivot, or a morph role without a target
        # must fail here, not silently in the renderer.
        parts = self.parts_document("assets/scene.glb")

        if self.cli.dump:
            self.dump_snapshot(self.cli.dump)
            print(f"[OK] dump:    {self.cli.dump}")

        objects = list(parts["objects"])
        if self.mode == "none":
            roles = sum(1 for n in objects
                        if parts["objects"][n]["role"] != "static")
            print(
                f"[OK] none mode: {len(objects)} mesh objects validated, "
                f"{roles} non-static role(s); nothing written."
            )
            return

        glb_path = self.export_glb(self.glb_out)
        self.write_parts(self.parts_out, "assets/scene.glb")
        if self.cli.preview:
            self._preview()

        size = glb_path.stat().st_size
        print(f"[OK] glb:     {glb_path} ({size} bytes)")
        print(f"[OK] parts:   {self.parts_out} ({len(objects)} mesh objects, "
              f"{len(self.required)} required)")
        print(f"[OK] frames:  not needed — timing and rendering belong to "
              f"Three.js ({self.fps}fps, {duration:.2f}s)")


# ============================================================
# Blender object helpers
# ============================================================
def _name_of(obj) -> str:
    return obj if isinstance(obj, str) else obj.name


def _shape_key_names(obj) -> list[str]:
    keys = getattr(obj.data, "shape_keys", None)
    if keys is None:
        return []
    return [kb.name for kb in keys.key_blocks if kb.name != "Basis"]


def _world_bbox(obj) -> tuple[list[float], list[float]]:
    from mathutils import Vector

    minimum = [math.inf] * 3
    maximum = [-math.inf] * 3
    for corner in obj.bound_box:
        point = obj.matrix_world @ Vector(corner)
        for i in range(3):
            minimum[i] = min(minimum[i], point[i])
            maximum[i] = max(maximum[i], point[i])
    return minimum, maximum


def _inside(point, bbox) -> bool:
    """Point inside [[min],[max]] with the same 1 mm slack as check_parts."""
    return all(float(bbox[0][i]) - 0.001 <= float(point[i])
               <= float(bbox[1][i]) + 0.001 for i in range(3))


def _import_model_file(path: Path) -> None:
    """Import one model file into the active scene (GLB/glTF preferred)."""
    _need_bpy()
    ext = path.suffix.lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext == ".obj":
        if hasattr(bpy.ops.wm, "obj_import"):
            bpy.ops.wm.obj_import(filepath=str(path))
        else:  # Blender < 4.0
            bpy.ops.import_scene.obj(filepath=str(path))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    elif ext == ".stl":
        if hasattr(bpy.ops.wm, "stl_import"):
            bpy.ops.wm.stl_import(filepath=str(path))
        else:  # Blender < 4.0
            bpy.ops.import_mesh.stl(filepath=str(path))
    elif ext in (".usd", ".usdz"):
        bpy.ops.wm.usd_import(filepath=str(path))
    else:
        raise SystemExit(
            f"ERROR: unsupported model format {ext or '(empty)'}: {path}"
        )


# ============================================================
# Entry point
# ============================================================
def run(build, file, *, argv=None) -> Kit:
    """Shared entry point for a production author file.

    `build(kit, context)` fills the scene with shapes; the kit validates the
    required names and, in build mode, writes the GLB + parts.json.
    """
    kit = Kit(file, argv=argv)
    kit.run(build)
    return kit
