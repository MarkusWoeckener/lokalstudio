"""The Godot import check derives its expectations from the GLB and runs Godot when available."""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))

from engine_godot import compare, expected, read_glb


def triangle_glb(path):
    """One named, untextured triangle under a translated and scaled parent node."""
    binary = struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 0)
    gltf = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
            "nodes": [{"translation": [1, 2, 3], "scale": [2, 2, 2], "children": [1]}, {"mesh": 0}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "material": 0}]}],
            "materials": [{"name": "Stone"}],
            "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3",
                           "min": [0, 0, 0], "max": [1, 1, 0]}],
            "bufferViews": [{"buffer": 0, "byteLength": len(binary)}],
            "buffers": [{"byteLength": len(binary)}]}
    text = json.dumps(gltf).encode()
    text += b" " * (-len(text) % 4)
    body = struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(binary), b"BIN\0") + binary
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body)


class GodotImportTest(unittest.TestCase):
    def test_expectations_follow_node_transforms(self):
        with tempfile.TemporaryDirectory() as directory:
            glb = Path(directory) / "tri.glb"
            triangle_glb(glb)
            found = expected(read_glb(glb))
        self.assertEqual((found["meshes"], found["triangles"]), (1, 1))
        self.assertEqual(found["materials"], {"Stone": False})
        self.assertEqual((found["lo"], found["hi"]), ([1, 2, 3], [3, 4, 3]))
        same = dict(meshes=[{}], triangles=1, materials={"Stone": False}, bounds_min=[1, 2, 3], bounds_max=[3, 4, 3])
        self.assertEqual(compare(found, same, [2, 2, 0], 0.001), [])
        scaled = {**same, "bounds_max": [5, 6, 3], "materials": {}}
        problems = compare(found, scaled, [2, 2, 0], 0.001)
        self.assertTrue(any("Material missing" in p for p in problems))
        self.assertTrue(any("Size along X" in p for p in problems))
        larger = {**same, "bounds_max": [3, 4, 9]}
        self.assertEqual(compare(found, larger, None, 0.001), ["Bounds differ on Z by 6.0000 m."])

    @unittest.skipUnless(os.environ.get("LOKALSTUDIO_GODOT") or shutil.which("godot"), "Godot is not installed")
    def test_headless_godot_import(self):
        with tempfile.TemporaryDirectory() as directory:
            glb = Path(directory) / "tri.glb"
            triangle_glb(glb)
            project = Path(directory) / "godot"
            run = subprocess.run([sys.executable, SCRIPTS / "engine_godot.py", glb, project, "--size", "2", "2", "0"],
                                 capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            result = json.loads((project / "studio-result.json").read_text("utf8"))
            self.assertTrue(result["passed"])
            self.assertEqual(result["materials"], {"Stone": False})


if __name__ == "__main__":
    unittest.main()
