"""Build the two sweep inputs from the project's assembly-lattice backrest."""
from pathlib import Path
import math
import sys

import bmesh
import bpy


folder = Path(sys.argv[-1])
folder.mkdir(parents=True)
part = bpy.context.scene.objects["Backrest"]
mesh = part.data
bm = bmesh.new()
bm.from_mesh(mesh)
vertical = [edge for edge in bm.edges if abs((edge.verts[0].co - edge.verts[1].co).z) > 0.14]
bmesh.ops.subdivide_edges(bm, edges=vertical, cuts=15, use_grid_fill=True)
bm.to_mesh(mesh)
bm.free()
for face in mesh.polygons:
    face.use_smooth = True
mesh.set_sharp_from_angle(angle=math.radians(40))
mesh.update()
bpy.ops.wm.save_as_mainfile(filepath=str(folder / "corrected.blend"))
for vertex in mesh.vertices:
    x, y, z = vertex.co
    radius_squared = ((x - 0.025) / 0.07) ** 2 + ((z - 0.075) / 0.052) ** 2
    if y > 0.04 and radius_squared < 1:
        vertex.co.y -= 0.003 * (1 - radius_squared) ** 2
mesh.update()
bpy.ops.wm.save_as_mainfile(filepath=str(folder / "dented.blend"))
