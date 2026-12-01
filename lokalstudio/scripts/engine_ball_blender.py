"""Blender -b -P engine_ball_blender.py -- new-path.fbx"""
import math
from pathlib import Path
import sys

import bpy


target=Path(sys.argv[sys.argv.index("--")+1]).resolve()
if target.exists():
    raise FileExistsError(target)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
bpy.ops.mesh.primitive_uv_sphere_add(segments=96,ring_count=48,radius=.5)
orb=bpy.context.object
orb.name="FlutedOrb"
for vertex in orb.data.vertices:
    x,y,z=vertex.co
    longitude=math.atan2(y,x)
    radius=math.hypot(x,y)*2
    groove=(.5+.5*math.cos(12*longitude+4*z))**5
    vertex.co *= 1-.07*radius*groove
for polygon in orb.data.polygons:
    polygon.use_smooth=True
bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={"MESH"},
                         add_leaf_bones=False,mesh_smooth_type="FACE")
