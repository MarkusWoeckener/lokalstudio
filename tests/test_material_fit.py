"""Fitting a material recipe to a reference: synthetic references with known values and CC0 photographs.

The photographs in evidence/issue-136 are Poly Haven colour maps (CC0, see LICENSE.md there).
The whole file takes about a minute and a half.
"""
import copy
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"
PHOTOS = Path(__file__).resolve().parent / "evidence/issue-136"
sys.path.insert(0, str(SCRIPTS))

import material_fit  # noqa: E402
import material_recipe as recipes  # noqa: E402


def starter(name):
    return recipes.load(recipes.TEMPLATES / f"{name}.json")


class SyntheticReferenceTest(unittest.TestCase):
    """A reference rendered from known values, fitted from a starter recipe with a different look."""

    def check(self, template, structure_changes, colors, field):
        start = starter(template)
        truth = copy.deepcopy(start)
        truth[start["structure"]].update(structure_changes)
        truth["colors"], truth["seed"] = colors, 7
        width = start["tile_size"] / 2
        pixels, _, _ = material_fit.view(truth, width, size=512)
        with tempfile.TemporaryDirectory() as tmp:
            reference = Path(tmp) / "reference.png"
            Image.fromarray(np.uint8(np.rint(pixels * 255))).save(reference)
            fitted, report, images = material_fit.fit(start, reference, image_width=width)
            material_fit.write(fitted, report, images, Path(tmp))
            self.assertEqual({p.name for p in Path(tmp).iterdir()},
                             {"reference.png", "recipe.json", "report.json", "report.md", "comparison.png"})
            recipes.validate(fitted)
        kind = start["structure"]
        self.assertEqual(report["verdict"], "match", report)
        self.assertGreater(report["improvement"], 3)
        self.assertAlmostEqual(fitted[kind][field] / truth[kind][field], 1, delta=0.15)
        undetermined = {u["field"] for u in report["undetermined"]}
        self.assertLessEqual({"roughness", "metallic", "relief_depth", "seed"}, undetermined)
        self.assertNotIn("lengths", undetermined)

    def test_wood_ring_spacing(self):
        self.check("oak", {"ring_spacing": 0.007, "figure": 0.15, "pores": 0.2}, ["D8B48A", "9C7048", "5A3A20"],
                   "ring_spacing")

    def test_weave_thread_spacing(self):
        self.check("linen", {"thread_spacing": 0.0012, "gap": 0.25}, ["6E7F99", "4A586E"], "thread_spacing")


class PhotographTest(unittest.TestCase):
    """Real photographs of wood, stone, metal and fabric, and three that the structures cannot reproduce."""

    def fit(self, photo, template):
        return material_fit.fit(starter(template), PHOTOS / f"{photo}.jpg")[1]

    def test_matching_materials_improve_and_are_not_rejected(self):
        for photo, template in (("american_walnut_veneer", "oak"), ("granite_tile", "granite"),
                                ("rusty_metal_02", "worn_brass"), ("cotton_jersey", "linen")):
            with self.subTest(photo=photo):
                report = self.fit(photo, template)
                self.assertIn(report["verdict"], ("match", "approximate"), report["reasons"])
                self.assertGreater(report["improvement"], 1.4)
                self.assertLess(report["after"]["color"], 5)
                fields = {u["field"] for u in report["undetermined"]}
                self.assertIn("lengths", fields)  # no image width was given

    def test_wood_grain_direction_is_reported(self):
        report = self.fit("american_walnut_veneer", "oak")
        # The veneer's grain runs across the photograph; the recipe's grain runs up the texture.
        self.assertAlmostEqual(abs(report["rotate_material_deg"]), 90, delta=8)

    def test_structures_that_cannot_match_are_named(self):
        for photo, template in (("cobblestone_floor_01", "granite"), ("metal_plate", "worn_brass"),
                                ("denim_fabric", "linen")):
            with self.subTest(photo=photo):
                report = self.fit(photo, template)
                self.assertEqual(report["verdict"], "no match")
                self.assertTrue(report["reasons"])


if __name__ == "__main__":
    unittest.main()
