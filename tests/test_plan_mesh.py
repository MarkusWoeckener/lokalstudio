"""Tolerance rules of the plan builders: corner counts, kept points and mesh closure."""
import math
import sys
import unittest
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lokalstudio/scripts"))

from plan_mesh import bezier, path_keep, revolve, segments_for, simplify, simplify_closed, tube  # noqa: E402


def closed(faces):
    edges = Counter()
    for face in faces:
        for a, b in zip(face, face[1:] + face[:1]):
            edges[(a, b)] += 1
    # Every directed edge appears once and its reverse once: closed and consistently oriented.
    return all(count == 1 and edges[(b, a)] == 1 for (a, b), count in edges.items())


class CornerTest(unittest.TestCase):
    def test_deviation_within_tolerance_both_ways(self):
        for radius, tolerance in ((0.115, 0.00075), (0.0065, 0.0005), (0.045, 0.002)):
            count, corner = segments_for(radius, tolerance)
            self.assertLessEqual(corner - radius, tolerance + 1e-12)
            self.assertLessEqual(radius - corner * math.cos(math.pi / count), tolerance + 1e-12)
            # One corner fewer would not have met the tolerance.
            c = math.cos(math.pi / (count - 1))
            self.assertTrue(count == 3 or radius * (1 - c) / (1 + c) > tolerance)

    def test_inscribed_polygon_stays_inside(self):
        count, corner = segments_for(0.0065, 0.0005, inscribed=True)
        self.assertEqual(corner, 0.0065)
        self.assertLessEqual(0.0065 * (1 - math.cos(math.pi / count)), 0.0005)
        self.assertGreater(count, segments_for(0.0065, 0.0005)[0])

    def test_larger_sections_get_more_corners(self):
        self.assertLess(segments_for(0.0065, 0.0005)[0], segments_for(0.115, 0.0005)[0])
        self.assertLess(segments_for(0.115, 0.003)[0], segments_for(0.115, 0.0005)[0])


class SimplifyTest(unittest.TestCase):
    def test_straight_runs_collapse_and_kinks_stay(self):
        points = [(0, 0), (1, 0), (2, 0), (3, 0), (3, 1), (3, 2)]
        self.assertEqual(simplify(points, 0.01), [0, 3, 5])

    def test_kept_indices_stay(self):
        points = [(0, 0), (1, 0), (2, 0), (3, 0)]
        self.assertEqual(simplify(points, 0.01, keep=[1]), [0, 1, 3])

    def test_dropped_points_within_tolerance(self):
        t = np.linspace(0, math.pi, 200)
        points = np.column_stack([np.cos(t), np.sin(t)])
        kept = simplify(points, 0.002)
        self.assertLess(len(kept), 40)
        for a, b in zip(kept, kept[1:]):
            for p in points[a:b]:
                ab, ap = points[b] - points[a], p - points[a]
                cross = abs(ab[0] * ap[1] - ab[1] * ap[0]) / np.linalg.norm(ab)
                self.assertLessEqual(cross, 0.002 + 1e-12)

    def test_closed_outline_keeps_corners(self):
        square = [(0, 0), (0.5, 0), (1, 0), (1, 1), (0, 1)]
        self.assertEqual(simplify_closed(square, 0.01), [0, 2, 3, 4])


class PathTest(unittest.TestCase):
    def path(self):
        controls = [(10.6, 0, 21.7), (12.6, 0, 22.7), (12.9, 0, 24.5), (11.2, 0, 25.7), (8.3, 0, 25.8)]
        # Straight handles: a deliberately simple spline for the rule under test.
        return bezier(controls, controls, controls, 64)

    def test_ends_and_lead_in_are_kept(self):
        points = self.path()
        kept = path_keep(points, 30.0, lead_in=1.0)
        self.assertEqual(len(kept), 4)
        self.assertEqual((kept[0], kept[-1]), (0, len(points) - 1))
        along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
        self.assertGreaterEqual(along[kept[1]], 1.0)
        self.assertGreaterEqual(along[-1] - along[kept[2]], 1.0)

    def test_tighter_tolerance_keeps_more(self):
        t = np.linspace(0, math.pi, 300)
        points = np.column_stack([10 * np.cos(t), np.zeros_like(t), 10 * np.sin(t)])
        self.assertLess(len(path_keep(points, 0.5, 1.0)), len(path_keep(points, 0.01, 1.0)))


class MeshTest(unittest.TestCase):
    def test_revolve_with_changing_corner_counts_is_closed(self):
        rings = [(0, 4.5, "outside"), (10, 11, "outside"), (20, 6, "outside"), (19, 5.4, "inside"), (1, 4, "inside")]
        corners = [segments_for(r, 0.1 if label == "outside" else 0.4) for _, r, label in rings]
        self.assertGreater(len({c for c, _ in corners}), 2)
        vertices, faces, labels, smooth = revolve(rings, corners)
        self.assertTrue(closed(faces))
        self.assertEqual(len(faces), len(labels))
        self.assertEqual(labels[-2:], ["outside", "inside"])
        # Bands take their lower ring's label: the lip band (outside to inside) counts as outside.
        sizes = [a if a == b else a + b for (a, _), (b, _) in zip(corners, corners[1:])]
        self.assertEqual(labels.count("inside"), sizes[3] + 1)

    def test_revolve_faces_point_outward(self):
        vertices, faces, _, _ = revolve([(0, 1, "o"), (1, 1, "o")], [(8, 1), (5, 1)])
        v = np.array(vertices)
        for face in faces[:-2]:
            a, b, c = v[list(face[:3])]
            normal = np.cross(b - a, c - a)
            middle = v[list(face)].mean(axis=0)
            self.assertGreater(normal[:2] @ middle[:2], 0)

    def test_tube_is_closed_and_round(self):
        points = bezier([(0, 0, 0), (1, 0, 1), (2, 0, 0)], [(0, 0, 0), (0.5, 0, 1), (2, 0, 0)],
                        [(0, 0, 0), (1.5, 0, 1), (2, 0, 0)], 16)
        vertices, faces, smooth = tube(points, 6, 0.1)
        self.assertTrue(closed(faces))
        v = np.array(vertices).reshape(len(points), 6, 3)
        self.assertTrue(np.allclose(np.linalg.norm(v - points[:, None], axis=2), 0.1))


if __name__ == "__main__":
    unittest.main()
