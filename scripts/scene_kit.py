#!/usr/bin/env python3
"""scene_kit.py — primitif scene Blender yang dipakai semua produksi.

Kit ini memegang hal yang sama untuk semua film:

- konfigurasi produksi: `job.env` lewat `jobcfg.py`, kata/`cues.py`, durasi
  narasi, dan path aset (`02-blender/`, `04-audio/`, `03-plate/`);
- material Principled/emission dan primitif (kubus, bidang, silinder, torus,
  bola, teks);
- kamera orthographic dengan target tracking, lampu area, marker kamera;
- visibilitas per shot (`hide_render` + keyframe) dan helper animasi
  scale/fade/pop;
- setup render EEVEE (resolusi, FPS, SPP, view transform, glare);
- mode scene (`build`, `blend`, `none`, `still`, `list`, `anim`), override
  render, dump introspeksi untuk `qa_scene.py`.

Konten film tinggal di `production/<slug>/02-blender/scene.py`:

    from scene_kit import jalankan

    def bangun(kit, ktx):
        kit.dunia((0.925, 0.905, 0.855), 0.55)
        ...

    if __name__ == "__main__":
        jalankan(bangun, __file__, butuh_cues=True)

Modul ini **tidak** membutuhkan Blender saat diimpor: `bpy` diimpor secara
opsional, dan fungsi murni (parsing frame, jadwal visibilitas) bisa diuji di
unit test tanpa Blender. Fungsi yang menyentuh `bpy` memberi error jelas
kalau dijalankan di luar Blender.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import wave
from dataclasses import dataclass
from pathlib import Path

try:  # Blender menyediakan bpy; unit test/QA tidak.
    import bpy
except ImportError:  # pragma: no cover - hanya jalur non-Blender
    bpy = None


MODE_SCENE = ("build", "blend", "none", "still", "list", "anim")

# Palet netral untuk template; produksi boleh punya palet sendiri.
COL_BG = (0.925, 0.905, 0.855)


# ============================================================
# Fungsi murni (bisa diuji tanpa Blender)
# ============================================================
def _butuh_bpy() -> None:
    if bpy is None:
        raise SystemExit(
            "ERROR: scene_kit butuh Blender (bpy). Jalankan lewat "
            "`blender -b --python <scene.py>`."
        )


def _impor_file_model(path: Path) -> None:
    """Impor satu file model ke scene aktif (GLB/glTF diutamakan)."""
    _butuh_bpy()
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
            f"ERROR: format model {ext or '(kosong)'} tidak didukung: {path}"
        )


def find_repo(start_2: Path) -> Path:
    """Naik sampai menemukan `scripts/jobcfg.py` (root repo)."""
    for p in [Path(start_2), *Path(start_2).parents]:
        if (p / "scripts" / "jobcfg.py").is_file():
            return p
    raise SystemExit(
        "ERROR: scripts/jobcfg.py tidak ditemukan. "
        "Jalankan file ini dari dalam repo motion-graphics-pipeline."
    )


def script_arguments(argv=None) -> list[str]:
    """Argumen setelah `--` (milik Blender, bukan milik script).

    Tanpa `--` tidak ada argumen script sama sekali; jangan menganggap
    argumen Blender (`-b`, `--python`, path file) sebagai mode scene.
    """
    argv = list(sys.argv if argv is None else argv)
    if "--" not in argv:
        return []
    return argv[argv.index("--") + 1:]


def scene_parser() -> argparse.ArgumentParser:
    """Parser argumen mode scene; tanpa argumen berarti `build`."""
    p = argparse.ArgumentParser(
        prog="scene.py",
        description="Bangun scene produksi dan render sesuai mode.",
    )
    p.add_argument("mode", nargs="?", default="build", choices=MODE_SCENE,
                   help="mode scene (default: build)")
    p.add_argument("--time", type=float,
                   help="mode still: detik narasi yang mau dirender")
    p.add_argument("--frame", type=int,
                   help="mode still: nomor frame yang mau dirender")
    p.add_argument("--frames", default="",
                   help="mode list: daftar frame, contoh 1,20,40")
    p.add_argument("--range", dest="rentang", default="",
                   help="mode anim: rentang frame A-B")
    p.add_argument("--start", type=int, help="mode anim: frame awal")
    p.add_argument("--end", type=int, help="mode anim: frame akhir")
    p.add_argument("--out", help="mode still: path file PNG")
    p.add_argument("--out-dir", dest="out_dir",
                   help="mode list/anim: folder output")
    p.add_argument("--width", type=int, help="override lebar render")
    p.add_argument("--height", type=int, help="override tinggi render")
    p.add_argument("--scale", type=float, default=1.0,
                   help="skala resolusi (0.25 = 270x480 dari 1080x1920)")
    p.add_argument("--samples", type=int, help="override EEVEE samples")
    p.add_argument("--duration", type=float,
                   help="override durasi narasi (detik)")
    p.add_argument("--dump", help="tulis introspeksi scene ke JSON")
    p.add_argument("--save-blend", action="store_true",
                   help="simpan .blend juga pada mode still/list/anim")
    return p


def frame_from_time(seconds: float, fps: int, frame_end: int) -> int:
    """Detik narasi → frame scene (frame 1 = detik 0, pola cue yang sama)."""
    return max(1, min(frame_end, round(float(seconds) * fps)))


def frame_list(text_2: str, frame_end: int) -> list[int]:
    """Parse `1,20,40` / `1-5,20` menjadi daftar frame unik dan terurut."""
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
    """Rentang mode anim dari --range A-B, --start/--end, atau penuh."""
    awal, akhir = 1, frame_end
    if text_2:
        text_2 = str(text_2).replace(":", "-")
        if "-" not in text_2[1:]:
            raise SystemExit(f"ERROR: --range {text_2!r} harus berbentuk A-B.")
        a, b = text_2.split("-", 1)
        awal, akhir = int(a), int(b)
    if start is not None:
        awal = start
    if end is not None:
        akhir = end
    awal = max(1, min(frame_end, awal))
    akhir = max(1, min(frame_end, akhir))
    if akhir < awal:
        awal, akhir = akhir, awal
    return awal, akhir


def visibility_schedule(ranges, fps: int, frame_end: int,
                       duration: float) -> list[tuple[int, bool]]:
    """Keyframe visibilitas `(frame, terlihat)` untuk satu objek.

    Aturannya: objek tersembunyi di frame 1, muncul di awal tiap rentang
    shot, lalu hilang di akhir shot (kecuali shot terakhir menyentuh akhir
    film). Objek tetap `hide_render=False` setelah semua keyframe supaya
    pratinjau di frame terakhir benar.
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
# Konfigurasi produksi + path
# ============================================================
@dataclass(frozen=True)
class Konteks:
    """Yang dibutuhkan konten scene setelah kit siap."""

    kit: "Kit"
    scene: object
    duration: float
    source: str
    frame_end: int
    cues: object | None
    # Frame video (N). frame_end = N + 1: frame guard N+1 = frame 1, tidak
    # diencode. Default None untuk pemanggil lama; Kit.jalankan selalu mengisi.
    frame_video: int | None = None


