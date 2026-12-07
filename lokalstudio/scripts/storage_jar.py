"""Build and measure a hollow jar from a project drawing and its traced dimensions."""
import json
import math
import sys
import tempfile
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_mesh import SURFACE_ATTRIBUTE, path_keep, revolve, segments_for, simplify, surface_codes, tube  # noqa: E402


def check_plan(plan):
    profile = plan["outer_profile_cm"]
    heights = [z for z, diameter in profile]
    wall, base = plan["wall_cm"], plan["base_cm"]
    if (len(profile) < 3 or heights[0] != 0 or any(b <= a for a, b in zip(heights, heights[1:]))
            or not 0 < base < heights[-1] or wall <= 0 or any(d <= 2 * wall for _, d in profile)):
        raise ValueError("Use increasing heights from zero, positive wall thickness and a base inside the jar.")
    if len(plan["handle_path_cm"]) < 3 or plan["handle_radius_cm"] <= 0:
        raise ValueError("Supply at least three handle center points and a positive tube radius.")


def body_rings(plan):
    """(height, radius, surface) in cm: up the outside, across the lip, down the inside to the floor."""
    wall, base = plan["wall_cm"], plan["base_cm"]
    outside = [(z, d / 2) for z, d in plan["outer_profile_cm"]]
    for (lo, r), (hi, s) in zip(outside, outside[1:]):
        if lo <= base <= hi:
            floor_radius = r + (s - r) * (base - lo) / (hi - lo) - wall
            break
    inside = [(z, r - wall) for z, r in reversed(outside) if z > base] + [(base, floor_radius)]
    return [(z, r, "outside") for z, r in outside] + [(z, r, "inside") for z, r in inside]


def handle_controls(plan, sign):
    """Handle centerline control points in meters; sign -1 mirrors the right handle to the left."""
    return [(sign * x / 100, 0, z / 100) for x, z in plan["handle_path_cm"]]


def game_parts(plan, settings, dense_path):
    """Game-mesh parts regenerated from the plan within the tolerances in `settings` (meters).

    Each surface tolerance is split between dropped profile points and ring corners;
    rarely seen inside surfaces use the inside tolerance. Each handle is resampled
    within the sweep-path tolerance, keeps its attachment ends and lead-in, and gets
    as many section corners as the section tolerance needs. Handles interpenetrate
    the body; the inside surface is the one they must not reach.
    """
    check_plan(plan)
    rings = [(z / 100, r / 100, label) for z, r, label in body_rings(plan)]
    limit = {"outside": settings["outside"], "inside": settings["inside"]}
    kept = []
    for label in ("outside", "inside"):
        indices = [i for i, ring in enumerate(rings) if ring[2] == label]
        profile = [rings[i][:2] for i in indices]
        kept += [indices[i] for i in simplify(profile, limit[label] / 2)]
    rings = [rings[i] for i in sorted(kept)]
    # A ring is as fine as the finest band it bounds, so the inside edge of the lip
    # follows the outside tolerance. Inside corners stay on the drawn surface so the
    # cavity never widens into the wall where attached parts end.
    corners = [segments_for(r, min(limit[label], limit[rings[max(k - 1, 0)][2]]) / 2,
                            inscribed=label == "inside") for k, (_, r, label) in enumerate(rings)]
    vertices, faces, labels, smooth = revolve(rings, corners)
    parts = [{"name": "Jar body", "vertices": vertices, "faces": faces, "labels": labels, "smooth": smooth,
              "info": {"rings": len(rings), "corners": sorted({c for c, _ in corners})}}]
    radius = plan["handle_radius_cm"] / 100
    count, corner_radius = segments_for(radius, settings["section"], inscribed=True)
    lead_in = settings.get("lead_in", 2 * radius)
    for sign, name in ((-1, "Left handle"), (1, "Right handle")):
        dense = dense_path(handle_controls(plan, sign))
        points = dense[path_keep(dense, settings["sweep_path"], lead_in)]
        vertices, faces, smooth = tube(points, count, corner_radius)
        parts.append({"name": name, "vertices": vertices, "faces": faces, "labels": ["outside"] * len(faces),
                      "smooth": smooth, "host": "Jar body", "forbidden": "inside",
                      "info": {"path_points": len(points), "section_corners": count, "lead_in_m": lead_in}})
    return parts


def build(plan, reference):
    check_plan(plan)
    heights = [z for z, _ in plan["outer_profile_cm"]]
    profile = plan["outer_profile_cm"]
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
    rings = [(z / 100, r / 100, label) for z, r, label in body_rings(plan)]
    vertices, faces, labels, smooth = revolve(rings, [(96, r) for _, r, _ in rings])
    mesh = bpy.data.meshes.new("Jar profile")
    mesh.from_pydata(vertices, [], faces)
    # Outside and inside faces, so a game handoff can measure each against its own tolerance.
    mesh.attributes.new(SURFACE_ATTRIBUTE, "INT", "FACE").data.foreach_set("value", surface_codes(labels))
    mesh.update()
    body = bpy.data.objects.new("Jar body", mesh)
    jar = bpy.data.collections.new("Storage jar")
    scene.collection.children.link(jar)
    jar.objects.link(body)
    mesh.materials.append(material)
    mesh.polygons.foreach_set("use_smooth", smooth)
    for sign, name in ((-1,"Left handle"), (1,"Right handle")):
        curve = bpy.data.curves.new(name, "CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = plan["handle_radius_cm"] / 100
        curve.bevel_resolution = 4
        curve.use_fill_caps = True
        path = curve.splines.new("BEZIER")
        path.bezier_points.add(len(plan["handle_path_cm"]) - 1)
        for point, co in zip(path.bezier_points, handle_controls(plan, sign)):
            point.co = co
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
