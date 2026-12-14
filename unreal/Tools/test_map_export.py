"""Contract tests for the map handoff, independent of Unreal and Godot."""
import copy
import json
from pathlib import Path
import struct
import tempfile
import unittest

from map_export import MAPS, read_export


def fixture(map_id):
    xf = [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]
    return {
        "walls": [{"xf": xf, "material": "M0"}],
        "materials": {"M0": {}}, "models": [{"src": "res://asset.glb", "xf": xf}],
        "doors": [], "lights": [], "decals": [], "multimesh": [{"name": "mm0", "instances": [xf]}],
        "layout": {
            "id": map_id, "version": 1, "index": MAPS.index(map_id), "bounds": [-1, -1, 10, 10],
            "floor_y": [0, 3.2], "wall_height": 3, "upper_floor_voids": [],
            "rooms": [{"name": "Café", "floor": 0, "rect": [0, 0, 3, 5]}],
            "sites": [{"name": "Site", "a": "Café", "b": "Café", "a_pos": [1, 0, 1], "b_pos": [2, 0, 1]}],
            "attack_spawns": [{"name": "Rue", "pos": [1, 0, 0], "look": [2, 0, 0]}], "cameras": [],
        },
    }


class ReadExportTest(unittest.TestCase):
    def setUp(self):
        target = tempfile.TemporaryDirectory()
        self.addCleanup(target.cleanup)
        self.root = Path(target.name)

    def write(self, map_id, data, complete=True):
        folder = self.root / map_id
        folder.mkdir(exist_ok=True)
        (folder / f"{map_id}.json").write_text(json.dumps(data), encoding="utf-8")
        glb = struct.pack("<4sIIII", b"glTF", 2, 24, 4, 0x4E4F534A) + b"{}  "
        (folder / "shell.glb").write_bytes(glb if complete else glb[:-1])
        (folder / "mm0.glb").write_bytes(glb)
        return folder

    def test_all_map_ids(self):
        for map_id in MAPS:
            with self.subTest(map_id=map_id):
                data = fixture(map_id)
                folder = self.write(map_id, data)
                self.assertEqual(read_export(self.root, map_id), (folder, data))

    def test_legacy_is_pavillon_only(self):
        for map_id in ("pavillon", "depot"):
            data = fixture(map_id)
            del data["layout"]
            self.write(map_id, data)
        read_export(self.root, "pavillon", allow_legacy_pavillon=True)
        with self.assertRaisesRegex(ValueError, "layout header"):
            read_export(self.root, "depot", allow_legacy_pavillon=True)

    def test_invalid_export_does_not_pass_preflight(self):
        for field, value, message in (
            ("id", "depot", "layout header"), ("bounds", [1, 2, 0, 4], "bounds"),
            ("floor_y", [3.2, 0], "heights"), ("index", 5, "layout header"),
        ):
            with self.subTest(field=field):
                data = copy.deepcopy(fixture("riviera"))
                data["layout"][field] = value
                self.write("riviera", data)
                with self.assertRaisesRegex(ValueError, message):
                    read_export(self.root, "riviera")
        data = fixture("riviera")
        data["layout"]["sites"][0]["a"] = "missing"
        self.write("riviera", data)
        with self.assertRaisesRegex(ValueError, "invalid a room"):
            read_export(self.root, "riviera")
        self.write("riviera", fixture("riviera"), complete=False)
        with self.assertRaisesRegex(ValueError, "shell.glb"):
            read_export(self.root, "riviera")

    def test_missing_multimesh_fails(self):
        folder = self.write("canopee", fixture("canopee"))
        (folder / "mm0.glb").unlink()
        with self.assertRaisesRegex(ValueError, "mm0.glb"):
            read_export(self.root, "canopee")


if __name__ == "__main__":
    unittest.main()
