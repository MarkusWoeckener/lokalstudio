"""Build and measure a hollow jar from a project drawing and its traced dimensions."""
import json
import math
import sys
import tempfile
from pathlib import Path

import bpy
from mathutils import Vector


def build(plan, reference):
    profile = plan["outer_profile_cm"]
    heights = [z for z, diameter in profile]
    wall, base = plan["wall_cm"], plan["base_cm"]
    if (len(profile) < 3 or heights[0] != 0 or any(b <= a for a, b in zip(heights, heights[1:]))
            or not 0 < base < heights[-1] or wall <= 0 or any(d <= 2 * wall for _, d in profile)):
        raise ValueError("Use increasing heights from zero, positive wall thickness and a base inside the jar.")
    if len(plan["handle_path_cm"]) < 3 or plan["handle_radius_cm"] <= 0:
        raise ValueError("Supply at least three handle center points and a positive tube radius.")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    image = bpy.data.images.load(str(reference))
    image.pack()
    image.use_fake_user = True
    material = bpy.data.materials.new(plan["material"])
    material.diffuse_color = (*plan["linear_rgb"], 1)
    material.use_nodes = True
    surface = material.node_tree.nodes.get("Principled BSDF")
    surface.inputs["Base Color"].default_value = material.diffuse_color
    surface.inputs["Roughness"].default_value = 0.85
    # Connect outside and inside rings across the lip, then cap the floor and underside.
    outside = [(z, d / 2) for z, d in profile]
    for (lo, r), (hi, s) in zip(outside, outside[1:]):
        if lo <= base <= hi:
            floor_radius = r + (s - r) * (base - lo) / (hi - lo) - wall
            break
    rings = outside + [(z, r - wall) for z, r in reversed(outside) if z > base] + [(base, floor_radius)]
    count = 96
    vertices = [(r * math.cos(i * math.tau/count)/100, r * math.sin(i * math.tau/count)/100, z/100)
                for z, r in rings for i in range(count)]
    faces = []
    for ring in range(len(rings) - 1):
        for i in range(count):
            a = ring * count + i
            b = ring * count + (i + 1) % count
            faces.append((a, b, b + count, a + count))
    faces.extend((tuple(reversed(range(count))), tuple(range(len(vertices) - count, len(vertices)))))
    mesh = bpy.data.meshes.new("Jar profile")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    body = bpy.data.objects.new("Jar body", mesh)
    jar = bpy.data.collections.new("Storage jar")
    scene.collection.children.link(jar)
    jar.objects.link(body)
    mesh.materials.append(material)
    for polygon in mesh.polygons:
        polygon.use_smooth = len(polygon.vertices) == 4
    for sign, name in ((-1,"Left handle"), (1,"Right handle")):
        curve = bpy.data.curves.new(name, "CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = plan["handle_radius_cm"] / 100
        curve.bevel_resolution = 4
        curve.use_fill_caps = True
        path = curve.splines.new("BEZIER")
        path.bezier_points.add(len(plan["handle_path_cm"]) - 1)
        for point, (x, z) in zip(path.bezier_points, plan["handle_path_cm"]):
            point.co = (sign * x / 100, 0, z / 100)
            point.handle_left_type = point.handle_right_type = "AUTO"
        handle = bpy.data.objects.new(name, curve)
        jar.objects.link(handle)
        handle.parent = body
        curve.materials.append(material)
    jar.asset_mark()
    height = heights[-1]/100
    width = max(max(d for _, d in profile), 2 * (max(abs(x) for x, _ in plan["handle_path_cm"]) + plan["handle_radius_cm"]))/100
    extent = max(height, width)
    target = Vector((0, 0, height/2))
    bpy.ops.object.camera_add(location=target + Vector((0.18, -2.2, 0.55)) * extent)
    camera = bpy.context.object
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 1.28 * extent
    camera.data.clip_start = extent / 1000
    camera.data.clip_end = extent * 10
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 6
    scene.world = bpy.data.worlds.new("Studio background")
    scene.world.color = (0.35, 0.35, 0.35)
    bpy.ops.object.light_add(type="AREA", location=target + Vector((-1, -1.5, 1.5)) * extent)
    light = bpy.context.object
    light.rotation_euler = (target-light.location).to_track_quat("-Z","Y").to_euler()
    light.data.energy = 110 * extent**2
    light.data.size = extent
    scene.render.resolution_x = scene.render.resolution_y = 480
    scene.render.resolution_percentage = 100
    scene.render.filepath = "//preview.png"


def verify(plan):
    vertices = bpy.data.objects["Jar body"].data.vertices
    profile = plan["outer_profile_cm"]
    highest = max(v.co.z for v in vertices) * 100
    def diameter(z):
        return 200 * max(math.hypot(v.co.x, v.co.y) for v in vertices if abs(v.co.z * 100 - z) < 0.0001)
    measurements = [(z, diameter(z)) for z, _ in profile]
    if abs(highest-profile[-1][0]) > 0.001 or any(abs(measured-expected) > 0.001
            for (_, measured), (_, expected) in zip(measurements, profile)):
        raise ValueError("Saved jar differs from the specified profile by more than 0.001 cm.")
    return {"height_cm": highest, "outer_profile_cm": measurements, "belly_cm": max(d for _, d in measurements),
            "outside_lip_cm": measurements[-1][1], "foot_cm": measurements[0][1]}


def main():
    plan_path, output = map(Path, sys.argv[sys.argv.index("--") + 1:])
    output = output.resolve()
    if output.exists():
        raise FileExistsError(output)
    plan = json.loads(plan_path.read_text("utf-8-sig"))
    build(plan, (plan_path.parent / plan["reference"]).resolve(strict=True))
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "jar"
        stage.mkdir()
        blend = stage / "jar.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend))
        bpy.ops.wm.open_mainfile(filepath=str(blend))
        report = verify(plan)
        (stage / "measurements.json").write_text(json.dumps(report, indent=2), "utf8")
        bpy.ops.render.render(write_still=True)
        stage.rename(output)


if __name__ == "__main__":
    main()
