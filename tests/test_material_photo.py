"""A surface photograph becomes a seamless, evenly lit and physically sized material."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))

import material_photo as mp


def surface(size=320, seed=3):
    """A stone-like albedo pattern with small and medium features, in linear values."""
    rng = np.random.default_rng(seed)
    noise = rng.normal(size=(size, size))
    detail = mp.smooth(noise, 2, wrap=True) * 6 + mp.smooth(noise, 9, wrap=True) * 14
    base = np.array([0.32, 0.26, 0.19])
    return np.clip(base * (1 + 0.35 * detail[..., None]), 0.01, 0.95)


def photograph(albedo, falloff=1.6, cast=(1.15, 1.0, 0.78)):
    """Light the albedo with a diagonal falloff and a warm cast, and add a gray card."""
    size = albedo.shape[0]
    y, x = np.mgrid[:size, :size + 40] / size
    light = 2.0 ** (-falloff * (0.6 * x + 0.4 * y))
    scene = np.concatenate([albedo, np.full((size, 40, 3), 0.18)], axis=1)
    return scene * light[..., None] * np.array(cast)


def write(linear, path):
    Image.fromarray(np.round(mp.to_srgb(linear) * 255).astype(np.uint8)).save(path)


class MaterialPhotoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.albedo = surface()
        self.photo = self.tmp / "wall.png"
        write(photograph(self.albedo), self.photo)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_tool(self, *extra, name="out"):
        out = self.tmp / name
        result = subprocess.run([sys.executable, str(SCRIPTS / "material_photo.py"), str(self.photo), str(out),
                                 "--width", "0.5", "--crop", "0,0,320,320", "--maps-only", *extra],
                                capture_output=True, text=True)
        return out, result

    def color_error(self, out):
        color = mp.to_linear(np.asarray(Image.open(out / "color.png"), dtype=np.float64) / 255)
        truth = self.albedo
        # Compare the color distribution: the tile is rearranged, so compare means and spread.
        return float(np.abs(color.mean((0, 1)) - truth.mean((0, 1))).sum()
                     + np.abs(mp.luminance(color).std() - mp.luminance(truth).std()))

    def test_neutral_reference_removes_light_falloff_and_color_cast(self):
        out, result = self.run_tool("--neutral", "325,150,30,20", "--neutral-value", "0.18")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((out / "material.json").read_text())
        self.assertEqual(report["tile_size_m"], [0.5, 0.5])
        self.assertIn("Balanced", report["color"]["certainty"])
        self.assertGreater(report["lighting"]["light_falloff_stops"], 0.6)
        self.assertLess(report["edge_step"]["after"]["edge"], report["edge_step"]["before"]["edge"] / 3)
        self.assertLess(report["edge_step"]["after"]["ratio"], 1.5)
        corrected = self.color_error(out)
        # The uncorrected photo crop for comparison.
        raw = mp.to_linear(np.asarray(Image.open(self.photo), dtype=np.float64)[:, :320] / 255)
        raw_error = float(np.abs(raw.mean((0, 1)) - self.albedo.mean((0, 1))).sum()
                          + np.abs(mp.luminance(raw).std() - mp.luminance(self.albedo).std()))
        self.assertLess(corrected * 2, raw_error)
        self.assertTrue((out / "preview.png").is_file())
        self.assertEqual(report["relief"]["source"], "none")

    def test_without_reference_the_color_is_marked_uncertain(self):
        out, result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((out / "material.json").read_text())
        self.assertTrue(report["color"]["certainty"].startswith("Uncertain"))
        self.assertIn("Uncertain", result.stdout)

    def test_estimated_relief_is_labelled_and_a_supplied_one_is_used(self):
        out, result = self.run_tool("--relief", "estimate")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((out / "material.json").read_text())
        self.assertEqual(report["relief"]["source"], "estimate")
        self.assertEqual(report["maps"]["normal"], "normal-estimate.png")
        self.assertIn("not measured", result.stdout)
        Image.fromarray(np.full((64, 64), 128, np.uint8)).save(self.tmp / "height.png")
        out, result = self.run_tool("--height-map", str(self.tmp / "height.png"), name="recipe")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((out / "material.json").read_text())
        self.assertEqual(report["relief"]["source"], "supplied")
        self.assertEqual(report["maps"]["height"], "height.png")

    def test_correction_limit_keeps_large_natural_variation(self):
        # Half dark, half light stone: a real color change, not lighting.
        albedo = self.albedo.copy()
        albedo[:, 160:] *= 3
        write(np.concatenate([albedo, albedo[:, :40]], axis=1), self.photo)
        out, result = self.run_tool("--max-correction", "0.25")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((out / "material.json").read_text())
        self.assertLessEqual(report["lighting"]["largest_correction_stops"], 0.25)
        self.assertTrue(report["warnings"])
        color = np.asarray(Image.open(out / "color.png"), dtype=np.float64)
        halves = mp.luminance(color[:, :100]).mean(), mp.luminance(color[:, 180:280]).mean()
        self.assertGreater(abs(halves[0] - halves[1]), 25)
        out, result = self.run_tool("--flatten", "0", name="off")
        report = json.loads((out / "material.json").read_text())
        self.assertEqual(report["lighting"]["largest_correction_stops"], 0)

    def test_invalid_inputs_name_the_option(self):
        out, result = self.run_tool("--crop", "0,0,999,10")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--crop", result.stderr)
        out, result = self.run_tool("--neutral-value", "0.18", name="b")
        self.assertIn("--neutral", result.stderr)

    @unittest.skipUnless(os.environ.get("LOKALSTUDIO_BLENDER") or shutil.which("blender"), "Blender not found")
    def test_blender_material_has_physical_size_and_packed_maps(self):
        out = self.tmp / "blend"
        subprocess.run([sys.executable, str(SCRIPTS / "material_photo.py"), str(self.photo), str(out),
                        "--width", "0.5", "--crop", "0,0,320,320", "--relief", "estimate"], check=True)
        check = self.tmp / "check.py"
        check.write_text(
            "import bpy, json\n"
            "m = bpy.data.materials[0]\n"
            "nodes = m.node_tree.nodes\n"
            "images = [n for n in nodes if n.type == 'TEX_IMAGE']\n"
            "print('RESULT', json.dumps(dict(size=list(m['lokalstudio_tile_size_m']),"
            " packed=all(n.image.packed_file for n in images), box=all(n.projection == 'BOX' for n in images),"
            " bump=[n.label for n in nodes if n.type == 'BUMP'], fake=m.use_fake_user)))\n")
        sys.path.insert(0, str(SCRIPTS))
        from studio import blender
        text = subprocess.run([blender(), "--background", str(out / "material.blend"), "--python", str(check)],
                              capture_output=True, text=True, check=True).stdout
        data = json.loads(text.split("RESULT ", 1)[1].splitlines()[0])
        self.assertEqual(data["size"], [0.5, 0.5])
        self.assertTrue(data["packed"] and data["box"] and data["fake"])
        self.assertEqual(data["bump"], ["Estimated relief"])


if __name__ == "__main__":
    unittest.main()
