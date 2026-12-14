import json
import re
import struct
import tempfile
import unittest
from pathlib import Path

from riviera_preview import (MAP_ID, PROJECT, material_family, material_key, preflight,
                             shell_keys, texture_set, texture_sets)


class RivieraPreviewTests(unittest.TestCase):
    def write_shell(self, path, materials, used):
        doc = {"materials": [{"name": n} for n in materials],
               "meshes": [{"primitives": [{"material": i} for i in used]}]}
        data = json.dumps(doc).encode()
        data += b" " * ((-len(data)) % 4)
        path.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, len(data) + 20, len(data), b"JSON") + data)

    def test_interchange_suffixes(self):
        for name in ("M12x", "M12x_3", "Imported_m12x_3"):
            self.assertEqual(material_key(name), "M12")
        self.assertIsNone(material_key("basic"))

    def test_shell_only_requires_actual_triangles(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "shell.glb"
            self.write_shell(path, ["M0x", "M1x", "unused"], [0, 1, 0])
            self.assertEqual(shell_keys(path), {"M0", "M1"})
            self.write_shell(path, ["M0x", "M1x"], [0, 1, 9])
            with self.assertRaisesRegex(ValueError, "unassigned"):
                shell_keys(path)
            self.write_shell(path, ["M0x", "wrong"], [0, 1])
            with self.assertRaisesRegex(ValueError, "unnamed"):
                shell_keys(path)

    def test_textures_stay_scoped_to_project_assets(self):
        src = "res://assets/polyhaven/textures/floor_tiles_06/floor_tiles_06_diff_2k.jpg"
        self.assertEqual(texture_set(src), "floor_tiles_06")
        self.assertIsNone(texture_set("https://example.test/polyhaven/textures/example/file.jpg"))
        self.assertIsNone(texture_set("res://assets/polyhaven/textures/../file.jpg"))
        self.assertEqual(texture_sets({"M0": {"albedo_texture": src, "params": {"a": src}}}),
                         ["floor_tiles_06"])

    def test_material_dispatch(self):
        self.assertEqual(material_family({"kind": "standard"}), "std")
        self.assertEqual(material_family({"kind": "standard", "emission_enabled": True}), "emissive")
        self.assertEqual(material_family({"kind": "shader", "shader": "res://scripts/map/wall.gdshader"}), "wall")
        with self.assertRaisesRegex(ValueError, "unported shader"):
            material_family({"kind": "shader", "shader": "unported.gdshader"})

    @unittest.skipUnless((PROJECT / "build" / "ue_src" / MAP_ID / "riviera.json").is_file(),
                         "Generate the original Riviera export for the integration test")
    def test_original_export_preflight_and_unknown_slot(self):
        folder, dump, sources, sets, keys = preflight()
        self.assertEqual(dump["layout"]["id"], MAP_ID)
        self.assertTrue({"M0", "M1"} <= keys)
        self.assertIn("floor_tiles_06", sets)
        self.assertTrue(all(v.is_file() for v in sources.values()))
        self.assertGreater(len(dump["models"]), len(sources))
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / MAP_ID
            out.mkdir()
            (out / "riviera.json").write_bytes((folder / "riviera.json").read_bytes())
            self.write_shell(out / "shell.glb", ["M999999x"], [0])
            with self.assertRaisesRegex(ValueError, re.escape("missing shell materials: ['M999999']")):
                preflight(exports=Path(temp))


if __name__ == "__main__":
    unittest.main()
