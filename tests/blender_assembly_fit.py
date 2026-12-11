"""Run in background Blender with -- SKILL_DIR. Check the fit gate on true solid pairs."""
from pathlib import Path
import sys

import bpy

skill = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
sys.path.insert(0, str(skill / "scripts"))
from assembly_lattice import fit_checks
from assembly_fit import intrusion_check
from mesh_distance import coords, surface, world_triangles
from mathutils import Vector


def make_solid(name, xs, ys, lower, upper):
    nx, ny = len(xs), len(ys)
    count = nx * ny
    points = [(x / 1000, y / 1000, z(x, y) / 1000)
              for z in (lower, upper) for y in ys for x in xs]
    faces = []
    for layer in (0, 1):
        for row in range(ny - 1):
            for col in range(nx - 1):
                a = layer * count + row * nx + col
                quad = (a, a + 1, a + nx + 1, a + nx)
                faces.append(quad if layer else quad[::-1])
    rim = [*range(nx), *range(2 * nx - 1, count, nx),
           *range(count - 2, count - nx - 1, -1), *range(count - 2 * nx, 0, -nx)]
    for a, b in zip(rim, rim[1:] + rim[:1]):
        faces.append((a, b, b + count, a + count))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def probe(label, height=0, inside=False, mirrored=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    base = make_solid("Base", [-5, 1, 2, 3, 15], [-5, 6, 7, 8, 15],
                      lambda x, y: -6, lambda x, y: height if (x, y) == (2, 7) else 0)
    low, high, seat = (-4, 0, range(4, 8)) if inside else (0, 4, range(4))
    trim = make_solid("Trim", [0, 10], [0, 10], lambda x, y: low, lambda x, y: high)
    trim.vertex_groups.new(name="Seat").add(list(seat), 1, "REPLACE")
    if mirrored:
        base.scale.x = trim.scale.x = -1
    bpy.context.view_layer.update()
    plan = dict(control=dict(part="Base", world_mm=[0, 0, 0], tolerance_mm=.1),
                fits=[dict(base="Base", trim="Trim", group="Seat", gap_mm=0, tolerance_mm=.1)])
    report = fit_checks(plan, {"Base": base, "Trim": trim}, 1000)["fits"][0]
    print(label, report, flush=True)
    return report["passed"]


observed = [probe("flush"), probe("1 mm local bump", height=1),
            probe("1 mm local hollow", height=-1), probe("mirrored flush", mirrored=True), probe("4 mm inverted trim", inside=True)]
if observed != [True, False, False, True, False]:
    raise AssertionError(f"Expected both flush assemblies to pass and every faulty fit to fail. Observed {observed}.")

# Two narrow ribs cross away from the tagged seat. No original vertex of
# either rib is inside the other one, and neither triangle centroid witnesses it.
bpy.ops.wm.read_factory_settings(use_empty=True)
long = make_solid("Long rib", [-10, 60], [6, 8], lambda x, y: -2, lambda x, y: 2)
cross = make_solid("Cross rib", [1, 3], [-35, 17], lambda x, y: -3, lambda x, y: 3)
bpy.context.view_layer.update()
def triangles(obj):
    points = coords(obj)
    return [[Vector(points[i]) for i in tri] for tri in world_triangles(obj)]

long_tree, cross_tree = (surface(o, coords(o), closed=True) for o in (long, cross))
depth, clear = intrusion_check(triangles(long), cross_tree, triangles(cross),
                               long_tree.overlap(cross_tree), 0.0001)
assert not clear and depth > 0.0001, (depth, clear)