@dataclass(frozen=True)
class ModelRef:
    """Hasil `Kit.model()`: root kosong + objek impor + metadata lisensi."""

    root: object
    objects: tuple
    model: object
    path: Path

    @property
    def id(self) -> str:
        return self.model.id

    @property
    def all(self) -> tuple:
        """Root + objek, siap dipakai `visibilitas()`."""
        return (self.root, *self.objects)


class Kit:
    """Satu scene produksi: konfigurasi, path, dan primitif Blender.

    `file` adalah path `production/<slug>/02-blender/scene.py` (atau
    `template/02-blender/scene.py.example`). Produksi diturunkan dari posisi
    file: `file.parents[1]` harus berisi `01-research/`.
    """

    def __init__(self, file, argv=None):
        self.file = Path(file).resolve()
        self.repo_root = find_repo(self.file.parent)
        scripts = self.repo_root / "scripts"
        if str(scripts) not in sys.path:
            sys.path.insert(0, str(scripts))

        from cues import Cues  # noqa: WPS433 (impor setelah sys.path)
        from jobcfg import load as load_jobcfg

        self._Cues = Cues
        self.root = self.file.parents[1]
        if not (self.root / "01-research").is_dir():
            raise SystemExit(
                f"ERROR: {self.root} bukan folder produksi (01-research/ tidak ada).\n"
                "       Scene per produksi harus di production/<slug>/02-blender/."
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
        # FPS/SPP dibaca jobcfg; environment sudah menang di sana.
        self.fps = int(self.konfigurasi["FPS"])
        self.samples = int(self.konfigurasi["SPP"])
        self.preview_frame = int(os.environ.get("PREVIEW_FRAME", 1))

    # ------------------------------------------------------------
    # Path aset
    # ------------------------------------------------------------
    def path_asset(self, *part) -> Path:
        """Path relatif ke folder produksi (`.../04-audio/words.json`)."""
        return self.root.joinpath(*part)

    # ------------------------------------------------------------
    # Model 3D open source
    # ------------------------------------------------------------
    def list_models(self):
        """Semua model dari `01-research/models.json` (bisa kosong)."""
        import model_kit
        return model_kit.load(self.root)

    def has_model(self, model_id: str) -> bool:
        """True kalau model terdaftar di manifest produksi."""
        return any(m.id == model_id for m in self.list_models())

    def model(self, model_id: str, location=(0, 0, 0), size=1.0,
              scale=1.0, rotation=(0, 0, 0), name=None, material=None,
              align_data="base", center=True) -> ModelRef:
        """Impor model open source dari cache, normalisasi, dan tempatkan.

        `size` adalah panjang sisi terpanjang setelah diskalakan (scalar),
        atau tuple `(x, y, z)` untuk skala non-seragam. `align`:
        `base` (alas di z=0), `center` (pusat di z=0), atau `none`.
        `rotation` dalam radian (Euler XYZ). Material asli dipertahankan
        kecuali `material` diberikan.

        Model harus sudah disiapkan:
            python scripts/model_kit.py -p production/<slug> siapkan
        """
        _butuh_bpy()
        import model_kit

        entri = model_kit.find(self.root, model_id)
        path = entri.path(self.root)
        if not path.is_file():
            raise SystemExit(
                f"ERROR: model {model_id!r} belum ada di cache: {path}\n"
                "       Jalankan: python scripts/model_kit.py "
                f"-p {self.root} siapkan"
            )

        before = set(bpy.data.objects)
        bpy.ops.object.select_all(action="DESELECT")
        _impor_file_model(path)
        bpy.context.view_layer.update()

        new = [o for o in bpy.data.objects if o not in before]
        # Kamera/lampu dari model tidak boleh mengubah lighting produksi.
        for obj in list(new):
            if obj.type in {"CAMERA", "LIGHT"}:
                bpy.data.objects.remove(obj, do_unlink=True)
        new = [o for o in new if o.name in bpy.data.objects]
        mesh = [o for o in new if o.type == "MESH"]
        if not mesh:
            raise SystemExit(
                f"ERROR: model {model_id!r} tidak menghasilkan mesh: {path}"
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
                f"ERROR: bounding box model {model_id!r} tidak valid: {dimension}"
            )

        if isinstance(size, (tuple, list)):
            if len(size) != 3:
                raise SystemExit("ERROR: size tuple harus (x, y, z).")
            faktor = tuple(float(size[i]) / dimension[i] for i in range(3))
        else:
            faktor = (float(size) / max(dimension),) * 3
        if scale != 1.0:
            faktor = tuple(f * float(scale) for f in faktor)

        if align_data not in ("base", "center", "none"):
            raise SystemExit("ERROR: align harus base, center, atau none.")
        offset = [0.0, 0.0, 0.0]
        if center:
            offset[0] = -(minimum[0] + maximum[0]) / 2
            offset[1] = -(minimum[1] + maximum[1]) / 2
        if align_data == "base":
            offset[2] = -minimum[2]
        elif align_data == "center":
            offset[2] = -(minimum[2] + maximum[2]) / 2

        # Geser objek level atas sebelum parenting; anak-anaknya ikut.
        level_top = [o for o in new if o.parent not in new]
        for obj in level_top:
            obj.location.x += offset[0]
            obj.location.y += offset[1]
            obj.location.z += offset[2]

        root = self.empty(name or f"model_{model_id}")
        for obj in level_top:
            obj.parent = root
        root.scale = faktor
        root.rotation_euler = rotation
        root.location = location

        if material is not None:
            for obj in mesh:
                obj.data.materials.clear()
                obj.data.materials.append(material)

        meta = entri.meta()
        root["model_id"] = entri.id
        root["model_title"] = entri.title
        root["model_author"] = entri.author
        root["model_license"] = entri.license
        root["model_source"] = entri.source
        root["model_credit"] = entri.credit
        if not any(m.get("id") == entri.id for m in self.models_used):
            self.models_used.append(meta)
        bpy.context.scene["models_used_json"] = json.dumps(
            self.models_used, ensure_ascii=False
        )
        bpy.context.view_layer.update()
        print(
            f"[OK] model 3D: {entri.id} — {entri.title} "
            f"({entri.license_name})"
        )
        return ModelRef(root=root, objects=tuple(new), model=entri, path=path)

    # ------------------------------------------------------------
    # Durasi + cues
    # ------------------------------------------------------------
    def duration_narration(self) -> tuple[float, str]:
        """Durasi film + sumbernya (argumen, jobcfg, atau wav)."""
        if self.cli.duration:
            return self.cli.duration, "argumen --duration"

        # Angka utama dari jobcfg: OFFSET + words.dur + TAIL.
        if self.words_json.exists():
            return self.konfigurasi["DUR"], "jobcfg (words.json)"

        # Cadangan: words.json belum ada, narasi sudah ada.
        if self.narasi_rapi.exists():
            try:
                with wave.open(str(self.narasi_rapi), "rb") as wav:
                    seconds = wav.getnframes() / wav.getframerate()
                return seconds + 0.05, "narration-clean.wav"
            except (OSError, wave.Error) as err:
                print(f"[!] Gagal baca {self.narasi_rapi}: {err}")

        return (self.konfigurasi["DUR"],
                "jobcfg (TARGET_DUR, narasi belum ada)")

    def cues(self):
        """`cues.Cues` produksi; gagal jelas kalau words.json belum ada."""
        if not self.words_json.exists():
            raise SystemExit(
                f"ERROR: {self.words_json} belum ada. Jalankan tahap 2 "
                "(TTS/align) sebelum membangun scene."
            )
        return self._Cues(
            words_path=self.words_json,
            script_path=(self.script_json
                         if self.script_json.exists() else None),
        )

    # ------------------------------------------------------------
    # Scene dasar
    # ------------------------------------------------------------
    def reset(self):
        """Kosongkan scene (factory settings) dan kembalikan scene aktif."""
        _butuh_bpy()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        return bpy.context.scene

    def world(self, color_2, kekuatan=0.55):
        """World satu warna latar (node Background)."""
        _butuh_bpy()
        scene = bpy.context.scene
        world = bpy.data.worlds.new("World")
        scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes["Background"]
        bg.inputs[0].default_value = (*color_2, 1.0)
        bg.inputs[1].default_value = kekuatan
        return world

    # ------------------------------------------------------------
    # Material
    # ------------------------------------------------------------
    def material(self, name, color, roughness=0.45, metallic=0.0,
                 emission=0.0):
        """Material Principled; `emission` > 0 memakai warna yang sama."""
        _butuh_bpy()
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
        """Material murni memancarkan warna; basis hitam supaya tidak
        tercampur cahaya studio."""
        _butuh_bpy()
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.5
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
        return mat

    # ------------------------------------------------------------
    # Primitif + objek
    # ------------------------------------------------------------
    def cube(self, size, location, material=None, rot=(0, 0, 0), bevel=0.0):
        """Kubus skala `size` (x, y, z), opsional bevel 3 segmen."""
        _butuh_bpy()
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
        """Bidang datar (lantai studio)."""
        _butuh_bpy()
        bpy.ops.mesh.primitive_plane_add(size=size, location=location)
        obj = bpy.context.object
        if material:
            obj.data.materials.append(material)
        return obj

    def cylinder(self, radius, depth, location, vertices=48, material=None,
                 rot=(0, 0, 0)):
        _butuh_bpy()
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
        _butuh_bpy()
        bpy.ops.mesh.primitive_torus_add(
            major_radius=major_radius, minor_radius=minor_radius,
            location=location, rotation=rot,
        )
        obj = bpy.context.object
        if material:
            obj.data.materials.append(material)
        return obj

    def sphere(self, radius, location, material=None):
        _butuh_bpy()
        bpy.ops.mesh.primitive_uv_sphere_add(radius=radius,
                                             location=location)
        obj = bpy.context.object
        if material:
            obj.data.materials.append(material)
        return obj

    def text(self, content, location, material=None, size=1.0, rot=(0, 0, 0)):
        """Objek teks 3D (bukan overlay)."""
        _butuh_bpy()
        bpy.ops.object.text_add(location=location, rotation=rot)
        obj = bpy.context.object
        obj.data.body = content
        obj.data.size = size
        if material:
            obj.data.materials.append(material)
        return obj

    def empty(self, name, location=(0, 0, 0)):
        """Objek kosong (root grup, target kamera/lampu)."""
        _butuh_bpy()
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
    # Kamera + cahaya + marker
    # ------------------------------------------------------------
    def camera(self, name, location, target_location, ortho_scale):
        """Kamera orthographic yang selalu menatap target (TRACK_TO)."""
        _butuh_bpy()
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

    def lamp(self, location_2, energy, size_2, color_2, target, tipe='AREA'):
        """Lampu area yang menatap target."""
        _butuh_bpy()
        bpy.ops.object.light_add(type=tipe, location=location_2)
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
        """Marker timeline pada detik narasi, opsional menunjuk kamera."""
        _butuh_bpy()
        scene = bpy.context.scene
        marker = scene.timeline_markers.new(
            name_2, frame=max(1, round(float(seconds) * self.fps)))
        if camera is not None:
            marker.camera = camera
        return marker

    # ------------------------------------------------------------
    # Visibilitas + animasi
    # ------------------------------------------------------------
    def visibility(self, objects, ranges, frame_end, duration):
        """Sembunyikan objek di luar shot-nya supaya frame tetap bersih."""
        _butuh_bpy()
        schedule = visibility_schedule(ranges, self.fps, frame_end, duration)
        for obj in objects:
            for frame, visible in schedule:
                obj.hide_render = not visible
                obj.keyframe_insert("hide_render", frame=frame)
            obj.hide_render = False

    def scale_key(self, obj, frame, scale_2):
        """Keyframe scale seragam pada satu frame."""
        _butuh_bpy()
        if hasattr(scale_2, "__len__"):
            obj.scale = tuple(scale_2)
        else:
            obj.scale = (scale_2, scale_2, scale_2)
        obj.keyframe_insert("scale", frame=frame)
        return obj

    def fade(self, obj, start_2, finished, dari=0.0, to=1.0):
        """Fade 3D berbasis scale.

        Blender/EEVEE tidak memudarkan objek solid tanpa shader khusus;
        helper ini menyembunyikan objek dengan scale kecil, bukan alpha.
        """
        _butuh_bpy()
        self.scale_key(obj, start_2, dari)
        self.scale_key(obj, finished, to)
        return obj

    def pop(self, obj, frame, dari=0.0, to=1.0, dur_frames=6,
            overshoot=1.06):
        """Pop-in scale singkat (dari → overshoot → ke)."""
        _butuh_bpy()
        center_2 = frame + max(1, round(dur_frames / 2))
        end_2 = frame + max(2, dur_frames)
        self.scale_key(obj, frame, dari)
        self.scale_key(obj, center_2, to * overshoot)
        self.scale_key(obj, end_2, to)
        return obj

    def shift_repeated(self, obj, axis, start_2, end_2, period, frame_end):
        """Gerak bolak-balik periodik (dipakai animasi mekanis)."""
        _butuh_bpy()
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
        """EEVEE + resolusi/FPS dari job.env, opsional glare compositor."""
        _butuh_bpy()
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
        # Bloom halus untuk layar emissive dan highlight logam.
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
        except Exception as err:  # noqa: BLE001 - Blender API bervariasi
            print(f"[!] Compositor glare dilewati: {err}")

    def write_dump(self, path, scene, duration, frame_end):
        write_dump(
            path, scene,
            duration=duration, frame_end=frame_end, fps=self.fps,
            scene_name=self.file.name, production=self.root.name,
        )

    def apply_override_render(self, scene) -> None:
        """Resolusi/samples dari CLI; default mengikuti job.env."""
        scale_2 = self.cli.scale if self.cli.scale and self.cli.scale > 0 else 1.0
        width = self.cli.width if self.cli.width else round(self.res_x * scale_2)
        height = (self.cli.height if self.cli.height
                  else round(self.res_y * scale_2))
        scene.render.resolution_x = max(16, int(width))
        scene.render.resolution_y = max(16, int(height))
        if self.cli.samples:
            scene.eevee.taa_render_samples = max(1, int(self.cli.samples))

    def save_blend(self) -> None:
        _butuh_bpy()
        os.makedirs(self.blend_dir, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(self.blend_out))
        print(f"[OK] scene:   {self.blend_out}")

    def render_frame(self, scene, frame: int, path) -> str:
        _butuh_bpy()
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
    # Mode
    # ------------------------------------------------------------
    def run(self, build, *, butuh_cues=False):
        """Bangun scene lewat `bangun(kit, konteks)`, lalu render per mode."""
        _butuh_bpy()
        scene = self.reset()

        duration, source = self.duration_narration()
        frame_video = max(1, round(duration * self.fps))
        # Scene selalu merender satu frame guard. Video hanya memakai frame
        # 1..N; frame N+1 harus sama dengan frame 1 dan menjadi bukti bahwa
        # langkah N -> 1 adalah langkah normal, bukan lompatan.
        frame_end = frame_video + 1
        os.makedirs(self.blend_dir, exist_ok=True)
        cues = self.cues() if butuh_cues else None

        konteks = Konteks(
            self, scene, duration, source, frame_end, cues,
            frame_video=frame_video,
        )
        build(self, konteks)

        if "flash_peaks_json" not in scene:
            # Registri flash: objek yang scale-nya memuncak 1–2 frame harus
            # dicatat di sini supaya qa_scene.py bisa membedakan flash
            # disengaja dari scale yang tidak diinginkan.
            scene["flash_peaks_json"] = "[]"

        if self.cli.dump:
            self.write_dump(self.cli.dump, scene, duration, frame_end)

        if self.mode == "none":
            print(f"[OK] mode none: scene dibangun tanpa render "
                  f"({frame_video} frame video + 1 guard @ {self.fps}fps, "
                  f"{duration:.2f}s)")
            return

        if self.mode == "blend":
            self.save_blend()
            print(f"[OK] durasi:  {duration:.2f}s → {frame_video} frame video "
                  f"+ 1 guard ({frame_end} render) @ {self.fps}fps ({source})")
            return

        if self.mode == "build":
            scene.frame_set(min(self.preview_frame, frame_end))
            scene.render.filepath = str(self.preview_png)
            bpy.ops.render.render(write_still=True)
            print(f"[OK] preview: {self.preview_png}")
            self.save_blend()
            print(f"[OK] durasi:  {duration:.2f}s → {frame_video} frame video "
                  f"+ 1 guard ({frame_end} render) @ {self.fps}fps ({source})")
            return

        # Mode render terarah: still / list / anim.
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
            print(f"[OK] durasi:  {duration:.2f}s → {frame_video} frame video "
                  f"+ 1 guard ({frame_end} render) @ {self.fps}fps ({source})")
            return

        if self.mode == "list":
            if not self.cli.frames:
                raise SystemExit("ERROR: mode list butuh --frames 1,20,40.")
            frames = frame_list(self.cli.frames, frame_end)
            out_dir = self.cli.out_dir or str(self.blend_dir / "stills")
            os.makedirs(out_dir, exist_ok=True)
            for frame in frames:
                self.render_frame(scene, frame,
                                  os.path.join(out_dir, f"f_{frame:04d}.png"))
            print(f"[OK] {len(frames)} frame → {out_dir}")
            print(f"[OK] durasi:  {duration:.2f}s → {frame_video} frame video "
                  f"+ 1 guard ({frame_end} render) @ {self.fps}fps ({source})")
            return

        if self.mode == "anim":
            start_2, end_2 = self.anim_range(frame_end)
            out_dir = self.cli.out_dir or str(self.root / "03-plate")
            os.makedirs(out_dir, exist_ok=True)
            scene.frame_start = start_2
            scene.frame_end = end_2
            # Blender menambahkan nomor frame 4 digit setelah prefiks ini.
            scene.render.filepath = os.path.join(out_dir, "f_")
            print(f"[OK] anim: frame {start_2}–{end_2} → {out_dir}/f_####.png")
            bpy.ops.render.render(animation=True)
            print(f"[OK] durasi:  {duration:.2f}s → {frame_video} frame video "
                  f"+ 1 guard ({frame_end} render) @ {self.fps}fps ({source})")
            return

        raise SystemExit(f"ERROR: mode {self.mode!r} tidak dikenal.")


# ============================================================
# Dump introspeksi
# ============================================================
def _punya_fcurve(obj, data_path: str) -> bool:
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


def _transisi(vis: list[bool], frames: list[int]) -> list[dict]:
    """Transisi visibilitas (true = terlihat) untuk preview motion strip."""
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
    """Tulis introspeksi scene ke JSON supaya QA tidak perlu impor bpy.

    Hanya objek yang punya animasi visibilitas/scale dan anak kamera yang
    disampel per frame; objek statis cukup dihitung jumlahnya.
    """
    _butuh_bpy()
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
        if (_punya_fcurve(obj, "hide_render") or parent_kam
                or obj.get("qa_hud", False)):
            vis_objs.append(obj)
        if _punya_fcurve(obj, "scale") or obj.get("qa_flash", False):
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
            quat = cam.matrix_world.to_quaternion()
            item["rotation"].append([round(quat.w, 6), round(quat.x, 6),
                                     round(quat.y, 6), round(quat.z, 6)])
        for obj in vis_objs:
            data_vis[obj.name].append(not bool(obj.hide_render))
        for obj in scale_objs:
            s = obj.scale
            data_scale[obj.name].append([round(s.x, 6), round(s.y, 6),
                                         round(s.z, 6)])

    objek = []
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
            item["visibility_events"] = _transisi(data_vis[obj.name], frames)
        if obj.name in data_scale:
            item["scale"] = data_scale[obj.name]
            item["scale_keyed"] = True
        objek.append(item)

    # Sampel seam: frame 1, 2, N, dan guard N+1. Dipakai qa_scene untuk
    # memastikan endpoint identik dan kecepatan tidak berbalik di sambungan.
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
        print(f"[!] models_used_json tidak valid: {raw_model!r}")

    registri = []
    raw = scene.get("flash_peaks_json", "[]")
    try:
        registri = json.loads(raw) if isinstance(raw, str) \
            else list(raw)
    except (TypeError, ValueError):
        print(f"[!] flash_peaks_json tidak valid: {raw!r}")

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
        "objects": objek,
        "markers": markers,
        "models": models_used,
        "flash_peaks_registered": registri,
    }

    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(dump, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"[OK] dump:    {path}")


# ============================================================
# Entry point
# ============================================================
def run(build, file, *, argv=None, butuh_cues=False):
    """Entry point bersama scene produksi.

    `bangun(kit, konteks)` mengisi scene (objek, kamera, marker, render);
    kit yang menangani durasi, mode, dump, dan render.
    """
    kit = Kit(file, argv=argv)
    kit.run(build, butuh_cues=butuh_cues)
    return kit
