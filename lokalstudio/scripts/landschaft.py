"""Create a modular coastal landscape in Blender. Run with --background --python-exit-code 1."""

import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector, noise


PARTS = {"fog": "nebel", "rock": "fels", "water": "wasser", "sky": "himmel", "scale-marker": "massstab"}


def move_object(obj, collection, name):
    for previous in list(obj.users_collection):
        previous.objects.unlink(obj)
    collection.objects.link(obj)
    obj.name = name
    return obj


def surface(name, color, roughness):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    material.diffuse_color = (*color, 1)
    return material, shader


def rock_group(group):
    mat, shader = surface("Küste · Fels", (0.115, 0.105, 0.081), 0.82)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 18
    color = nodes.new("ShaderNodeValToRGB")
    color.color_ramp.elements[0].position = 0.28
    color.color_ramp.elements[0].color = (0.026, 0.031, 0.029, 1)
    color.color_ramp.elements[1].position = 0.72
    color.color_ramp.elements[1].color = (0.14, 0.115, 0.083, 1)
    links.new(grain.outputs["Fac"], color.inputs["Fac"])
    links.new(color.outputs["Color"], shader.inputs["Base Color"])
    relief = nodes.new("ShaderNodeBump")
    relief.inputs["Distance"].default_value = 0.07
    relief.inputs["Strength"].default_value = 0.28
    links.new(grain.outputs["Fac"], relief.inputs["Height"])
    links.new(relief.outputs["Normal"], shader.inputs["Normal"])
    # Position, Halbachsen und eigenes Rauschfeld je Fels.
    rocks = [((-2.7, 0.8, 0.35), (3.3, 2.6, 1.8)),
             ((2.8, 4.4, 0.65), (2, 1.8, 3.0)),
             ((5.1, 5.7, 0.36), (1.25, 1, 1.45)),
             ((-0.4, -2.6, 0.1), (1.05, 0.6, 0.48))]
    for index, (position, axes) in enumerate(rocks):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=position)
        rock = move_object(bpy.context.object, group, f"Klippe {index+1}")
        for vertex in rock.data.vertices:
            direction = vertex.co.copy()
            sample = direction * 2.4 + Vector((4.1*index, 0.2, 1.8))
            factor = 1 + 0.26*noise.noise_vector(sample).x
            vertex.co = [direction[i]*factor*axes[i] for i in range(3)]
        rock.data.update()
        rock.data.materials.append(mat)


