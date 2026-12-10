"""Generated scene names are English, and lookups still find the legacy German spellings."""
from pathlib import Path
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))

from scene_names import LEGACY, find, matches, resolve, spellings


class SceneNamesTest(unittest.TestCase):
    def test_legacy_names_are_found(self):
        old_scene = {"Filmkamera": "camera", "Gasdomäne": "gas", "Tischbein.002": "leg", "Keil 03": "stone"}
        self.assertEqual(find(old_scene, "Film camera"), "camera")
        self.assertEqual(find(old_scene, "Gas domain"), "gas")
        self.assertEqual(find(old_scene, "Table leg.002"), "leg")
        self.assertEqual(resolve(old_scene, "Wedge 03"), "Keil 03")
        self.assertIsNone(find(old_scene, "Back wall"))

    def test_new_names_win_and_old_plans_still_work(self):
        scene = {"Film camera": "new", "Filmkamera": "old", "Rim light": "rim"}
        self.assertEqual(find(scene, "Film camera"), "new")
        self.assertEqual(find(scene, "Filmkamera"), "old")
        self.assertEqual(find(scene, "Kontur"), "rim")
        self.assertEqual(resolve(scene, "My own object"), "My own object")

    def test_patterns_and_prefixes(self):
        self.assertTrue(matches("Fenstersprosse.004", "Window mullion*"))
        self.assertTrue(matches("Window mullion.004", "Fenstersprosse*"))
        self.assertFalse(matches("Tischbein", "Window mullion*"))
        self.assertEqual(spellings("Figur Körper"), ["Figur Körper", "Figure body"])
        self.assertEqual(spellings("Figurine"), ["Figurine"])

    def test_words_inside_generated_names(self):
        self.assertEqual(resolve({"Pillar -1 course 1"}, "Pfeiler -1 Lage 1"), "Pillar -1 course 1")
        self.assertEqual(resolve({"Pfeiler 1 Lage 2"}, "Pillar 1 course 2"), "Pfeiler 1 Lage 2")
        self.assertEqual(resolve({"Torso · fit"}, "Torso · Passform"), "Torso · fit")
        self.assertEqual(resolve({"Torso · angepasst"}, "Torso · fitted"), "Torso · angepasst")
        self.assertEqual(spellings("Torso · fitted")[:2], ["Torso · fitted", "Torso · angepasst"])

    def test_english_is_the_maintained_name(self):
        legacy = [name for names in LEGACY.values() for name in names]
        self.assertEqual(len(legacy), len(set(legacy)))
        self.assertFalse(set(LEGACY) & set(legacy))
        self.assertFalse(set("äöüÄÖÜß") & set("".join(LEGACY)))


if __name__ == "__main__":
    unittest.main()
