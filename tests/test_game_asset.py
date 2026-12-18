"""Region input and pass/fail rules of the game-asset report."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lokalstudio/scripts"))

from game_asset import checks, measure_silhouette, packing_lines, read_regions, uv_packing  # noqa: E402


def measured(maximum):
    return {"max_m": maximum, "mean_m": maximum / 4, "p95_m": maximum / 2, "samples": 10}


def report(budget=None, tolerance=None, triangles=100, overall=0.001, regions=()):
    return {"target": {k: v for k, v in (("triangles", budget), ("tolerance_m", tolerance)) if v},
            "glb_triangles": {"512": triangles, "1024": triangles},
            "regions": [region for region, _ in regions],
            "deviation": {"source_to_game": measured(overall), "game_to_source": measured(overall / 2),
                          "regions": [{"name": region["name"], "source_to_game": value,
                                       "game_to_source": value} for region, value in regions]}}


class RegionFileTest(unittest.TestCase):
    def read(self, data):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "regions.json"
            path.write_text(json.dumps(data), "utf-8")
            return read_regions(path)

    def test_box_and_silhouette(self):
        regions = self.read({"regions": [
            {"name": "lips", "box": [[-0.03, -0.13, 0.17], [0.03, -0.07, 0.2]], "tolerance": 0.0005},
            {"name": "profile", "silhouette": [1, 0, 0]}]})
        self.assertEqual([r["name"] for r in regions], ["lips", "profile"])

    def test_invalid_regions(self):
        for regions, message in (
                ([{"name": "a"}], "exactly one"),
                ([{"name": "a", "box": [[0, 0, 0], [1, 1, 1]], "silhouette": [1, 0, 0]}], "exactly one"),
                ([{"name": "a", "box": [[1, 0, 0], [0, 1, 1]]}], "box"),
                ([{"name": "a", "silhouette": [0, 0, 0]}], "nonzero"),
                ([{"name": "a", "silhouette": [0, 0, 1], "tolerance": 0}], "positive"),
                ([{"name": "a", "silhouette": [0, 0, 1]}, {"name": "a", "silhouette": [0, 1, 0]}], "unique"),
                ([{"name": "a", "silhouette": [0, 0, 1], "colour": 1}], "unknown")):
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                self.read({"regions": regions})


class CheckTest(unittest.TestCase):
    def test_missing_optional_scipy_keeps_handoff_and_masks(self):
        masks = {"source": "silhouette-source.png"}
        with patch.dict(sys.modules, scipy=None):
            sys.modules.pop("game_silhouette", None)
            screen = measure_silhouette(Path("."), {"masks": masks})
        self.assertEqual(screen["masks"], masks)
        self.assertIn("Install NumPy and SciPy", screen["unavailable"])

    def test_region_over_tolerance_fails_by_name_while_overall_passes(self):
        lips = {"name": "lips", "box": [[0, 0, 0], [1, 1, 1]], "tolerance": 0.0005}
        rows, failures = checks(report(tolerance=0.002, regions=[(lips, measured(0.0008))]))
        self.assertTrue(next(r for r in rows if r["check"] == "deviation (overall)")["passed"])
        self.assertEqual(len(failures), 1)
        self.assertIn("Region 'lips'", failures[0])

    def test_region_inherits_overall_tolerance(self):
        lips = {"name": "lips", "silhouette": [1, 0, 0]}
        _, failures = checks(report(tolerance=0.0005, overall=0.0004, regions=[(lips, measured(0.0007))]))
        self.assertEqual(len(failures), 1)
        self.assertIn("lips", failures[0])

    def test_empty_region_fails(self):
        lips = {"name": "lips", "box": [[5, 5, 5], [6, 6, 6]]}
        _, failures = checks(report(budget=200, regions=[(lips, None)]))
        self.assertIn("no surface", failures[0])

    def test_absent_plan_surface_passes(self):
        inside = {"name": "inside surface", "surface": "inside", "tolerance": 0.006}
        rows, failures = checks(report(regions=[(inside, None)]))
        self.assertEqual(failures, [])
        self.assertTrue(rows[-1]["passed"])

    def test_budget(self):
        self.assertEqual(checks(report(budget=100, triangles=100))[1], [])
        failures = checks(report(budget=99, triangles=100))[1]
        self.assertEqual(len(failures), 2)
        self.assertIn("Triangle budget exceeded: 100 > 99", failures[0])


class UvPackingReportTest(unittest.TestCase):
    def test_report_names_method_time_and_occupied_fraction(self):
        atlas = {"selected": "smart_project", "candidates": [],
                 "packing": {"requested": "fast", "shape": "AABB", "fallback": False, "seconds": 0.31,
                             "occupied_fraction": 0.22}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "asset.json"
            path.write_text(json.dumps({"uv_atlas": atlas}), "utf-8")
            entry = uv_packing(path)
        self.assertEqual(entry["shape"], "AABB")
        lines = "\n".join(packing_lines({"uv_packing": {"512": entry}}))
        self.assertIn("| 512 px | fast | AABB | 0.31 s | 22.0% | smart project |", lines)

    def test_fallback_is_marked_and_unbaked_report_has_no_section(self):
        entry = {"layout": "minimum_stretch", "requested": "fast", "shape": "CONVEX", "fallback": True,
                 "seconds": 12.0, "occupied_fraction": 0.3}
        self.assertIn("CONVEX (fallback)", "\n".join(packing_lines({"uv_packing": {"256": entry}})))
        self.assertEqual(packing_lines({"uv_packing": {}}), [])


if __name__ == "__main__":
    unittest.main()