def water(group):
    # Zuerst geometrische Dünung, danach kleine Shaderwellen mit unabhängiger Richtung.
    nx, ny = 120, 100
    points, faces = [], []
    for j in range(ny+1):
        y = -16 + 46*j/ny
        for i in range(nx+1):
            x = -24 + 48*i/nx
            edge = min(1, i/8, j/8, (nx-i)/8, (ny-j)/8)
            taper = edge*edge*(3-2*edge)
            z = taper*(0.043*math.sin(1.9*x+0.7*y) + 0.022*math.sin(0.4*x-2.4*y))
            points.append((x, y, z))
            if i and j:
                end = len(points)-1
                faces.append((end-nx-2, end-nx-1, end, end-1))
    # Ein grober Außenring führt das nahe Wellenfeld bis zum Horizont fort.
    stride = nx+1
    outline = (list(range(nx+1)) + [j*stride+nx for j in range(1, ny+1)] +
               [ny*stride+i for i in range(nx-1, -1, -1)] +
               [j*stride for j in range(ny-1, 0, -1)])
    outer = len(points)
    for k in outline:
        x, y, z = points[k]
        points.append((x*25, y*25, 0))
    for k, inner in enumerate(outline):
        after = (k+1) % len(outline)
        faces.append((inner, outer+k, outer+after, outline[after]))
    mesh = bpy.data.meshes.new("Dünung")
    mesh.from_pydata(points, [], faces)
    mesh.update()
    obj = bpy.data.objects.new("Wasserfläche", mesh)
    group.objects.link(obj)
    for face in mesh.polygons:
        face.use_smooth = True
    mat, shader = surface("Küste · Wasser", (0.035, 0.16, 0.18), 0.17)
    shader.inputs["IOR"].default_value = 1.333
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    tex = nodes.new("ShaderNodeTexCoord")
    ripples = nodes.new("ShaderNodeTexNoise")
    ripples.inputs["Scale"].default_value = 5.2
    links.new(tex.outputs["Object"], ripples.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.19
    bump.inputs["Distance"].default_value = 0.035
    links.new(ripples.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    obj.data.materials.append(mat)


def scale_marker(group):
    red, _ = surface("Messlatte · Rot", (0.63, 0.045, 0.021), 0.5)
    white, _ = surface("Messlatte · Hell", (0.83, 0.8, 0.68), 0.5)
    for index in range(4):
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.075, depth=0.25,
                                           location=(0.9, -1.0, 0.125 + index*0.25))
        obj = move_object(bpy.context.object, group, f"Messlatte · Abschnitt {index+1}")
        obj.data.materials.append((red, white)[index % 2])


def sky(scene):
    world = bpy.data.worlds.new("Küste · Tageshimmel")
    world.use_nodes = True
    scene.world = world
    nodes, links = world.node_tree.nodes, world.node_tree.links
    atmosphere = nodes.new("ShaderNodeTexSky")
    sky_types = {item.identifier for item in atmosphere.bl_rna.properties["sky_type"].enum_items}
    atmosphere.sky_type = "MULTIPLE_SCATTERING" if "MULTIPLE_SCATTERING" in sky_types else "NISHITA"
    atmosphere.sun_elevation = math.radians(20)
    atmosphere.sun_rotation = math.radians(115)
    background = nodes.get("Background")
    background.inputs["Strength"].default_value = 0.35
    links.new(atmosphere.outputs["Color"], background.inputs["Color"])


def fog(group, density, drift):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.0, 1.6))
    domain = move_object(bpy.context.object, group, "Bodennebel · 3,2 Einheiten hoch")
    domain.scale = (30, 28, 3.2)
    domain.display_type = "WIRE"
    mat = bpy.data.materials.new("Küste · Höhennebel")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.remove(nodes.get("Principled BSDF"))
    tex = nodes.new("ShaderNodeTexCoord")
    split = nodes.new("ShaderNodeSeparateXYZ")
    links.new(tex.outputs["Generated"], split.inputs[0])
    height = nodes.new("ShaderNodeMath")
    height.operation = "SUBTRACT"
    height.label = "1 minus relative Höhe"
    height.inputs[0].default_value = 1
    links.new(split.outputs["Z"], height.inputs[1])
    falloff = nodes.new("ShaderNodeMath")
    falloff.operation = "POWER"
    falloff.label = "Quadratischer Höhenabfall"
    falloff.inputs[1].default_value = 2
    links.new(height.outputs[0], falloff.inputs[0])

    mapping = nodes.new("ShaderNodeMapping")
    mapping.label = "Banken ziehen über die Küste"
    mapping.inputs["Scale"].default_value = (5.2, 3.6, 0.65)
    links.new(tex.outputs["Generated"], mapping.inputs["Vector"])
    offset = mapping.inputs["Location"]
    offset.keyframe_insert(data_path="default_value", index=0, frame=1)
    offset.default_value[0] = drift
    offset.keyframe_insert(data_path="default_value", index=0, frame=96)
    cloud = nodes.new("ShaderNodeTexNoise")
    cloud.inputs["Scale"].default_value = 1.0
    cloud.inputs["Detail"].default_value = 2
    links.new(mapping.outputs["Vector"], cloud.inputs["Vector"])
    banks = nodes.new("ShaderNodeValToRGB")
    banks.color_ramp.elements[0].position = 0.31
    banks.color_ramp.elements[1].position = 0.67
    links.new(cloud.outputs["Fac"], banks.inputs["Fac"])
    shaped = nodes.new("ShaderNodeMath")
    shaped.operation = "MULTIPLY"
    links.new(falloff.outputs[0], shaped.inputs[0])
    links.new(banks.outputs["Color"], shaped.inputs[1])
    strength = nodes.new("ShaderNodeMath")
    strength.operation = "MULTIPLY"
    strength.label = "Dichte am Boden"
    links.new(shaped.outputs[0], strength.inputs[0])
    strength.inputs[1].default_value = density
    shader = nodes.new("ShaderNodeVolumePrincipled")
    shader.inputs["Color"].default_value = (0.83, 0.9, 0.96, 1)
    shader.inputs["Anisotropy"].default_value = 0.2
    links.new(strength.outputs[0], shader.inputs["Density"])
    links.new(shader.outputs["Volume"], nodes.get("Material Output").inputs["Volume"])
    domain.data.materials.append(mat)


def camera(scene, group):
    data = bpy.data.cameras.new("Küstenansicht")
    obj = bpy.data.objects.new("Küstenansicht", data)
    group.objects.link(obj)
    obj.location = (8, -13, 3.7)
    obj.rotation_euler = (Vector((0, 2.2, 0.95)) - obj.location).to_track_quat("-Z", "Y").to_euler()
    data.lens = 36
    data.clip_end = 1000
    scene.camera = obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--demo", action="store_true", help="Create an empty practice scene with a camera")
    parser.add_argument("--camera", action="store_true", help="Create and activate a coastal camera")
    parser.add_argument("--parts", default=",".join(PARTS), help="Comma-separated: "+", ".join(PARTS))
    parser.add_argument("--density", type=float, default=0.18, help="Maximum fog density")
    parser.add_argument("--drift", type=float, default=1.6, help="Texture offset between frames 1 and 96")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    parts = {PARTS.get(item.strip(), item.strip()) for item in args.parts.split(",")}
    if parts - set(PARTS.values()):
        parser.error("Unknown part. Valid parts: "+", ".join(PARTS))
    if not math.isfinite(args.density) or args.density < 0 or not math.isfinite(args.drift):
        parser.error("Specify a finite nonnegative density and a finite offset.")
    output = args.output.resolve()
    if output.exists() or output.suffix.lower() != ".blend":
        parser.error("Choose a new .blend file for output.")
    if args.demo and bpy.data.filepath:
        parser.error("Use --demo only when starting with an empty scene.")
    if args.demo:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    group = bpy.data.collections.new("Lokalstudio · Küste")
    scene.collection.children.link(group)
    if "fels" in parts:
        rock_group(group)
    if "wasser" in parts:
        water(group)
    if "massstab" in parts:
        scale_marker(group)
    if "himmel" in parts:
        sky(scene)
    if "nebel" in parts:
        fog(group, args.density, args.drift)
    if args.demo or args.camera:
        camera(scene, group)
    if args.demo:
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 16
        scene.cycles.use_denoising = True
        scene.render.resolution_x, scene.render.resolution_y = 640, 360
        scene.render.resolution_percentage = 100
        scene.render.fps = 24
        scene.frame_end = 96
        scene.unit_settings.system = "METRIC"
    scene.frame_set(scene.frame_current)
    output.parent.mkdir(exist_ok=True, parents=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)


if __name__ == "__main__":
    main()
