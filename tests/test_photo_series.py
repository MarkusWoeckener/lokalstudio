"""Photogrammetry detection, camera coverage and scale without any photogrammetry software."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lokalstudio/scripts"))

import photo_series as ps

SIZE, FOCAL = [1600, 1200], 1500.0


def camera(name, position, target=(0, 0, 0)):
    """A level camera in a Y-down scene, like the reconstruction programs deliver."""
    position = np.array(position, float)
    ahead = np.array(target, float) - position
    ahead /= np.linalg.norm(ahead)
    right = np.cross([0, 1, 0], ahead)
    right /= np.linalg.norm(right)
    return {"photo": name, "size": SIZE, "focal": [FOCAL, FOCAL], "center": [800.0, 600.0],
            "rotation": [right.tolist(), np.cross(ahead, right).tolist(), ahead.tolist()],
            "position": position.tolist()}


def ring(count, heights=(0,), sector=360):
    cameras = []
    for level, height in enumerate(heights):
        for turn in np.radians(np.arange(count) * sector / count):
            up = np.radians(height)
            cameras.append(camera(f"{level}-{len(cameras):02}.jpg",
                                  [5 * np.cos(up) * np.sin(turn), -5 * np.sin(up), -5 * np.cos(up) * np.cos(turn)]))
    return cameras


def mark(row, point):
    seen = np.array(row["rotation"]) @ (np.array(point, float) - row["position"])
    return (seen[:2] / seen[2] * row["focal"] + row["center"]).tolist()


class DetectionTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        clean = {k: v for k, v in os.environ.items() if not k.startswith("LOKALSTUDIO_")}
        for patched in (patch.dict(os.environ, {**clean, "PATH": "", "ProgramFiles": str(self.root)}, clear=True),
                        patch.object(ps, "registered_folders", return_value=[]),
                        patch.object(ps.shutil, "which", return_value=None)):
            patched.start()
            self.addCleanup(patched.stop)
        self.suffix = ".exe" if sys.platform == "win32" else ""

    def install(self, *names):
        for name in names:
            path = self.root / "tools" / (name + self.suffix)
            path.parent.mkdir(exist_ok=True)
            path.touch()
        return str(self.root / "tools")

    def test_missing_software_points_to_the_modeling_routes(self):
        with patch.object(ps.sys, "platform", "darwin"):
            found = ps.detect()
        self.assertFalse(any(route["ready"] for route in found.values()))
        with self.assertRaisesRegex(ValueError, "Nothing was installed.*multi-view-references"):
            ps.choose(found, "auto")

    def test_portable_copies_are_found_through_their_folder(self):
        folder = self.install("colmap", *ps.OPENMVS)
        with patch.dict(os.environ, {"LOKALSTUDIO_COLMAP": folder, "LOKALSTUDIO_OPENMVS": folder}):
            found = ps.detect()
        self.assertTrue(found["colmap"]["ready"])
        self.assertEqual(ps.choose(found, "auto"), "colmap")

    def test_colmap_without_openmvs_names_the_missing_part(self):
        with patch.dict(os.environ, {"LOKALSTUDIO_COLMAP": self.install("colmap")}):
            found = ps.detect()
        with self.assertRaisesRegex(ValueError, "Not found: OpenMVS"):
            ps.choose(found, "colmap")

    def test_a_wrong_path_is_reported(self):
        with patch.dict(os.environ, {"LOKALSTUDIO_COLMAP": str(self.root / "gone")}):
            with self.assertRaisesRegex(ValueError, "LOKALSTUDIO_COLMAP"):
                ps.detect()


class PhotosTest(unittest.TestCase):
    def test_turned_photos_become_upright_and_sources_stay_untouched(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "in"
            source.mkdir()
            for index in range(3):
                exif = Image.Exif()
                exif[0x0112] = 6 if index == 0 else 1
                Image.new("RGB", (60, 40)).save(source / f"{index}.jpg", exif=exif.tobytes())
            before = (source / "0.jpg").read_bytes()
            rows, one_lens = ps.stage_photos(source, Path(directory) / "out")
            with Image.open(Path(directory) / "out/0.jpg") as turned:
                self.assertEqual(turned.size, (40, 60))
                self.assertEqual(turned.getexif().get(0x0112, 1), 1)
            self.assertEqual((source / "0.jpg").read_bytes(), before)
            self.assertEqual(len(rows), 3)
            self.assertFalse(one_lens)

    def test_colmap_text_cameras(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "cameras.txt").write_text("# list\n1 PINHOLE 1600 1200 1500 1490 800 600\n")
            # A quarter turn around Z with a photo name that contains spaces and no matched points.
            (root / "images.txt").write_text("# list\n1 0.70710678 0 0 0.70710678 1 2 3 1 my photo.jpg\n\n")
            (root / "points3D.txt").write_text("1 4 5 6 0 0 0 0.1 1 0\n")
            cameras, points = ps.read_cameras(root)
        self.assertEqual(cameras[0]["photo"], "my photo.jpg")
        np.testing.assert_allclose(cameras[0]["rotation"], [[0, -1, 0], [1, 0, 0], [0, 0, 1]], atol=1e-6)
        np.testing.assert_allclose(cameras[0]["position"], [-2, 1, -3], atol=1e-6)
        self.assertEqual(points.tolist(), [[4, 5, 6]])


class CoverageTest(unittest.TestCase):
    def check(self, total, cameras):
        return ps.coverage(total, cameras, np.zeros((1, 3)))

    def test_three_heights_pass(self):
        seen = self.check(24, ring(8, (0, 25, 50)))
        self.assertEqual((seen["stop"], seen["placed"]), ([], 24))
        self.assertAlmostEqual(seen["largest_gap_deg"], 45, delta=0.5)

    def test_one_height_stops(self):
        seen = self.check(12, ring(12))
        self.assertRegex(" ".join(seen["stop"]), "one camera height")

    def test_missing_photos_stop(self):
        seen = self.check(40, ring(8, (0, 25, 50)))
        self.assertRegex(" ".join(seen["stop"]), "Only 24 of 40 photos")
        self.assertRegex(" ".join(self.check(20, [])["stop"]), "Only 0 photos")

    def test_photos_without_a_common_horizon_stop(self):
        cameras = ring(8, (0, 25, 50))
        def roll(row, degrees):
            a, (x, y, z) = np.radians(degrees), np.array(row["rotation"])
            row["rotation"] = [(np.cos(a) * x + np.sin(a) * y).tolist(), (np.cos(a) * y - np.sin(a) * x).tolist(), z.tolist()]
        roll(cameras[3], 25)
        seen = self.check(24, cameras)
        self.assertEqual(seen["stop"], [])
        self.assertIn(cameras[3]["photo"], " ".join(seen["notes"]))
        for index in range(8, 18):
            roll(cameras[index], (-1) ** index * 25)
        self.assertRegex(" ".join(self.check(24, cameras)["stop"]), "no common horizon")

    def test_a_wall_is_allowed_and_its_unseen_side_is_named(self):
        seen = self.check(10, ring(10, sector=90))
        self.assertEqual(seen["stop"], [])
        self.assertRegex(seen["notes"][0], "No photo looks from")


class ScaleTest(unittest.TestCase):
    def setUp(self):
        self.cameras = ring(8)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "scale.json"

    def entry(self, start, end, meters, photos=(0, 1), shift=0):
        row = {"meters": meters}
        for key, point in (("from", start), ("to", end)):
            row[key] = {self.cameras[i]["photo"]: mark(self.cameras[i], point) for i in photos}
        row["from"][self.cameras[photos[0]]["photo"]][1] += shift
        return row

    def measure(self, *entries):
        self.path.write_text(json.dumps({"distances": entries}), "utf-8")
        return ps.measure_scale(self.path, self.cameras)

    def test_known_distances_set_the_scale(self):
        scale, rows = self.measure(self.entry([0, 0, 0], [1, 0, 0], 0.25), self.entry([0, 0, 0], [0, .5, 0], 0.125))
        self.assertAlmostEqual(scale, 0.25, places=9)
        self.assertEqual([r["deviation_percent"] for r in rows], [0, 0])

    def test_contradicting_distances_show_their_deviation(self):
        _, rows = self.measure(self.entry([0, 0, 0], [1, 0, 0], 0.25), self.entry([0, 0, 0], [0, 1, 0], 0.5))
        self.assertGreater(max(abs(r["deviation_percent"]) for r in rows), 20)

    def test_bad_marks_are_refused(self):
        good = self.entry([0, 0, 0], [1, 0, 0], 0.25)
        for change, message in (({"meters": 0}, "positive length"), ({"meters": True}, "positive length"),
                                ({"to": {"0-00.jpg": [1, 1]}}, "at least two photos"),
                                ({"to": {"0-00.jpg": [1, 1], "other.jpg": [1, 1]}}, "not one of the placed"),
                                ({"to": {"0-00.jpg": [1, 1], "0-01.jpg": [9999, 1]}}, "outside")):
            with self.assertRaisesRegex(ValueError, message):
                self.measure({**good, **change})
        with self.assertRaisesRegex(ValueError, "miss each other"):
            self.measure(self.entry([0, 0, 0], [1, 0, 0], 0.25, shift=80))
        self.cameras[1] = camera("0-01.jpg", [0.05, 0, -5])
        with self.assertRaisesRegex(ValueError, "nearly the same direction"):
            self.measure(self.entry([0, 0, 0], [1, 0, 0], 0.25))


class ReportTest(unittest.TestCase):
    def report(self, **extra):
        return {"result": "model built", "software": "colmap", "unplaced": [],
                "coverage": {"photos": 24, "placed": 24, "stop": [], "notes": []}, **extra}

    def test_unknown_scale_is_named(self):
        text = ps.markdown(self.report(
            scale={"known": False, "distances": []},
            model={"size": [1, .5, .5], "triangles": 9, "open_edges": 0, "removed_triangles": 0}))
        self.assertIn("Scale: **unknown**", text)
        self.assertNotIn("0.5 m", text)

    def test_a_stopped_series_gets_capture_advice(self):
        text = ps.markdown(self.report(coverage={"photos": 12, "placed": 4, "stop": ["Too few."], "notes": []}))
        self.assertIn("Stopped: Too few.", text)
        self.assertIn("## Capture advice", text)


if __name__ == "__main__":
    unittest.main()
