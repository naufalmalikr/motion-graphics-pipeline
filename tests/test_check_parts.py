"""Unit tests for `scripts/check_parts.py` — parts.json ↔ GLB contract.

Run from the repo root:
    .venv/bin/python -m unittest tests.test_check_parts -v

No Blender needed: a tiny helper writes a valid binary glTF (12-byte header +
JSON chunk with 4-byte padding), which is enough for the validator, since it
only reads the JSON chunk.
"""

import contextlib
import io
import json
import math
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_parts as cp  # noqa: E402


# ============================================================
# Synthetic GLB
# ============================================================
def glb_bytes(document: dict) -> bytes:
    """Encode `document` as a valid GLB: header + padded JSON chunk."""
    payload = json.dumps(document, separators=(",", ":")).encode("utf-8")
    payload += b" " * (-len(payload) % 4)  # JSON chunks pad with spaces
    chunk = struct.pack("<II", len(payload), cp.CHUNK_JSON) + payload
    header = struct.pack("<4sII", b"glTF", 2, 12 + len(chunk))
    return header + chunk


def write_glb(path: Path, document: dict) -> Path:
    path.write_bytes(glb_bytes(document))
    return path


def factory(morph: bool = True) -> dict:
    """Nodes/meshes for a two-part object; morph node optional."""
    meshes = [{"name": "Housing_Cover", "primitives": [{"attributes": {}}]}]
    nodes = [{"name": "Housing_Cover", "mesh": 0}]

    if morph:
        meshes.append({
            "name": "Fan_Blade",
            "primitives": [{"attributes": {}, "targets": [{}]}],
            "extras": {"targetNames": ["Bend"]},
        })
        nodes.append({"name": "Fan_Blade", "mesh": 1})
    else:
        meshes.append({"name": "Fan_Blade",
                       "primitives": [{"attributes": {}}]})
        nodes.append({"name": "Fan_Blade", "mesh": 1})
    return {"asset": {"version": "2.0"}, "nodes": nodes, "meshes": meshes}


def parts(morph: bool = True, role: str | None = None) -> dict:
    """Matching parts.json for `factory()`; `role` overrides the morph role."""
    fan = {
        "role": role or ("morph" if morph else "static"),
        "pivot": [0.0, 0.4, 0.0],
        "bbox": [[-0.2, 0.0, -0.05], [0.2, 0.8, 0.05]],
        "anchors": {"front": [0.0, 0.4, 0.05]},
        "morph_targets": ["Bend"] if morph else [],
        "shape_keys": ["Bend"] if morph else [],
    }
    return {
        "schema": 1,
        "glb": "assets/scene.glb",
        "units": "m", "up": "Y", "front": "+Z",
        "required": ["Housing_Cover", "Fan_Blade"],
        "objects": {
            "Housing_Cover": {
                "role": "hide",
                "pivot": [0.0, 0.2, 0.0],
                "bbox": [[-0.4, 0.0, -0.15], [0.4, 0.4, 0.15]],
                "anchors": {"front": [0.0, 0.2, 0.15]},
                "morph_targets": [],
                "shape_keys": [],
            },
            "Fan_Blade": fan,
        },
    }


def statuses(results, check_id: str) -> list[str]:
    return [r["status"] for r in results if r["id"] == check_id]


def detail(results, check_id: str) -> str:
    return " ".join(r["detail"] for r in results if r["id"] == check_id)


class ContractCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "assets").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def glb(self, document: dict) -> Path:
        return write_glb(self.dir / "assets" / "scene.glb", document)

    def write_parts(self, data: dict) -> Path:
        path = self.dir / "parts.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path


class TestGlbReader(ContractCase):
    def test_reads_json_chunk(self):
        path = self.glb(factory())
        document = cp.read_gltf_json(path)
        self.assertEqual(len(document["nodes"]), 2)

    def test_rejects_non_glb(self):
        path = self.dir / "scene.glb"
        path.write_bytes(b"not a glb at all")
        with self.assertRaises(ValueError):
            cp.read_gltf_json(path)

    def test_rejects_length_mismatch(self):
        raw = bytearray(glb_bytes(factory()))
        raw[8:12] = struct.pack("<I", 999)
        path = self.dir / "scene.glb"
        path.write_bytes(bytes(raw))
        with self.assertRaises(ValueError):
            cp.read_gltf_json(path)


