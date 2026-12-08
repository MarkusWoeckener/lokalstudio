"""Create the portable masonry kit and its project cameras in background Blender."""
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def prism(name, front, back, corner=False, phase=0):
    n = len(front)
    faces = [tuple(reversed(range(n))), tuple(range(n, 2*n))]
    faces += [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(front + back, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    mesh.materials.append(material)
    uv = mesh.uv_layers.new(name="Masonry courses")
    for loop in mesh.loops:
        x, y, z = mesh.vertices[loop.vertex_index].co
        # Unwrap the two exterior walls along the path around the corner.
        if corner:
            u = -y if y > -1.12 + 1e-5 else 1.12 + x + .12
        else:
            u = x + phase
        uv.data[loop.index].uv = (u, z + (.08 if name == "Doorway" else 0))
    obj.location.x = len(scene.objects) * 4  # Unassembled source library.


def camera(name, position, target, span):
    data = bpy.data.cameras.new(name)
    data.type = "ORTHO"
    data.ortho_scale = span
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    return obj


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
material = bpy.data.materials.new("Fired brick and lime mortar")
material.use_nodes = True
nodes = material.node_tree.nodes
link = material.node_tree.links.new
brick = nodes.new("ShaderNodeTexBrick")
brick.inputs["Color1"].default_value = (.58, .19, .085, 1)
brick.inputs["Color2"].default_value = (.28, .075, .038, 1)
brick.inputs["Mortar"].default_value = (.76, .68, .53, 1)
brick.inputs["Scale"].default_value = 1
brick.inputs["Mortar Size"].default_value = .009
brick.inputs["Brick Width"].default_value = .46
brick.inputs["Row Height"].default_value = .20
link(nodes.new("ShaderNodeTexCoord").outputs["UV"], brick.inputs["Vector"])
link(brick.outputs["Color"], nodes.get("Principled BSDF").inputs["Base Color"])

# All dimensions in metres. The corner's native incoming direction is local -Y.
height = 2.4
prism("Straight", [(0,-.12,0),(2,-.12,0),(2,.12,0),(0,.12,0)],
      [(0,-.12,height),(2,-.12,height),(2,.12,height),(0,.12,height)], phase=-2)
foot = [(-.12,0),(-.12,-1.12),(1,-1.12),(1,-.88),(.12,-.88),(.12,0)]
prism("Corner", [(x,y,0) for x,y in foot], [(x,y,height) for x,y in foot], corner=True)
outline = [(0,0),(.48,0),(.48,1.85),(1.52,1.85),(1.52,0),(2,0),(2,height),(0,height)]
prism("Doorway", [(x,.12,z) for x,z in outline], [(x,-.12,z) for x,z in outline], phase=2.24)

camera("Straight joint", (0,-4,1.45), (0,0,1.45), 1.2)
camera("Door joint", (5,1,1.45), (1,1,1.45), 1.2)
scene.camera = camera("Assembly", (6,-7,4.8), (0,1,1.15), 6)
scene.world = bpy.data.worlds.new("Overcast sky")
scene.world.use_nodes = True
scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value = (.9,.9,.9,1)
scene.render.engine = "CYCLES"
scene.cycles.samples = 4
scene.render.resolution_x = 800
scene.render.resolution_y = 500
scene.render.resolution_percentage = 100
bpy.ops.wm.save_as_mainfile(filepath=str(Path(sys.argv[-1]).resolve()), compress=True)
