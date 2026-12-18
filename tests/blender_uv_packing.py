"""Compare fast and tight UV packing on several models and check both layouts.

Run inside Blender (or with the bpy module):
    blender --background --factory-startup --python tests/blender_uv_packing.py
Prints one row per model with packing time and occupied atlas fraction for each mode.
"""

import json
from pathlib import Path
import random
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lokalstudio/scripts"))
from uv_atlas import build_atlas  # noqa: E402


def _active(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    return obj


def _apply(obj):
    _active(obj)
    for modifier in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    return obj


def organic_game_mesh():
    """A reduced organic head, typical for a game handoff."""
    bpy.ops.mesh.primitive_monkey_add()
    obj = bpy.context.object
    obj.modifiers.new("smooth", "SUBSURF").levels = 3
    obj.modifiers.new("reduce", "DECIMATE").ratio = 0.15
    return _apply(obj)


def turned_body():
    """A lathed vessel with one wrap seam."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, depth=2)
    obj = bpy.context.object
    obj.modifiers.new("smooth", "SUBSURF").levels = 2
    return _apply(obj)


def many_small_islands():
    """Hundreds of separate small parts, such as bolts and greebles on a hard-surface model."""
    rng = random.Random(7)
    parts = []
    for _ in range(300):
        bpy.ops.mesh.primitive_cube_add(size=rng.uniform(0.02, 0.12),
                                        location=[rng.uniform(-1, 1) for _ in range(3)],
                                        rotation=[rng.uniform(0, 3.14) for _ in range(3)])
        parts.append(bpy.context.object)
    bpy.ops.object.select_all(action="DESELECT")
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = bpy.context.object
    for edge in obj.data.edges:
        edge.use_seam = False
    return obj


def faceted_sphere():
    """A dense sphere that angle projection splits into many medium islands."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    return bpy.context.object


MODELS = (organic_game_mesh, turned_body, many_small_islands, faceted_sphere)


def run(size=1024):
    rows = []
    for build in MODELS:
        row = {"model": build.__name__}
        for packing in ("fast", "tight"):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            obj = build()
            report = build_atlas(obj, size, packing=packing)
            summary = report["packing"]
            winner = next(c for c in report["candidates"] if c["method"] == report["selected"]
                          and c["pack_shape"] == summary["shape"])
            # The overlap, bounds and padding checks of measure_layout passed for the winner.
            assert winner["overlap_pairs"] == 0 and "invalid" not in winner, winner
            assert winner["minimum_gap_px"] is None or winner["minimum_gap_px"] >= report["required_gap_px"] - 0.01
            assert summary["requested"] == packing and summary["shape"] in ("AABB", "CONVEX")
            row["triangles"] = len(obj.data.loop_triangles)
            row["islands"] = winner["islands"]
            row[packing] = {"shape": summary["shape"], "seconds": summary["seconds"],
                            "occupied": round(summary["occupied_fraction"], 4)}
        rows.append(row)
    return rows


def impossible_density_tries_both_shapes():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=4)
    try:
        build_atlas(bpy.context.object, 64, pixels_per_meter=1000)
    except ValueError as error:
        assert "(AABB)" in str(error) and "(CONVEX)" in str(error), error
    else:
        raise AssertionError("A density that cannot fit must fail with both shapes listed.")


if __name__ == "__main__":
    impossible_density_tries_both_shapes()
    results = run()
    print("| Model | Triangles | Islands | Fast s | Fast occupied | Tight s | Tight occupied |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for r in results:
        print(f"| {r['model']} | {r['triangles']} | {r['islands']} | {r['fast']['seconds']:.2f} | "
              f"{r['fast']['occupied']:.1%} | {r['tight']['seconds']:.2f} | {r['tight']['occupied']:.1%} |")
    print(json.dumps(results))