class TestPositive(ContractCase):
    def test_matching_contract_passes(self):
        results = cp.validate(parts(), factory())
        failed = [r for r in results if r["status"] == "FAIL"]
        self.assertEqual(failed, [], failed)
        self.assertIn("PASS", statuses(results, "nodes_required"))
        self.assertIn("PASS", statuses(results, "nodes_orphans"))
        self.assertIn("PASS", statuses(results, "pivot:Fan_Blade"))
        self.assertIn("PASS", statuses(results, "morph:Fan_Blade"))

    def run_cli(self, argv):
        with contextlib.redirect_stdout(io.StringIO()):
            return cp.main(argv)

    def test_cli_writes_qa_report(self):
        root = self.dir / "produksi"
        (root / "02-three" / "assets").mkdir(parents=True)
        write_glb(root / "02-three" / "assets" / "scene.glb", factory())
        (root / "02-three" / "parts.json").write_text(
            json.dumps(parts()), encoding="utf-8")
        code = self.run_cli(["--production", str(root)])
        self.assertEqual(code, 0)
        report = root / "06-output" / "qa" / "parts.json"
        self.assertTrue(report.is_file())
        self.assertTrue(json.loads(report.read_text())["ok"])

    def test_explicit_paths(self):
        glb = self.glb(factory())
        path = self.write_parts(parts())
        self.assertEqual(
            self.run_cli(["--parts", str(path), "--glb", str(glb)]), 0)

    def test_missing_parts_fails(self):
        code = self.run_cli(["--parts", str(self.dir / "nope.json"),
                             "--glb", str(self.glb(factory()))])
        self.assertEqual(code, 1)


class TestRequiredNames(ContractCase):
    def test_missing_required_name_is_rejected(self):
        """Negative case (a): a required name the GLB does not have."""
        document = factory()
        document["nodes"] = [n for n in document["nodes"]
                             if n["name"] != "Fan_Blade"]
        results = cp.validate(parts(), document)
        self.assertIn("FAIL", statuses(results, "nodes_required"))
        self.assertIn("Fan_Blade", detail(results, "nodes_required"))

    def test_required_name_that_is_not_a_mesh_is_rejected(self):
        document = factory()
        document["nodes"][1]["mesh"] = None  # Fan_Blade becomes a parent
        results = cp.validate(parts(), document)
        self.assertIn("FAIL", statuses(results, "required_mesh"))
        self.assertIn("Fan_Blade", detail(results, "required_mesh"))

    def test_empty_required_list_is_rejected(self):
        """An empty `required` makes nodes_required/required_mesh vacuous.

        Both iterate the list, so zero entries report PASS over nothing and the
        whole name contract becomes a no-op. author_kit always writes at least
        one required part, so an empty list is a real defect, not an empty set.
        """
        spec = parts()
        spec["required"] = []
        results = cp.validate(spec, factory())
        self.assertIn("FAIL", statuses(results, "required"))
        self.assertIn("nothing", detail(results, "required"))

    def test_empty_required_list_exits_non_zero(self):
        spec = parts()
        spec["required"] = []
        glb = self.glb(factory())
        path = self.write_parts(spec)
        with contextlib.redirect_stdout(io.StringIO()):
            code = cp.main(["--parts", str(path), "--glb", str(glb)])
        self.assertEqual(code, 1)

    def test_transform_parents_are_not_orphans(self):
        document = factory()
        document["nodes"].append({"name": "Empty_Root",
                                  "children": [0, 1]})
        results = cp.validate(parts(), document)
        # A node without a mesh is a transform parent, ignored by the contract.
        self.assertIn("PASS", statuses(results, "nodes_orphans"))


