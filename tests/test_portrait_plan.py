"""Validate portrait plans and likeness revisions before Blender runs."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))

from portrait import check_corrections, check_on_silhouettes, read_revision


def oval(width, height):
    mask = Image.new("L", (width, height))
    ImageDraw.Draw(mask).ellipse((0, 0, width - 1, height - 1), fill=255)
    return mask


class PortraitPlanTest(unittest.TestCase):
    def test_corrections_name_a_region_view_and_matched_points(self):
        good = {"region": "cheek", "view": "front", "model": [.2, .5], "reference": [.18, .5], "symmetric": True}
        self.assertEqual(check_corrections([good]), [good])
        for change, message in [({"region": "elbow"}, "region"), ({"view": "top"}, "view"),
                                ({"model": [1.2, .5]}, "model"), ({"reference": [.5]}, "reference"),
                                ({"radius_m": -1}, "radius_m"), ({"symmetric": "yes"}, "symmetric")]:
            with self.assertRaisesRegex(ValueError, message):
                check_corrections([{**good, **change}])

    def test_revision_records_the_finding(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "revision.json"
            correction = {"region": "nose", "view": "profile", "model": [.1, .6], "reference": [.08, .61]}
            path.write_text(json.dumps({"corrections": [correction]}))
            with self.assertRaisesRegex(ValueError, "finding"):
                read_revision(path)
            path.write_text(json.dumps({"finding": "The nose is too short.", "corrections": []}))
            with self.assertRaisesRegex(ValueError, "at least one"):
                read_revision(path)
            path.write_text(json.dumps({"finding": "The nose is too short.", "corrections": [correction]}))
            self.assertEqual(read_revision(path)["finding"], "The nose is too short.")

    def test_landmarks_must_lie_on_the_subject(self):
        front, profile = oval(200, 300), oval(160, 300)
        check_on_silhouettes({"nose_tip": [.5, .02, .45]}, front, profile)
        with self.assertRaisesRegex(ValueError, r"cheek \(front\)"):
            check_on_silhouettes({"cheek": [.99, .5, .98]}, front, profile)


if __name__ == "__main__":
    unittest.main()
