"""Build a small original, editable Blender scene. Run with Blender --background."""
import argparse
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


def surface(name, color, roughness, grain):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = grain
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.19
    bump.inputs["Distance"].default_value = 0.012
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return material


def block(name, center, dimensions, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    finish(obj, material)
    return obj


def finish(obj, material):
    obj.data.materials.append(material)
    bevel = obj.modifiers.new("Kantenradius", "BEVEL")
    bevel.width = 0.018
    bevel.segments = 3
    obj.modifiers.new("Flächennormalen", "WEIGHTED_NORMAL")


def wedge(index, total, material):
    # Joint width is expressed as an angle so stones stay separated at either radius.
    a = math.pi * index / total + 0.005
    b = math.pi * (index + 1) / total - 0.005
    profile = [(r * math.cos(t), 1.35 + r * math.sin(t))
               for r, t in [(1.25, a), (1.66, a), (1.66, b), (1.25, b)]]
    points = [(x, y, z) for y in (-0.42, 0.42) for x, z in profile]
    faces = [(0, 1, 2, 3), (7, 6, 5, 4)]
    faces += [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]
    mesh = bpy.data.meshes.new(f"Keil {index + 1:02}")
    mesh.from_pydata(points, [], faces)
    edit = bmesh.new()
    edit.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(edit, faces=list(edit.faces))
    edit.to_mesh(mesh)
    edit.free()
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.collection.objects.link(obj)
    finish(obj, material)


def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area(name, pos, energy, size, color):
    light = bpy.data.lights.new(name, "AREA")
    light.energy, light.shape, light.size, light.color = energy, "DISK", size, color
    obj = bpy.data.objects.new(name, light)
    bpy.context.collection.objects.link(obj)
    obj.location = pos
    aim(obj, (0, 0, 1.4))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--roughness", type=float, default=0.72)
    parser.add_argument("--mist", type=float, default=0)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    dest = args.output.resolve()
    if dest.exists() or dest.suffix.lower() != ".blend":
        parser.error("Neuen .blend-Dateinamen angeben")
    if not 0 <= args.roughness <= 1 or not 0 <= args.mist <= 1:
        parser.error("Rauheit und Nebeldichte liegen zwischen 0 und 1")
    dest.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    tones = [(0.53, 0.31, 0.16), (0.57, 0.35, 0.19), (0.49, 0.28, 0.15)]
    stones = [surface(f"Sandstein {i+1}", c, args.roughness, 42) for i, c in enumerate(tones)]
    for i in range(13):
        wedge(i, 13, stones[i % 3])
    for side in (-1, 1):
        for level in range(3):
            block(f"Pfeiler {side} Lage {level+1}", (side * 1.455, 0, (level + 0.5) * 0.45),
                  (0.41, 0.84, 0.442), stones[level])
    ground = surface("Boden", (0.23, 0.17, 0.12), 0.85, 120)
    block("Boden", (0, 0, -0.11), (60, 60, 0.20), ground)
    for i in range(5):
        block(f"Hintergrund {i+1}", (-5 + i * 2.5, 5 + i * 0.6, 0.6),
              (2.0, 0.8, 1.2), stones[i % 3])
    if args.mist:
        bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 1, 3))
        volume = bpy.context.object
        volume.name = "Begrenzter Dunst"
        volume.scale = (9, 10, 4)
        fog = bpy.data.materials.new("Dunst")
        fog.use_nodes = True
        fog.node_tree.nodes.remove(fog.node_tree.nodes.get("Principled BSDF"))
        scatter = fog.node_tree.nodes.new("ShaderNodeVolumeScatter")
        scatter.inputs["Density"].default_value = args.mist
        fog.node_tree.links.new(scatter.outputs["Volume"], fog.node_tree.nodes.get("Material Output").inputs["Volume"])
        volume.data.materials.append(fog)
    scene.world = bpy.data.worlds.new("Himmel")
    scene.world.color = (0.20, 0.23, 0.28)
    area("Streiflicht", (-4, -3, 5.5), 1050, 3, (1.0, 0.78, 0.52))
    area("Himmelslicht", (3, 1, 5), 700, 4, (0.68, 0.80, 1.0))
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    scene.camera = cam
    cam.name = "Bogenfahrt"
    cam.data.lens = 43
    scene.render.fps = 24
    scene.frame_start, scene.frame_end = 1, 72
    for frame, pos in [(1, (3.7, -7.2, 2.45)), (72, (1.0, -6.5, 2.05))]:
        cam.location = pos
        aim(cam, (0, 0, 1.48))
        cam.keyframe_insert(data_path="location", frame=frame)
        cam.keyframe_insert(data_path="rotation_euler", frame=frame)
    scene.frame_set(1)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.resolution_percentage = 100
    bpy.ops.wm.save_as_mainfile(filepath=str(dest))


main()
