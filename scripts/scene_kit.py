#!/usr/bin/env python3
"""scene_kit.py — Blender scene primitives used by every production.

The kit holds what every film shares:

- production configuration: `job.env` through `jobcfg.py`, words/`cues.py`,
  narration duration, and asset paths (`02-blender/`, `04-audio/`, `03-plate/`);
- Principled/emission materials and primitives (cube, plane, cylinder, torus,
  sphere, text);
- orthographic camera with target tracking, area lights, camera markers;
- per-shot visibility (`hide_render` + keyframe) and scale/fade/pop animation
  helpers;
- EEVEE render setup (resolution, FPS, SPP, view transform, glare);
- scene modes (`build`, `blend`, `none`, `still`, `list`, `anim`), render
  overrides, introspection dump for `qa_scene.py`.

Film content lives in `production/<slug>/02-blender/scene.py`:

    from scene_kit import COL_BG, run

    def build(kit, ctx):
        kit.world(COL_BG, 1.0)
        ...

    if __name__ == "__main__":
        run(build, __file__, need_cues=True)

This module does **not** need Blender at import time: `bpy` is imported
optionally, and pure functions (frame parsing, visibility schedule) can be
tested in unit tests without Blender. Functions that touch `bpy` raise a clear
error when run outside Blender.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import wave
from dataclasses import dataclass
from pathlib import Path

try:  # Blender provides bpy; unit tests/QA do not.
    import bpy
except ImportError:  # pragma: no cover - non-Blender path only
    bpy = None


MODE_SCENE = ("build", "blend", "none", "still", "list", "anim")

# Bright silver studio plate (#e9ebee). Blender world/BSDF colours are linear:
# sRGB 233/235/238 -> 0.8148/0.8308/0.8549. At strength 1.0 with
# view_transform='Standard' the rendered plate measures #e9ebee exactly.
COL_BG = (0.8148, 0.8308, 0.8549)


# ============================================================
# Pure functions (testable without Blender)
# ============================================================
def _need_bpy() -> None:
    if bpy is None:
        raise SystemExit(
            "ERROR: scene_kit needs Blender (bpy). Run it via "
            "`blender -b --python <scene.py>`."
        )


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


def find_repo(start_2: Path) -> Path:
    """Walk up until `scripts/jobcfg.py` is found (the repo root)."""
    for p in [Path(start_2), *Path(start_2).parents]:
        if (p / "scripts" / "jobcfg.py").is_file():
            return p
    raise SystemExit(
        "ERROR: scripts/jobcfg.py not found. "
        "Run this file from inside the motion-graphics-pipeline repo."
    )


def script_arguments(argv=None) -> list[str]:
    """Arguments after `--` (Blender's, not the script's).

    Without `--` there are no script arguments at all; do not treat Blender
    arguments (`-b`, `--python`, file paths) as the scene mode.
    """
    argv = list(sys.argv if argv is None else argv)
    if "--" not in argv:
        return []
    return argv[argv.index("--") + 1:]


def scene_parser() -> argparse.ArgumentParser:
    """Scene mode argument parser; no argument means `build`."""
    p = argparse.ArgumentParser(
        prog="scene.py",
        description="Build the production scene and render according to the mode.",
    )
    p.add_argument("mode", nargs="?", default="build", choices=MODE_SCENE,
                   help="scene mode (default: build)")
    p.add_argument("--time", type=float,
                   help="still mode: narration second to render")
    p.add_argument("--frame", type=int,
                   help="still mode: frame number to render")
    p.add_argument("--frames", default="",
                   help="list mode: frame list, e.g. 1,20,40")
    p.add_argument("--range", dest="rentang", default="",
                   help="anim mode: frame range A-B")
    p.add_argument("--start", type=int, help="anim mode: first frame")
    p.add_argument("--end", type=int, help="anim mode: last frame")
    p.add_argument("--out", help="still mode: PNG output path")
    p.add_argument("--out-dir", dest="out_dir",
                   help="list/anim mode: output folder")
    p.add_argument("--width", type=int, help="override render width")
    p.add_argument("--height", type=int, help="override render height")
    p.add_argument("--scale", type=float, default=1.0,
                   help="resolution scale (0.25 = 270x480 from 1080x1920)")
    p.add_argument("--samples", type=int, help="override EEVEE samples")
    p.add_argument("--duration", type=float,
                   help="override the narration duration (seconds)")
    p.add_argument("--dump", help="write scene introspection to JSON")
    p.add_argument("--save-blend", action="store_true",
                   help="also save the .blend in still/list/anim mode")
    return p


def frame_from_time(seconds: float, fps: int, frame_end: int) -> int:
    """Narration seconds → scene frame (frame 1 = second 0, same cue pattern)."""
    return max(1, min(frame_end, round(float(seconds) * fps)))


def frame_list(text_2: str, frame_end: int) -> list[int]:
    """Parse `1,20,40` / `1-5,20` into a unique, sorted frame list."""
    result: list[int] = []
    for part in str(text_2).split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part[1:]:
            start_2, end_2 = part.split("-", 1)
            a = int(start_2)
            b = int(end_2)
            if b < a:
                a, b = b, a
            result.extend(range(a, b + 1))
        else:
            result.append(int(part))
    return sorted({max(1, min(frame_end, f)) for f in result})


def anim_range(text_2: str, start, end, frame_end: int) -> tuple[int, int]:
    """Anim mode range from --range A-B, --start/--end, or the full range."""
    first, last = 1, frame_end
    if text_2:
        text_2 = str(text_2).replace(":", "-")
        if "-" not in text_2[1:]:
            raise SystemExit(f"ERROR: --range {text_2!r} must look like A-B.")
        a, b = text_2.split("-", 1)
        first, last = int(a), int(b)
    if start is not None:
        first = start
    if end is not None:
        last = end
    first = max(1, min(frame_end, first))
    last = max(1, min(frame_end, last))
    if last < first:
        first, last = last, first
    return first, last


def visibility_schedule(ranges, fps: int, frame_end: int,
                       duration: float) -> list[tuple[int, bool]]:
    """Visibility keyframes `(frame, visible)` for one object.

    The rule: the object is hidden on frame 1, appears at the start of each
    shot range, then disappears at the end of the shot (unless the last shot
    touches the end of the film). The object stays `hide_render=False` after
    all keyframes so the preview on the last frame is correct.
    """
    schedule: list[tuple[int, bool]] = [(1, False)]
    for start_s, end_s in ranges:
        f0 = max(1, round(start_s * fps))
        if f0 > frame_end:
            continue
        schedule.append((f0, True))
        if end_s < duration:
            f1 = min(frame_end, round(end_s * fps))
            schedule.append((f1, False))
    return schedule


# ============================================================
# Production configuration + paths
# ============================================================
@dataclass(frozen=True)
class Context:
    """What scene content needs once the kit is ready."""

    kit: "Kit"
    scene: object
    duration: float
    source: str
    frame_end: int
    cues: object | None
    # Video frames (N). frame_end = N + 1: guard frame N+1 = frame 1, not
    # encoded. Defaults to None for older callers; Kit.run always fills it.
    frame_video: int | None = None


@dataclass(frozen=True)
class ModelRef:
    """`Kit.model()` result: empty root + imported objects + license metadata."""

    root: object
    objects: tuple
    model: object
    path: Path

    @property
    def id(self) -> str:
        return self.model.id

    @property
    def all(self) -> tuple:
        """Root + objects, ready for `visibility()`."""
        return (self.root, *self.objects)


class Kit:
    """One production scene: configuration, paths, and Blender primitives.

    `file` is the path to `production/<slug>/02-blender/scene.py` (or
    `template/02-blender/scene.py.example`). The production is derived from
    the file location: `file.parents[1]` must contain `01-research/`.
    """

    def __init__(self, file, argv=None):
        self.file = Path(file).resolve()
        self.repo_root = find_repo(self.file.parent)
        scripts = self.repo_root / "scripts"
        if str(scripts) not in sys.path:
            sys.path.insert(0, str(scripts))

        from cues import Cues  # noqa: WPS433 (import after sys.path)
        from jobcfg import load as load_jobcfg

        self._Cues = Cues
        self.root = self.file.parents[1]
        if not (self.root / "01-research").is_dir():
            raise SystemExit(
                f"ERROR: {self.root} is not a production folder "
                "(01-research/ is missing).\n"
                "       A per-production scene must live in "
                "production/<slug>/02-blender/."
            )

        self.blend_dir = self.root / "02-blender"
        self.preview_png = self.blend_dir / "preview.png"
        self.blend_out = self.blend_dir / "scene.blend"
        self.words_json = self.root / "04-audio" / "words.json"
        self.script_json = self.root / "04-audio" / "script.json"
        self.narasi_rapi = self.root / "04-audio" / "narration-clean.wav"
        self.models_used: list[dict] = []

        self.konfigurasi = load_jobcfg(self.root)
        self.cli = scene_parser().parse_args(script_arguments(argv))
        self.mode = self.cli.mode

        self.res_x = int(os.environ.get("PLATE_WIDTH", 1080))
        self.res_y = int(os.environ.get("PLATE_HEIGHT", 1920))
        # FPS/SPP are read from jobcfg; the environment already wins there.
        self.fps = int(self.konfigurasi["FPS"])
        self.samples = int(self.konfigurasi["SPP"])
        self.preview_frame = int(os.environ.get("PREVIEW_FRAME", 1))

    # ------------------------------------------------------------
    # Asset paths
    # ------------------------------------------------------------
    def path_asset(self, *part) -> Path:
        """Path relative to the production folder (`.../04-audio/words.json`)."""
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
        """Import an open-source model from the cache, normalize it, and place it.

        `size` is the longest side length after scaling (scalar), or a tuple
        `(x, y, z)` for non-uniform scaling. `align`: `base` (bottom at z=0),
        `center` (center at z=0), or `none`. `rotation` is in radians (Euler
        XYZ). Original materials are kept unless `material` is given.

        The model must already be prepared:
            python scripts/model_kit.py -p production/<slug> prepare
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
        # Cameras/lights from the model must not change the production lighting.
        for obj in list(new):
            if obj.type in {"CAMERA", "LIGHT"}:
                bpy.data.objects.remove(obj, do_unlink=True)
        new = [o for o in new if o.name in bpy.data.objects]
        mesh = [o for o in new if o.type == "MESH"]
        if not mesh:
            raise SystemExit(
                f"ERROR: model {model_id!r} produced no mesh: {path}"
            )

        from mathutils import Vector

        minimum = [float("inf")] * 3
        maximum = [float("-inf")] * 3
        for obj in mesh:
            for angle in obj.bound_box:
                point = obj.matrix_world @ Vector(angle)
                for i in range(3):
                    minimum[i] = min(minimum[i], point[i])
                    maximum[i] = max(maximum[i], point[i])
        dimension = [maximum[i] - minimum[i] for i in range(3)]
        if any(d <= 0 for d in dimension):
            raise SystemExit(
                f"ERROR: invalid bounding box for model {model_id!r}: {dimension}"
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
            for obj in mesh:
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
        return ModelRef(root=root, objects=tuple(new), model=entry, path=path)

    # ------------------------------------------------------------
    # Duration + cues
    # ------------------------------------------------------------
    def duration_narration(self) -> tuple[float, str]:
        """Film duration + its source (argument, jobcfg, or wav)."""
        if self.cli.duration:
            return self.cli.duration, "--duration argument"

        # Main numbers from jobcfg: OFFSET + words.dur + TAIL.
        if self.words_json.exists():
            return self.konfigurasi["DUR"], "jobcfg (words.json)"

        # Fallback: words.json is missing, the narration already exists.
        if self.narasi_rapi.exists():
            try:
                with wave.open(str(self.narasi_rapi), "rb") as wav:
                    seconds = wav.getnframes() / wav.getframerate()
                return seconds + 0.05, "narration-clean.wav"
            except (OSError, wave.Error) as err:
                print(f"[!] Failed to read {self.narasi_rapi}: {err}")

        return (self.konfigurasi["DUR"],
                "jobcfg (TARGET_DUR, narration not there yet)")

    def cues(self):
        """The production `cues.Cues`; fails clearly when words.json is missing."""
        if not self.words_json.exists():
            raise SystemExit(
                f"ERROR: {self.words_json} does not exist yet. Run stage 2 "
                "(TTS/align) before building the scene."
            )
        return self._Cues(
            words_path=self.words_json,
            script_path=(self.script_json
                         if self.script_json.exists() else None),
        )

    # ------------------------------------------------------------
    # Base scene
    # ------------------------------------------------------------
    def reset(self):
        """Clear the scene (factory settings) and return the active scene."""
        _need_bpy()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        return bpy.context.scene

    def world(self, color_2, strength=0.55):
        """Single-color background world (Background node)."""
        _need_bpy()
        scene = bpy.context.scene
        world = bpy.data.worlds.new("World")
        scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes["Background"]
        bg.inputs[0].default_value = (*color_2, 1.0)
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
        """A pure emissive material; black base so studio light does not
        mix in."""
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
        """Flat plane (studio floor)."""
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
        """3D text object (not an overlay)."""
        _need_bpy()
        bpy.ops.object.text_add(location=location, rotation=rot)
        obj = bpy.context.object
        obj.data.body = content
        obj.data.size = size
        if material:
            obj.data.materials.append(material)
        return obj

    def empty(self, name, location=(0, 0, 0)):
        """Empty object (group root, camera/light target)."""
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
    # Camera + light + markers
    # ------------------------------------------------------------
    def camera(self, name, location, target_location, ortho_scale):
        """Orthographic camera that always looks at the target (TRACK_TO)."""
        _need_bpy()
        bpy.ops.object.camera_add(location=location)
        cam = bpy.context.object
        cam.name = name
        cam.data.type = 'ORTHO'
        cam.data.ortho_scale = ortho_scale

        target = bpy.data.objects.new(name + "_target", None)
        bpy.context.scene.collection.objects.link(target)
        target.location = target_location

        c = cam.constraints.new('TRACK_TO')
        c.target = target
        c.track_axis = 'TRACK_NEGATIVE_Z'
        c.up_axis = 'UP_Y'
        return cam, target

    def lamp(self, location_2, energy, size_2, color_2, target, kind='AREA'):
        """Area light that looks at the target."""
        _need_bpy()
        bpy.ops.object.light_add(type=kind, location=location_2)
        light = bpy.context.object
        light.data.energy = energy
        light.data.size = size_2
        light.data.color = color_2
        c = light.constraints.new('TRACK_TO')
        c.target = target
        c.track_axis = 'TRACK_NEGATIVE_Z'
        c.up_axis = 'UP_Y'
        return light

    def marker(self, name_2, seconds, camera=None):
        """Timeline marker at a narration second, optionally bound to a camera."""
        _need_bpy()
        scene = bpy.context.scene
        marker = scene.timeline_markers.new(
            name_2, frame=max(1, round(float(seconds) * self.fps)))
        if camera is not None:
            marker.camera = camera
        return marker

    # ------------------------------------------------------------
    # Visibility + animation
    # ------------------------------------------------------------
    def visibility(self, objects, ranges, frame_end, duration):
        """Hide objects outside their shot so frames stay clean."""
        _need_bpy()
        schedule = visibility_schedule(ranges, self.fps, frame_end, duration)
        for obj in objects:
            for frame, visible in schedule:
                obj.hide_render = not visible
                obj.keyframe_insert("hide_render", frame=frame)
            obj.hide_render = False

    def scale_key(self, obj, frame, scale_2):
        """Uniform scale keyframe on one frame."""
        _need_bpy()
        if hasattr(scale_2, "__len__"):
            obj.scale = tuple(scale_2)
        else:
            obj.scale = (scale_2, scale_2, scale_2)
        obj.keyframe_insert("scale", frame=frame)
        return obj

    def fade(self, obj, start_2, finished, from_=0.0, to=1.0):
        """Scale-based 3D fade.

        Blender/EEVEE does not fade solid objects without a custom shader;
        this helper hides the object with a tiny scale, not with alpha.
        """
        _need_bpy()
        self.scale_key(obj, start_2, from_)
        self.scale_key(obj, finished, to)
        return obj

    def pop(self, obj, frame, from_=0.0, to=1.0, dur_frames=6,
            overshoot=1.06):
        """Short pop-in scale (from → overshoot → to)."""
        _need_bpy()
        center_2 = frame + max(1, round(dur_frames / 2))
        end_2 = frame + max(2, dur_frames)
        self.scale_key(obj, frame, from_)
        self.scale_key(obj, center_2, to * overshoot)
        self.scale_key(obj, end_2, to)
        return obj

    def shift_repeated(self, obj, axis, start_2, end_2, period, frame_end):
        """Periodic back-and-forth motion (used for mechanical animation)."""
        _need_bpy()
        idx = {"x": 0, "y": 1, "z": 2}[axis]
        base = obj.location[idx]
        step = max(1, round(period * self.fps))
        for frame in range(1, frame_end + 1, step):
            obj.location[idx] = start_2
            obj.keyframe_insert("location", index=idx, frame=frame)
            obj.location[idx] = end_2
            obj.keyframe_insert("location", index=idx,
                                frame=frame + round(step / 2))
        obj.location[idx] = base
        return obj

    # ------------------------------------------------------------
    # Render + dump
    # ------------------------------------------------------------
    def setup_render(self, frame_end, *, exposure=-0.15, gamma=1.0,
                     raytracing=True, glare=True, glare_threshold=1.0,
                     glare_size=7, glare_mix=-0.55,
                     view_transform='Standard'):
        """EEVEE + resolution/FPS from job.env, optional compositor glare."""
        _need_bpy()
        scene = bpy.context.scene
        engines = [
            item.identifier
            for item in bpy.types.RenderSettings.bl_rna.properties[
                "engine"].enum_items
        ]
        scene.render.engine = (
            "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines
            else "BLENDER_EEVEE"
        )
        scene.eevee.taa_render_samples = self.samples
        scene.eevee.use_raytracing = bool(raytracing)

        scene.render.resolution_x = self.res_x
        scene.render.resolution_y = self.res_y
        scene.render.resolution_percentage = 100
        scene.render.fps = self.fps

        scene.frame_start = 1
        scene.frame_end = frame_end

        scene.render.image_settings.file_format = 'PNG'
        scene.render.image_settings.color_mode = 'RGB'
        scene.view_settings.view_transform = view_transform
        scene.view_settings.look = 'None'
        scene.view_settings.exposure = exposure
        scene.view_settings.gamma = gamma

        if not glare:
            return
        # Soft bloom for emissive screens and metal highlights.
        try:
            scene.use_nodes = True
            tree_data = scene.node_tree
            tree_data.nodes.clear()
            rl = tree_data.nodes.new("CompositorNodeRLayers")
            g = tree_data.nodes.new("CompositorNodeGlare")
            g.glare_type = 'FOG_GLOW'
            g.quality = 'HIGH'
            g.threshold = glare_threshold
            g.size = glare_size
            g.mix = glare_mix
            comp = tree_data.nodes.new("CompositorNodeComposite")
            tree_data.links.new(rl.outputs["Image"], g.inputs["Image"])
            tree_data.links.new(g.outputs["Image"], comp.inputs["Image"])
        except Exception as err:  # noqa: BLE001 - the Blender API varies
            print(f"[!] Compositor glare skipped: {err}")

    def write_dump(self, path, scene, duration, frame_end):
        write_dump(
            path, scene,
            duration=duration, frame_end=frame_end, fps=self.fps,
            scene_name=self.file.name, production=self.root.name,
        )

    def apply_override_render(self, scene) -> None:
        """Resolution/samples from the CLI; defaults follow job.env."""
        scale_2 = self.cli.scale if self.cli.scale and self.cli.scale > 0 else 1.0
        width = self.cli.width if self.cli.width else round(self.res_x * scale_2)
        height = (self.cli.height if self.cli.height
                  else round(self.res_y * scale_2))
        scene.render.resolution_x = max(16, int(width))
        scene.render.resolution_y = max(16, int(height))
        if self.cli.samples:
            scene.eevee.taa_render_samples = max(1, int(self.cli.samples))

    def save_blend(self) -> None:
        _need_bpy()
        os.makedirs(self.blend_dir, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(self.blend_out))
        print(f"[OK] scene:   {self.blend_out}")

    def render_frame(self, scene, frame: int, path) -> str:
        _need_bpy()
        folder = os.path.dirname(os.path.abspath(path))
        os.makedirs(folder, exist_ok=True)
        scene.frame_set(frame)
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        print(f"[OK] frame {frame} → {path}")
        return str(path)

    def path_still_default(self, frame: int) -> str:
        return str(self.blend_dir / "stills" / f"f_{frame:04d}.png")

    def anim_range(self, frame_end: int) -> tuple[int, int]:
        return anim_range(self.cli.rentang, self.cli.start, self.cli.end,
                            frame_end)

    # ------------------------------------------------------------
    # Modes
    # ------------------------------------------------------------
    def run(self, build, *, need_cues=False):
        """Build the scene via `build(kit, context)`, then render per mode."""
        _need_bpy()
        scene = self.reset()

        duration, source = self.duration_narration()
        frame_video = max(1, round(duration * self.fps))
        # The scene always renders one guard frame. The video only uses frames
        # 1..N; frame N+1 must equal frame 1 and proves that the N -> 1 step
        # is a normal step, not a jump.
        frame_end = frame_video + 1
        os.makedirs(self.blend_dir, exist_ok=True)
        cues = self.cues() if need_cues else None

        context = Context(
            self, scene, duration, source, frame_end, cues,
            frame_video=frame_video,
        )
        build(self, context)

        if "flash_peaks_json" not in scene:
            # Flash registry: objects whose scale peaks for 1–2 frames must be
            # recorded here so qa_scene.py can tell an intentional flash from
            # an unwanted scale spike.
            scene["flash_peaks_json"] = "[]"

        if self.cli.dump:
            self.write_dump(self.cli.dump, scene, duration, frame_end)

        if self.mode == "none":
            print(f"[OK] none mode: scene built without rendering "
                  f"({frame_video} video frames + 1 guard @ {self.fps}fps, "
                  f"{duration:.2f}s)")
            return

        if self.mode == "blend":
            self.save_blend()
            print(f"[OK] duration: {duration:.2f}s → {frame_video} video frames "
                  f"+ 1 guard ({frame_end} renders) @ {self.fps}fps ({source})")
            return

        if self.mode == "build":
            scene.frame_set(min(self.preview_frame, frame_end))
            scene.render.filepath = str(self.preview_png)
            bpy.ops.render.render(write_still=True)
            print(f"[OK] preview: {self.preview_png}")
            self.save_blend()
            print(f"[OK] duration: {duration:.2f}s → {frame_video} video frames "
                  f"+ 1 guard ({frame_end} renders) @ {self.fps}fps ({source})")
            return

        # Directed render modes: still / list / anim.
        self.apply_override_render(scene)
        if self.cli.save_blend:
            self.save_blend()

        if self.mode == "still":
            if self.cli.frame is not None:
                frame = max(1, min(frame_end, int(self.cli.frame)))
            elif self.cli.time is not None:
                frame = frame_from_time(self.cli.time, self.fps, frame_end)
            else:
                frame = min(self.preview_frame, frame_end)
            path = self.cli.out or self.path_still_default(frame)
            self.render_frame(scene, frame, path)
            print(f"[OK] duration: {duration:.2f}s → {frame_video} video frames "
                  f"+ 1 guard ({frame_end} renders) @ {self.fps}fps ({source})")
            return

        if self.mode == "list":
            if not self.cli.frames:
                raise SystemExit("ERROR: list mode needs --frames 1,20,40.")
            frames = frame_list(self.cli.frames, frame_end)
            out_dir = self.cli.out_dir or str(self.blend_dir / "stills")
            os.makedirs(out_dir, exist_ok=True)
            for frame in frames:
                self.render_frame(scene, frame,
                                  os.path.join(out_dir, f"f_{frame:04d}.png"))
            print(f"[OK] {len(frames)} frame → {out_dir}")
            print(f"[OK] duration: {duration:.2f}s → {frame_video} video frames "
                  f"+ 1 guard ({frame_end} renders) @ {self.fps}fps ({source})")
            return

        if self.mode == "anim":
            start_2, end_2 = self.anim_range(frame_end)
            out_dir = self.cli.out_dir or str(self.root / "03-plate")
            os.makedirs(out_dir, exist_ok=True)
            scene.frame_start = start_2
            scene.frame_end = end_2
            # Blender appends the 4-digit frame number after this prefix.
            scene.render.filepath = os.path.join(out_dir, "f_")
            print(f"[OK] anim: frame {start_2}–{end_2} → {out_dir}/f_####.png")
            bpy.ops.render.render(animation=True)
            print(f"[OK] duration: {duration:.2f}s → {frame_video} video frames "
                  f"+ 1 guard ({frame_end} renders) @ {self.fps}fps ({source})")
            return

        raise SystemExit(f"ERROR: unknown mode {self.mode!r}.")


# ============================================================
# Introspection dump
# ============================================================
def _has_fcurve(obj, data_path: str) -> bool:
    ad = getattr(obj, "animation_data", None)
    act = getattr(ad, "action", None) if ad else None
    if act is None:
        return False
    try:
        return any(fc.data_path == data_path for fc in act.fcurves)
    except (AttributeError, RuntimeError):
        return False


def _parent_camera(obj):
    parent = getattr(obj, "parent", None)
    while parent is not None:
        if getattr(parent, "type", "") == "CAMERA":
            return parent.name
        parent = getattr(parent, "parent", None)
    return None


def _count_keyframe() -> int:
    total = 0
    for act in bpy.data.actions:
        try:
            total += sum(len(fc.keyframe_points) for fc in act.fcurves)
        except (AttributeError, RuntimeError):
            continue
    return total


def _transitions(vis: list[bool], frames: list[int]) -> list[dict]:
    """Visibility transitions (true = visible) for the motion strip preview."""
    if not vis:
        return []
    result = []
    previous = vis[0]
    for f, value in zip(frames, vis):
        if value != previous:
            result.append({"frame": f, "visible": bool(value)})
            previous = value
    return result


def write_dump(path, scene, *, duration: float, frame_end: int, fps: int,
               scene_name: str, production: str) -> None:
    """Write scene introspection to JSON so QA does not need to import bpy.

    Only objects with visibility/scale animation and camera children are
    sampled per frame; for static objects a count is enough.
    """
    _need_bpy()
    frames = list(range(1, frame_end + 1))
    video_frames = max(1, frame_end - 1)
    kams = [o for o in bpy.data.objects if o.type == "CAMERA"]

    vis_objs = []
    scale_objs = []
    hud_objs = []
    for obj in bpy.data.objects:
        if obj.type == "CAMERA":
            continue
        parent_kam = _parent_camera(obj)
        if parent_kam or bool(obj.get("qa_hud", False)):
            hud_objs.append(obj)
        if (_has_fcurve(obj, "hide_render") or parent_kam
                or obj.get("qa_hud", False)):
            vis_objs.append(obj)
        if _has_fcurve(obj, "scale") or obj.get("qa_flash", False):
            scale_objs.append(obj)

    data_kam = {
        cam.name: {"name": cam.name, "location": [], "ortho": [],
                   "rotation": []}
        for cam in kams
    }
    data_vis = {obj.name: [] for obj in vis_objs}
    data_scale = {obj.name: [] for obj in scale_objs}

    for f in frames:
        scene.frame_set(f)
        for cam in kams:
            item = data_kam[cam.name]
            loc = cam.matrix_world.translation
            item["location"].append([round(loc.x, 6), round(loc.y, 6),
                                     round(loc.z, 6)])
            item["ortho"].append(round(float(cam.data.ortho_scale), 6))
            # Quaternions are compared as an angle by qa_scene: rounding to 6
            # decimals turns an identical pose into ~0.0014 rad, which reads as
            # a loop defect. Keep full precision; JSON stays compact enough.
            quat = cam.matrix_world.to_quaternion()
            item["rotation"].append([float(quat.w), float(quat.x),
                                     float(quat.y), float(quat.z)])
        for obj in vis_objs:
            data_vis[obj.name].append(not bool(obj.hide_render))
        for obj in scale_objs:
            s = obj.scale
            data_scale[obj.name].append([round(s.x, 6), round(s.y, 6),
                                         round(s.z, 6)])

    objects = []
    for obj in bpy.data.objects:
        parent_kam = _parent_camera(obj)
        is_hud = bool(parent_kam or obj.get("qa_hud", False))
        if (obj.name not in data_vis and not is_hud
                and obj.name not in data_scale):
            continue
        item = {
            "name": obj.name,
            "type": obj.type,
            "parent": obj.parent.name if obj.parent else None,
            "parent_camera": parent_kam,
            "hud": is_hud,
        }
        if obj.name in data_vis:
            item["visibility"] = data_vis[obj.name]
            item["visibility_events"] = _transitions(data_vis[obj.name], frames)
        if obj.name in data_scale:
            item["scale"] = data_scale[obj.name]
            item["scale_keyed"] = True
        objects.append(item)

    # Seam samples: frames 1, 2, N, and guard N+1. qa_scene uses them to
    # confirm identical endpoints and no velocity reversal at the seam.
    loop_frames = sorted({1, 2, max(1, frame_end - 1), frame_end})
    loop_samples = []
    for f in loop_frames:
        scene.frame_set(f)
        for obj in bpy.data.objects:
            if obj.type == "CAMERA":
                continue
            mat = [round(float(v), 6) for row in obj.matrix_world for v in row]
            sample = {
                "name": obj.name,
                "type": obj.type,
                "frame": f,
                "matrix": mat,
                "hide_render": bool(obj.hide_render),
            }
            if obj.type == "LIGHT":
                sample["energy"] = round(float(obj.data.energy), 6)
                sample["color"] = [round(float(v), 6)
                                   for v in obj.data.color]
            loop_samples.append(sample)

    markers = []
    for m in scene.timeline_markers:
        markers.append({
            "name": m.name,
            "frame": int(m.frame),
            "camera": m.camera.name if m.camera else None,
        })

    models_used = []
    try:
        raw_model = scene.get("models_used_json", "[]")
        models_used = (json.loads(raw_model)
                       if isinstance(raw_model, str)
                       else list(raw_model))
    except (TypeError, ValueError):
        print(f"[!] invalid models_used_json: {raw_model!r}")

    registry = []
    raw = scene.get("flash_peaks_json", "[]")
    try:
        registry = json.loads(raw) if isinstance(raw, str) \
            else list(raw)
    except (TypeError, ValueError):
        print(f"[!] invalid flash_peaks_json: {raw!r}")

    dump = {
        "ok": True,
        "scene": scene_name,
        "production": production,
        "fps": fps,
        "dur": round(duration, 4),
        "frame_start": 1,
        "frame_end": frame_end,
        "video_frames": video_frames,
        "loop": {
            "video_frames": video_frames,
            "guard_frame": frame_end,
            "samples": loop_samples,
        },
        "counts": {
            "objects": len(bpy.data.objects),
            "meshes": len([o for o in bpy.data.objects if o.type == "MESH"]),
            "materials": len(bpy.data.materials),
            "cameras": len(kams),
            "lights": len([o for o in bpy.data.objects
                           if o.type == "LIGHT"]),
            "keyframes": _count_keyframe(),
            "animated_objects": len([o for o in bpy.data.objects
                                     if getattr(o, "animation_data", None)]),
            "models_used": len(models_used),
        },
        "cameras": [data_kam[c.name] for c in kams],
        "objects": objects,
        "markers": markers,
        "models": models_used,
        "flash_peaks_registered": registry,
    }

    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(dump, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"[OK] dump:    {path}")


# ============================================================
# Entry point
# ============================================================
def run(build, file, *, argv=None, need_cues=False):
    """Shared entry point for a production scene.

    `build(kit, context)` fills the scene (objects, cameras, markers,
    render); the kit handles duration, mode, dump, and render.
    """
    kit = Kit(file, argv=argv)
    kit.run(build, need_cues=need_cues)
    return kit
