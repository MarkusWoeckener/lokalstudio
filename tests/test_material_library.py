"""The bundled material library uses English identifiers and still resolves the legacy German ones."""
from pathlib import Path
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))

from material_library import ASSETS, MAPS, canonical, catalog

FIELDS = {"color", "pattern", "recipe", "metallic", "roughness", "clearcoat", "needs_uv", "blender_asset", "ior",
          "transmission", "emission", "aliases"}


class MaterialLibraryTest(unittest.TestCase):
    def setUp(self):
        self.palette = catalog()

    def test_legacy_identifiers_resolve_to_the_same_material(self):
        self.assertEqual(canonical("eiche", self.palette), "oak")
        self.assertEqual(canonical("rosengranit", self.palette), "rose_granite")
        self.assertEqual(canonical("kalkfels_rosa", self.palette), "limestone_bedrock_pink")
        self.assertEqual(canonical("oak", self.palette), "oak")
        with self.assertRaises(ValueError):
            canonical("unknown", self.palette)

    def test_identifiers_and_fields_are_english(self):
        legacy = [old for spec in self.palette.values() for old in spec.get("aliases", ())]
        self.assertEqual(len(legacy), len(set(legacy)))
        self.assertFalse(set(legacy) & set(self.palette))
        for name, spec in self.palette.items():
            self.assertRegex(name, r"^[a-z][a-z_]*$")
            self.assertLessEqual(set(spec), FIELDS, name)

    def test_files_use_the_english_identifiers_without_duplicates(self):
        maps = {p.name for p in MAPS.iterdir() if p.is_file()}
        web_maps = {p.name for p in (MAPS / "web").iterdir()}
        assets = {p.name for p in ASSETS.iterdir()}
        expected_maps, expected_web, expected_assets = set(), set(), set()
        for name, spec in self.palette.items():
            suffixes = ["color", "normal", "orm"] + (["emission"] if spec.get("emission") else [])
            expected_maps |= {f"{name}-{suffix}.png" for suffix in suffixes}
            if spec.get("recipe"):
                expected_web |= {f"{name}-{suffix}.webp" for suffix in suffixes}
            if spec.get("blender_asset"):
                expected_assets.add(name + ".blend")
        self.assertEqual(maps, expected_maps)
        self.assertEqual(web_maps, expected_web)
        self.assertEqual(assets, expected_assets)


if __name__ == "__main__":
    unittest.main()


class RecipeLibraryTest(unittest.TestCase):
    """The catalog materials without a native Blender asset come from material recipes."""

    def setUp(self):
        self.palette = catalog()

    def test_every_generated_material_has_its_recipe_and_large_maps(self):
        import material_recipe
        from PIL import Image

        generated = {name: spec for name, spec in self.palette.items() if not spec.get("blender_asset")}
        self.assertEqual(len(generated), 18)
        for name, spec in generated.items():
            with self.subTest(material=name):
                self.assertEqual(spec.get("recipe"), name)
                recipe = material_recipe.load(material_recipe.TEMPLATES / f"{name}.json")
                self.assertEqual(recipe["name"], name)
                self.assertEqual(bool(recipe["emission"]), bool(spec.get("emission")))
                for kind in ("color", "orm", "normal"):
                    with Image.open(MAPS / f"{name}-{kind}.png") as image:
                        self.assertGreaterEqual(min(image.size), 1024)
                    with Image.open(MAPS / "web" / f"{name}-{kind}.webp") as image:
                        self.assertEqual(image.size, (256, 256))

    def test_shipped_maps_match_their_recipes(self):
        import tempfile
        import numpy as np
        from PIL import Image
        from material_families_maps import generate

        subset = {name: self.palette[name] for name in ("oak", "glowing_seam")}
        with tempfile.TemporaryDirectory() as tmp:
            generate(subset, Path(tmp))
            written = sorted(p.relative_to(tmp) for p in Path(tmp).rglob("*") if p.is_file())
            self.assertEqual(len(written), 2 * (3 + 4))
            for path in written:
                with self.subTest(map=str(path)), Image.open(Path(tmp, path)) as fresh, \
                        Image.open(MAPS / path) as shipped:
                    difference = np.abs(np.asarray(fresh, float) - np.asarray(shipped, float)).mean()
                    self.assertLess(difference, 1.0)