class TestPivotAndBbox(ContractCase):
    def test_pivot_outside_bbox_is_rejected(self):
        """Negative case (b): a pivot that does not lie in the object bbox."""
        data = parts()
        data["objects"]["Fan_Blade"]["pivot"] = [0.0, 2.0, 0.0]
        results = cp.validate(data, factory())
        self.assertIn("FAIL", statuses(results, "pivot:Fan_Blade"))
        self.assertIn("outside", detail(results, "pivot:Fan_Blade"))

    def test_pivot_within_tolerance_passes(self):
        data = parts()
        data["objects"]["Fan_Blade"]["pivot"] = [0.0, 0.8009, 0.0]
        results = cp.validate(data, factory())
        self.assertIn("PASS", statuses(results, "pivot:Fan_Blade"))

    def test_anchor_outside_bbox_is_rejected(self):
        data = parts()
        data["objects"]["Housing_Cover"]["anchors"]["wrong"] = [9, 9, 9]
        results = cp.validate(data, factory())
        self.assertIn("FAIL", statuses(results, "anchors:Housing_Cover"))
        self.assertIn("wrong", detail(results, "anchors:Housing_Cover"))

    def test_non_finite_pivot_is_rejected(self):
        data = parts()
        data["objects"]["Fan_Blade"]["pivot"] = [0.0, math.inf, 0.0]
        results = cp.validate(data, factory())
        self.assertIn("FAIL", statuses(results, "pivot:Fan_Blade"))
        self.assertIn("finite", detail(results, "pivot:Fan_Blade"))

    def test_inverted_bbox_is_rejected(self):
        data = parts()
        data["objects"]["Fan_Blade"]["bbox"] = [[0.2, 0.0, -0.05],
                                                [-0.2, 0.8, 0.05]]
        results = cp.validate(data, factory())
        self.assertIn("FAIL", statuses(results, "bbox:Fan_Blade"))

    def test_malformed_bbox_is_rejected(self):
        data = parts()
        data["objects"]["Fan_Blade"]["bbox"] = [[0, 0], [1, 1]]
        results = cp.validate(data, factory())
        self.assertIn("FAIL", statuses(results, "bbox:Fan_Blade"))


class TestMorph(ContractCase):
    def test_morph_role_without_target_is_rejected(self):
        """Negative case (c): role=morph but the GLB mesh has no targets."""
        data = parts(morph=False, role="morph")
        results = cp.validate(data, factory(morph=False))
        self.assertIn("FAIL", statuses(results, "morph:Fan_Blade"))
        self.assertIn("0 morph targets", detail(results, "morph:Fan_Blade"))

    def test_morph_target_name_must_match(self):
        data = parts()
        data["objects"]["Fan_Blade"]["morph_targets"] = ["Wrong"]
        data["objects"]["Fan_Blade"]["shape_keys"] = ["Wrong"]
        results = cp.validate(data, factory())
        self.assertIn("FAIL", statuses(results, "morph:Fan_Blade"))
        self.assertIn("Wrong", detail(results, "morph:Fan_Blade"))

    def test_missing_target_names_is_a_warning(self):
        document = factory()
        document["meshes"][1]["extras"] = {}
        results = cp.validate(parts(), document)
        self.assertIn("WARN", statuses(results, "morph:Fan_Blade"))

    def test_shape_key_count_disagrees(self):
        data = parts()
        data["objects"]["Fan_Blade"]["morph_targets"] = ["Bend", "Fold"]
        results = cp.validate(data, factory())
        self.assertIn("FAIL", statuses(results, "keys:Fan_Blade"))


class TestNamesAndOrphans(ContractCase):
    def test_duplicate_node_names_are_rejected(self):
        document = factory()
        document["nodes"].append({"name": "Fan_Blade", "mesh": 1})
        results = cp.validate(parts(), document)
        self.assertIn("FAIL", statuses(results, "nodes_unique"))
        self.assertIn("Fan_Blade", detail(results, "nodes_unique"))

    def test_bad_name_pattern_is_rejected(self):
        data = parts()
        data["objects"]["fan blade"] = data["objects"].pop("Fan_Blade")
        results = cp.validate(data, factory())
        self.assertIn("FAIL", statuses(results, "names_pattern"))
        self.assertIn("fan blade", detail(results, "names_pattern"))

    def test_unlisted_glb_mesh_is_rejected(self):
        document = factory()
        document["meshes"].append(
            {"name": "Extra", "primitives": [{"attributes": {}}]})
        document["nodes"].append({"name": "Extra", "mesh": 2})
        results = cp.validate(parts(), document)
        self.assertIn("FAIL", statuses(results, "nodes_orphans"))
        self.assertIn("Extra", detail(results, "nodes_orphans"))

    def test_parts_object_missing_from_glb_is_rejected(self):
        data = parts()
        data["objects"]["Ghost"] = dict(data["objects"]["Fan_Blade"])
        data["required"] = ["Housing_Cover", "Fan_Blade", "Ghost"]
        results = cp.validate(data, factory())
        self.assertIn("FAIL", statuses(results, "nodes_objects"))
        self.assertIn("Ghost", detail(results, "nodes_objects"))

    def test_schema_must_be_one(self):
        data = parts()
        data["schema"] = 2
        results = cp.validate(data, factory())
        self.assertIn("FAIL", statuses(results, "schema"))

    def test_unknown_role_is_rejected(self):
        data = parts()
        data["objects"]["Fan_Blade"]["role"] = "spin"
        results = cp.validate(data, factory())
        self.assertIn("FAIL", statuses(results, "role:Fan_Blade"))


