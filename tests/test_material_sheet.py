"""Material variants render into one labelled sheet, and a tile is applied by its label."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))

import material_sheet as ms

FIXTURE = """
import bpy, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, location=(0, 0, 0.5))
bpy.context.object.name = "Vase"
bpy.ops.mesh.primitive_plane_add(size=4)
bpy.context.object.name = "Floor"
bpy.ops.mesh.primitive_cube_add(location=(3, 0, 0.5))
block = bpy.context.object
block.name = "Block"
block.data.uv_layers.remove(block.data.uv_layers[0])
bpy.ops.object.light_add(type="SUN", rotation=(0.7, 0.2, 0.4))
scene.render.engine = "CYCLES"
scene.render.resolution_x, scene.render.resolution_y = 1600, 1200
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
"""

READ = """
import bpy, json
o = bpy.data.objects["Vase"]
print("RESULT", json.dumps(dict(material=o.active_material.name, floor=len(bpy.data.objects["Floor"].data.materials))))
"""


def options(**values):
    base = dict(variants=None, variant=None, material=None, materials=None, vary=None)
    base.update(values)
    return SimpleNamespace(**base)


class VariantTest(unittest.TestCase):
    def test_vary_expands_into_labelled_tiles(self):
        tiles = ms.build_variants(options(materials=["bronze", "painted_iron"], vary="wear=0.2,0.8"))
        self.assertEqual([t["label"] for t in tiles], ["A", "B", "C", "D"])
        self.assertEqual(tiles[1]["settings"], {"material": "bronze", "wear": 0.8})
        self.assertEqual(ms.label_for(26), "AA")

    def test_named_variants_and_legacy_material_keys(self):
        tiles = ms.build_variants(options(variant=["worn:material=bronze,wear=0.9", "material=eiche"]))
        self.assertEqual(tiles[0]["label"], "worn")
        self.assertEqual(tiles[1]["settings"], {"material": "oak"})

    def test_vary_expands_texture_variants(self):
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / "color.png"
            image.write_bytes(b"png")
            tiles = ms.build_variants(options(variant=[f"brick:albedo={image}"], vary="tiling=1,4"))
        self.assertEqual([t["label"] for t in tiles], ["brick-1", "brick-4"])
        self.assertEqual(tiles[1]["settings"]["tiling"], 4.0)

    def test_invalid_variants_name_the_problem(self):
        for kwargs, text in ((dict(variant=["material=bronze,wear=2"]), "wear"),
                             (dict(variant=["material=unobtainium"]), "unknown material"),
                             (dict(variant=["colour=red"]), "key=value"),
                             (dict(vary="wear=0.1"), "--vary needs"),
                             (dict(material="oak", vary="tiling=1,2"), "albedo"),
                             (dict(variant=["a:material=oak", "a:material=bronze"]), "twice"),
                             (dict(variant=["material=oak,tiling=2"]), "albedo"),
                             (dict(materials=["oak"], vary="wear=0.1,0.5"), "wear only")):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, text):
                ms.build_variants(options(**kwargs))


def blender_path():
    try:
        from studio import blender
        return blender()
    except ValueError:
        return None


@unittest.skipUnless(blender_path(), "Blender not found")
class SheetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        script = self.tmp / "fixture.py"
        script.write_text(FIXTURE)
        subprocess.run([blender_path(), "--background", "--python", str(script), "--", str(self.tmp / "scene.blend")],
                       check=True, capture_output=True)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_one_run_renders_a_sheet_and_a_tile_is_applied_by_label(self):
        out = self.tmp / "sheet"
        result = subprocess.run([sys.executable, str(SCRIPTS / "material_sheet.py"), "render",
                                 str(self.tmp / "scene.blend"), str(out), "--object", "Vase",
                                 "--material", "bronze", "--vary", "wear=0.1,0.5,0.9", "--size", "64",
                                 "--samples", "2", "--exposure", "0.5"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = json.loads((out / "sheet.json").read_text())
        self.assertEqual(sheet["blender_starts"], 1)
        self.assertEqual([t["label"] for t in sheet["tiles"]], ["A", "B", "C"])
        self.assertEqual(sheet["tiles"][2]["settings"], {"material": "bronze", "wear": 0.9})
        self.assertEqual(sheet["resolution"], [64, 48])
        self.assertEqual(sheet["exposure"], 0.5)
        self.assertEqual(sheet["camera"], "Material sheet camera")
        self.assertTrue((out / "sheet.png").is_file())
        for tile in sheet["tiles"]:
            self.assertTrue((out / tile["image"]).is_file())

        result = subprocess.run([sys.executable, str(SCRIPTS / "material_sheet.py"), "apply", str(out / "sheet.json"),
                                 "C", str(self.tmp / "scene.blend"), str(self.tmp / "chosen.blend")],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        read = self.tmp / "read.py"
        read.write_text(READ)
        text = subprocess.run([blender_path(), "--background", str(self.tmp / "chosen.blend"), "--python", str(read)],
                              capture_output=True, text=True, check=True).stdout
        data = json.loads(text.split("RESULT ", 1)[1].splitlines()[0])
        self.assertEqual(data, {"material": "Studio · bronze", "floor": 0})

        result = subprocess.run([sys.executable, str(SCRIPTS / "material_sheet.py"), "apply", str(out / "sheet.json"),
                                 "Z", str(self.tmp / "scene.blend"), str(self.tmp / "none.blend")],
                                capture_output=True, text=True)
        self.assertIn("Labels: A, B, C", result.stderr)

        # The sheet added its own camera, so the rig cannot be placed in the camera-less source.
        lit = self.tmp / "lit"
        subprocess.run([sys.executable, str(SCRIPTS / "material_sheet.py"), "render", str(self.tmp / "scene.blend"),
                        str(lit), "--object", "Vase", "--material", "oak", "--size", "32", "--samples", "1",
                        "--rig", "soft"], check=True, capture_output=True)
        result = subprocess.run([sys.executable, str(SCRIPTS / "material_sheet.py"), "apply", str(lit / "sheet.json"),
                                 "A", str(self.tmp / "scene.blend"), str(self.tmp / "lit.blend"), "--with-light"],
                                capture_output=True, text=True)
        self.assertIn("Add a camera", result.stderr)
        self.assertFalse((self.tmp / "lit.blend").exists())

    def test_relative_paths_stay_in_the_working_folder(self):
        result = subprocess.run([sys.executable, str(SCRIPTS / "material_sheet.py"), "render", "scene.blend",
                                 "work/sheet", "--object", "Vase", "--materials", "oak", "--size", "32",
                                 "--samples", "1"], cwd=self.tmp, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in ("tile-A.png", "sheet.png", "sheet.json"):
            self.assertTrue((self.tmp / "work/sheet" / name).is_file(), name)

    def test_library_materials_that_need_uvs_are_checked(self):
        result = subprocess.run([sys.executable, str(SCRIPTS / "material_sheet.py"), "render",
                                 str(self.tmp / "scene.blend"), str(self.tmp / "uv"), "--object", "Block",
                                 "--variant", "material=eye", "--size", "32"], capture_output=True, text=True)
        self.assertIn("need a UV layout", result.stderr)


if __name__ == "__main__":
    unittest.main()
