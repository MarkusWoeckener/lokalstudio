"""Render one revision of the reflection sweep in an isolated inspection scene."""
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def render(folder, name, width, target, view):
    source = bpy.context.scene.objects.get(name)
    if source is None or source.type != "MESH" or source.name not in bpy.context.view_layer.objects:
        raise ValueError(f"Expected a mesh in the active view layer: {name}")
    bpy.context.scene.frame_set(1)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = source.evaluated_get(depsgraph)
    mesh = bpy.data.meshes.new_from_object(evaluated, depsgraph=depsgraph)
    part = bpy.data.objects.new("Inspection surface", mesh)
    scene = bpy.data.scenes.new("Reflection sweep")
    scene.collection.objects.link(part)
    # A parent inverse retains shear that Blender would discard on an unparented copy.
    anchor = bpy.data.objects.new("Inspection origin", None)
    scene.collection.objects.link(anchor)
    part.parent = anchor
    part.matrix_parent_inverse = evaluated.matrix_world.copy()
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = False
    scene.render.resolution_x, scene.render.resolution_y = 768, 384
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.world = bpy.data.worlds.new("Inspection surround")
    scene.world.color = (0.07, 0.07, 0.07)

    material = bpy.data.materials.new("Inspection silver")
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Metallic"].default_value = 1
    shader.inputs["Roughness"].default_value = 0.025
    mesh.materials.clear()
    mesh.materials.append(material)
    for face in mesh.polygons:
        face.material_index = 0

    orientation = (-view).to_track_quat("-Z", "Y")
    right = orientation @ Vector((1, 0, 0))
    camera = bpy.data.objects.new("Inspection camera", bpy.data.cameras.new("Inspection camera"))
    scene.collection.objects.link(camera)
    camera.rotation_euler = orientation.to_euler()
    camera.location = target + view * (3 * width)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = width
    camera.data.clip_start, camera.data.clip_end = width * 0.001, width * 10
    scene.camera = camera

    strip = bpy.data.meshes.new("Reflected strip")
    strip.from_pydata([(x * width, y * width, 0) for x, y in
                       [(-0.045, -1), (0.045, -1), (0.045, 1), (-0.045, 1)]], [], [(0, 1, 2, 3)])
    white = bpy.data.materials.new("White reflection card")
    white.use_nodes = True
    emission = white.node_tree.nodes.new("ShaderNodeEmission")
    emission.inputs["Strength"].default_value = 3
    white.node_tree.links.new(emission.outputs[0], white.node_tree.nodes.get("Material Output").inputs["Surface"])
    strip.materials.append(white)
    card = bpy.data.objects.new(strip.name, strip)
    scene.collection.objects.link(card)
    card.visible_camera = False
    card.rotation_euler = camera.rotation_euler
    for frame, offset in enumerate((-0.8, -0.4, 0, 0.4, 0.8), start=1):
        card.location = target + (view + offset * right) * width
        scene.render.filepath = str(folder / f"{frame:02d}.png")
        bpy.ops.render.render(scene=scene.name, write_still=True)


if __name__ == "__main__":
    folder, name, width, *coords = sys.argv[sys.argv.index("--") + 1:]
    xyz = list(map(float, coords))
    render(Path(folder), name, float(width), Vector(xyz[:3]), Vector(xyz[3:]).normalized())