if __name__ == "__main__":
    unittest.main()


class BboxProvenanceTest(unittest.TestCase):
    """A fabricated bbox must not pass just because the pivot sits inside it.

    Regression: check_parts.py used to validate pivot-in-bbox against the
    CLAIMED bbox only, so a parts.json that consistently invented a 1 m cube
    scored 182 pass / 0 fail. The check now compares against POSITION accessor
    bounds transformed by the node's TRS.
    """

    def _glb_with_position(self, translation, *, rotation=None):
        # One mesh, one POSITION accessor with real min/max.
        return {
            "asset": {"version": "2.0"},
            "accessors": [
                {"type": "VEC3", "componentType": 5126, "count": 2,
                 "min": [-0.5, 0.0, -0.25], "max": [0.5, 1.0, 0.25]},
            ],
            "nodes": [{"name": "Body", "mesh": 0,
                       "translation": translation,
                       **({"rotation": rotation} if rotation else {})}],
            "meshes": [{"primitives": [
                {"attributes": {"POSITION": 0}}]}],
        }

    def _parts(self, bbox, pivot):
        return {
            "schema": 1, "glb": "assets/scene.glb",
            "units": "m", "up": "Y", "front": "+Z",
            "required": ["Body"],
            "objects": {"Body": {
                "role": "static", "pivot": pivot, "bbox": bbox,
                "anchors": {}, "morph_targets": [], "shape_keys": [],
            }},
        }

    def test_correct_bbox_passes(self):
        glb = self._glb_with_position([0.0, 2.0, 0.0])
        # Accessor bounds + translation.
        parts = self._parts([[-0.5, 2.0, -0.25], [0.5, 3.0, 0.25]],
                            [0.0, 2.0, 0.0])
        results = cp.validate(parts, glb)
        self.assertEqual(statuses(results, "bbox_glb:Body"), ["PASS"],
                         detail(results, "bbox_glb:Body"))
        self.assertEqual(statuses(results, "pivot:Body"), ["PASS"])

    def test_fabricated_bbox_fails(self):
        glb = self._glb_with_position([0.0, 2.0, 0.0])
        # A plausible-looking but invented box; the pivot is inside it, which
        # is exactly the case that used to slip through.
        parts = self._parts([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]],
                            [0.5, 0.5, 0.5])
        results = cp.validate(parts, glb)
        self.assertEqual(statuses(results, "bbox_glb:Body"), ["FAIL"],
                         detail(results, "bbox_glb:Body"))

    def test_rotation_is_applied(self):
        # 90 degrees about Z: x -> y, y -> -x. A 0.5 half-width in x becomes a
        # 0.5 half-height in y, so the AABB is swapped.
        import math
        s = math.sin(math.pi / 4)
        rot = [0.0, 0.0, s, s]
        glb = self._glb_with_position([0.0, 0.0, 0.0], rotation=rot)
        # Local x in [-0.5,0.5], y in [0,1] rotates to x in [-1,0], y in [-0.5,0.5]
        parts = self._parts([[-1.0, -0.5, -0.25], [0.0, 0.5, 0.25]],
                            [-0.5, 0.0, 0.0])
        results = cp.validate(parts, glb)
        self.assertEqual(statuses(results, "bbox_glb:Body"), ["PASS"],
                         detail(results, "bbox_glb:Body"))

    def test_no_position_accessor_warns_not_passes(self):
        glb = {"asset": {"version": "2.0"},
               "nodes": [{"name": "Body", "mesh": 0}],
               "meshes": [{"primitives": [{"attributes": {}}]}]}
        parts = self._parts([[-1, -1, -1], [1, 1, 1]], [0, 0, 0])
        results = cp.validate(parts, glb)
        self.assertEqual(statuses(results, "bbox_glb:Body"), ["WARN"])
