"""Exercise production intake and the three existing image crop conventions."""
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageStat

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))


class ReviewInputsTest(unittest.TestCase):
    def test_intake_selects_the_requested_product(self):
        cases = [
            ("Create a 3D model", "auto", "modell"),
            ("Create an interactive 3D view", "auto", "webansicht"),
            ("Erstelle ein 3D-Modell", "auto", "modell"),
            ("Erstelle eine interaktive 3D-Ansicht", "auto", "webansicht"),
            ("Create a 3D model", "webfilm", "webfilm"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for n, (goal, product, expected) in enumerate(cases):
                with self.subTest(goal=goal, product=product):
                    dest = Path(tmp) / str(n)
                    subprocess.run([sys.executable, SCRIPTS / "film_journal.py", Path(tmp) / "journal.db",
                                    "aufnahme", dest, "--ziel", goal, "--produkt", product],
                                   check=True, capture_output=True)
                    brief = json.loads((dest / "brief.json").read_text(encoding="utf8"))
                    self.assertEqual(brief["produkt"], expected)

    def test_three_review_paths_select_the_same_marked_pixels(self):
        from image_direction import crop
        from critique import regions
        from studio_rounds import measured

        image = Image.new("L", (100, 100), 255)
        image.paste(0, (10, 10, 80, 65))
        image.putpixel((79, 64), 37)
        image.putpixel((12, 14), 106)
        expected = image.crop((10, 10, 80, 65))
        box = regions(["mark:10,10,70,55"], *image.size)[0][1]
        self.assertEqual(box, (10, 10, 80, 65))
        panel = crop(image, [0.1, 0.1, 0.7, 0.55])
        self.assertEqual(panel.size, expected.size)
        self.assertEqual(panel.tobytes(), expected.tobytes())
        encoded = io.BytesIO()
        image.save(encoded, "PNG")
        metrics = measured(encoded, [10, 10, 80, 65])
        self.assertAlmostEqual(metrics["helligkeit"], ImageStat.Stat(expected).mean[0])


if __name__ == "__main__":
    unittest.main()
