"""Check local support cuts and partial crease paths in the installed skill."""

import math
from pathlib import Path
import sys

import bmesh

sys.path.insert(0, str(Path(sys.argv[-1]) / "scripts"))
from edge_control import set_crease, support_loop


def check_strip(closed):
    bm = bmesh.new()
    try:
        # Unequal cross-edge lengths distinguish physical spacing from percentages.
        rows = [[bm.verts.new((math.cos(i), math.sin(i), h * (2 + i)))
                 for i in range(4)] for h in (0, 1, 2)]
        pairs = [(0, 1), (1, 2), (2, 3)] + ([(3, 0)] if closed else [])
        for lower, upper in zip(rows, rows[1:]):
            for i, j in pairs:
                bm.faces.new((lower[i], lower[j], upper[j], upper[i]))
        # A cut ending in the neighboring quad must leave the original intact.
        size = (len(bm.verts), len(bm.edges), len(bm.faces))
        try:
            support_loop(bm, rows[1][:3], rows[0][:3], 0.4)
        except ValueError:
            pass
        else:
            raise AssertionError("Accepted a support cut ending inside the strip")
        assert size == (len(bm.verts), len(bm.edges), len(bm.faces))
        set_crease(bm, rows[2][:2], 0.25)
        set_crease(bm, rows[1], 0.75, closed=closed)
        inserted = support_loop(bm, rows[1], rows[0], 0.4, closed=closed)
        assert all(abs((p.co - q.co).length - 0.4) < 1e-6 for p, q in zip(inserted, rows[1]))
        assert len(bm.faces) == 3 * len(pairs) and all(len(f.verts) == 4 for f in bm.faces)
        weights = bm.edges.layers.float["crease_edge"]
        expected = {bm.edges.get((rows[1][i], rows[1][j])): 0.75 for i, j in pairs}
        expected[bm.edges.get(tuple(rows[2][:2]))] = 0.25
        assert all(edge[weights] == expected.get(edge, 0) for edge in bm.edges)
    finally:
        bm.free()


check_strip(False)
check_strip(True)
print("Verified local spacing, quad continuity and crease weights on open and closed strips.")
