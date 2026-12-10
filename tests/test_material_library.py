"""The bundled material library uses English identifiers and still resolves the legacy German ones."""
from pathlib import Path
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))

from material_library import ASSETS, MAPS, canonical, catalog

FIELDS = {"color", "pattern", "metallic", "roughness", "clearcoat", "needs_uv", "blender_asset", "ior",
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
        maps = {p.name for p in MAPS.iterdir()}
        assets = {p.name for p in ASSETS.iterdir()}
        expected_maps, expected_assets = set(), set()
        for name, spec in self.palette.items():
            suffixes = ["color", "normal", "orm"] + (["emission"] if spec.get("emission") else [])
            expected_maps |= {f"{name}-{suffix}.png" for suffix in suffixes}
            if spec.get("blender_asset"):
                expected_assets.add(name + ".blend")
        self.assertEqual(maps, expected_maps)
        self.assertEqual(assets, expected_assets)


if __name__ == "__main__":
    unittest.main()
