"""Material recipes: validation, reproducible and tileable maps, and the same pattern at every resolution."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))

import material_recipe as recipes  # noqa: E402


def starter(name):
    return recipes.load(recipes.TEMPLATES / f"{name}.json")


def low(pixels, size=32):
    image = Image.fromarray(np.uint8(np.rint(np.clip(pixels, 0, 1) * 255)))
    return np.asarray(image.resize((size, size), Image.BOX), float).ravel()


class RecipeValidationTest(unittest.TestCase):
    def test_starter_recipes_cover_wood_weave_stone_and_worn_metal(self):
        self.assertLessEqual({"oak", "linen", "granite", "worn_brass"}, set(recipes.templates()))
        kinds = {starter(name)["structure"] for name in recipes.templates()}
        self.assertLessEqual({"wood", "weave", "stone", "metal", "panel"}, kinds)
        brass = starter("worn_brass")
        self.assertIn("scratches", brass)
        self.assertIn("wear", brass)

    def test_invalid_values_name_the_field_and_allowed_range(self):
        base = {"name": "test", "structure": "wood", "tile_size": 0.4, "colors": ["AA8855"], "roughness": 0.5}
        cases = [
            ({"wood": {"ring_spacing": 0.2}}, "wood.ring_spacing: 0.2 is outside the allowed range 0.0005 to 0.05 m"),
            ({"tile_size": 0}, "tile_size: 0 is outside the allowed range 0.01 to 10 m"),
            ({"roughness": [0.8, 0.2]}, "roughness: [0.8, 0.2] must list the lower value first"),
            ({"colors": ["brown"]}, "colors[0]: 'brown' must be a hex color"),
            ({"structure": "glass"}, "structure: 'glass' must be one of wood, weave, stone, metal"),
            ({"wood": {"rings": 3}}, "wood.rings: unknown field; allowed: ring_spacing"),
            ({"scratches": {"amount": 2}}, "scratches.amount: 2 is outside the allowed range 0 to 1"),
            ({"coating": {"coverage": 0.5}}, "coating.color: required field is missing"),
            ({"stone": {}}, "stone: settings for another structure than 'wood'"),
        ]
        for change, message in cases:
            with self.subTest(change=change), self.assertRaises(recipes.RecipeError) as caught:
                recipes.validate({**base, **change})
            self.assertIn(message, str(caught.exception))
        missing = dict(base)
        del missing["tile_size"]
        with self.assertRaisesRegex(recipes.RecipeError, "tile_size: required field is missing"):
            recipes.validate(missing)

    def test_defaults_are_filled_in(self):
        recipe = recipes.validate({"name": "plain", "structure": "metal", "tile_size": 0.1, "colors": "AAB6BE",
                                   "roughness": 0.3})
        self.assertEqual(recipe["roughness"], [0.3, 0.3])
        self.assertEqual(recipe["metal"]["brushing"], 0.5)
        self.assertEqual(recipe["seed"], 0)


class RecipeMapsTest(unittest.TestCase):
    def test_same_recipe_and_seed_reproduce_the_maps(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, second, other = (Path(tmp) / name for name in ("a", "b", "c"))
            for folder in (first, second, other):
                folder.mkdir()
            recipe = starter("oak")
            recipes.write_maps(recipe, 256, first)
            recipes.write_maps(recipe, 256, second)
            recipes.write_maps({**recipe, "seed": recipe["seed"] + 1}, 256, other)
            for kind in ("color", "orm", "normal", "height"):
                name = f"oak-{kind}.png"
                self.assertEqual((first / name).read_bytes(), (second / name).read_bytes(), kind)
            self.assertNotEqual((first / "oak-color.png").read_bytes(), (other / "oak-color.png").read_bytes())
            description = json.loads((first / "material.json").read_text("utf8"))
            self.assertEqual(description["tile_size_m"], 0.4)
            self.assertEqual(description["normal_convention"], "opengl")
            with Image.open(first / "oak-height.png") as height:
                self.assertEqual(height.mode, "I;16")

    def test_every_structure_keeps_its_pattern_across_resolutions_and_tiles(self):
        for name in recipes.templates():
            recipe = starter(name)
            small, _ = recipes.generate(recipe, 256)
            large, _ = recipes.generate(recipe, 512)
            for kind in ("color", "orm"):
                with self.subTest(recipe=name, map=kind):
                    match = np.corrcoef(low(small[kind]), low(large[kind]))[0, 1]
                    self.assertGreater(match, 0.95)
            color = large["color"].mean(axis=2)
            # The step across the tile edge looks like a step between neighbouring columns inside the tile.
            inner = np.abs(np.diff(color, axis=1)).mean(axis=0)
            seam = np.abs(color[:, 0] - color[:, -1]).mean()
            with self.subTest(recipe=name, check="tile edge"):
                self.assertLessEqual(seam, np.percentile(inner, 99) * 1.05)
            for kind, pixels in large.items():
                self.assertTrue(np.isfinite(pixels).all(), kind)

    def test_wood_rings_follow_the_ring_spacing(self):
        recipe = starter("oak")
        recipe["wood"] = {**recipe["wood"], "figure": 0, "pores": 0, "fiber": 0}
        maps, _ = recipes.generate(recipe, 1024)
        profile = maps["color"].mean(axis=(0, 2))
        spectrum = np.abs(np.fft.rfft(profile - profile.mean()))
        rings = 10 + int(np.argmax(spectrum[10:]))  # skip the broad colour variation
        self.assertAlmostEqual(rings, round(recipe["tile_size"] / recipe["wood"]["ring_spacing"]), delta=2)

    def test_command_writes_maps_without_blender(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "linen"
            recipe = Path(tmp) / "linen.json"
            run = [sys.executable, str(SCRIPTS / "run_tool.py"), "material-recipe"]
            subprocess.run([*run, "new", "linen", str(recipe)], check=True, capture_output=True)
            result = subprocess.run([*run, "build", str(recipe), str(out), "--size", "256", "--maps-only"],
                                    check=True, capture_output=True, text=True)
            self.assertIn("one tile = 0.05 m", result.stdout)
            names = {p.name for p in out.iterdir()}
            self.assertEqual(names, {"linen-color.png", "linen-orm.png", "linen-normal.png", "linen-height.png",
                                     "material.json", "preview.png"})
            bad = subprocess.run([*run, "build", str(recipe), str(Path(tmp) / "x"), "--size", "64"],
                                 capture_output=True, text=True)
            self.assertEqual(bad.returncode, 2)
            self.assertIn("--size: 64 is outside the allowed range 256 to 4096", bad.stderr)


if __name__ == "__main__":
    unittest.main()
