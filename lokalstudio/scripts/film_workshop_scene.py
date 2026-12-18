"""Blender atelier: editable sets, shared surface recipes, atmospheres and shot keys."""

import json
import math
import random
import sys
from pathlib import Path
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_fields import plan_fields
from render_device import RenderDevice
from scene_names import find

look, dest, engine, still, *shot_file = sys.argv[sys.argv.index("--") + 1 :]
dest = Path(dest)
welt = {}
if "--welt" in shot_file:
    i = shot_file.index("--welt")
    welt = plan_fields(json.loads(Path(shot_file[i + 1]).read_text("utf-8-sig")), 'world')
    del shot_file[i : i + 2]
meta = {}
rng = random.Random(7903)
if look != "shotliste":
    bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
tau = math.tau


def surface(name, rgb, metal=0, rough=0.48, emission=0, transmission=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    bs = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for key, val in [
        ("Base Color", (*rgb, 1)),
        ("Metallic", metal),
        ("Roughness", rough),
        ("Transmission Weight", transmission),
        ("Emission Color", (*rgb, 1)),
        ("Emission Strength", emission),
    ]:
        bs.inputs[key].default_value = val
    return m


def wear(m, scale, deep):
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    base = tuple(bs.inputs["Base Color"].default_value)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    color = nt.nodes.new("ShaderNodeValToRGB")
    color.color_ramp.elements[0].color = tuple(v * 0.24 for v in base[:3]) + (1,)
    color.color_ramp.elements[1].color = base
    nt.links.new(noise.outputs["Fac"], color.inputs["Fac"])
    nt.links.new(color.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bs.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = deep
    bump.inputs["Strength"].default_value = 0.2
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def finish(name, mat):
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat)
    return o


def block(name, pos, dims, mat, edge=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    o = finish(name, mat)
    o.dimensions = dims
    if edge:
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        b = o.modifiers.new("Edge radius", "BEVEL")
        b.width = edge
        b.segments = 3
        o.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return o


def ball(name, pos, r, mat, axes=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=r, location=pos)
    o = finish(name, mat)
    o.scale = axes
    for f in o.data.polygons:
        f.use_smooth = True
    return o


def ring(name, pos, r, minor, mat, rotation):
    bpy.ops.mesh.primitive_torus_add(
        location=pos,
        major_radius=r,
        minor_radius=minor,
        rotation=rotation,
        major_segments=72,
        minor_segments=10,
    )
    return finish(name, mat)


def mesh(name, vs, fs, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.update()
    o = bpy.data.objects.new(name, me)
    s.collection.objects.link(o)
    me.materials.append(mat)
    return o


def look_at(o, p):
    o.rotation_euler = (Vector(p) - o.location).to_track_quat("-Z", "Y").to_euler()


def light(name, pos, target, power, color, size, kind="AREA"):
    d = bpy.data.lights.new(name, kind)
    d.energy = power
    d.color = color
    if kind == "AREA":
        d.shape = "DISK"
        d.size = size
    if kind == "SPOT":
        d.spot_size = size
        d.spot_blend = 0.35
    o = bpy.data.objects.new(name, d)
    s.collection.objects.link(o)
    o.location = pos
    look_at(o, target)
    return o


def volume():
    m = bpy.data.materials.new("Gas | glowing density")
    m.use_nodes = True
    nt = m.node_tree
    output = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    for link in list(output.inputs["Surface"].links):
        nt.links.remove(link)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.noise_dimensions = "4D"
    noise.inputs["Scale"].default_value = 3.6
    nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
    for f, v in [(1, 0), (48, 0.7)]:
        noise.inputs["W"].default_value = v
        noise.inputs["W"].keyframe_insert("default_value", frame=f)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.42
    ramp.color_ramp.elements[1].position = 0.64
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    node = nt.nodes.new("ShaderNodeVolumePrincipled")
    node.inputs["Color"].default_value = (0.42, 0.58, 0.77, 1)
    node.inputs["Emission Color"].default_value = (0.19, 0.32, 0.56, 1)
    for k, amount in [("Density", 0.19), ("Emission Strength", 0.045)]:
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = amount
        nt.links.new(ramp.outputs["Color"], mul.inputs[0])
        nt.links.new(mul.outputs[0], node.inputs[k])
    nt.links.new(node.outputs["Volume"], output.inputs["Volume"])
    return block("Gas domain", (0.2, 1, 1.6), (6, 3, 3.2), m)


def sky_map(name, night):
    # Equirectangular linear sky including a finite sun disc. Cache as packed image and EXR.
    import numpy as np

    h, w = (1024, 2048) if night else (256, 512)
    y, x = np.mgrid[:h, :w]
    lat = (y + 0.5) / h * math.pi - math.pi / 2
    lon = (x + 0.5) / w * tau - math.pi
    t = np.maximum(0, np.sin(lat))[..., None] ** 0.45
    lo = np.array([0.009, 0.014, 0.029]) if night else np.array([0.72, 0.54, 0.36])
    hi = np.array([0.006, 0.011, 0.025]) if night else np.array([0.12, 0.30, 0.58])
    rgb = lo * (1 - t) + hi * t
    if not night:
        dot = np.sin(lat) * math.sin(0.27) + np.cos(lat) * math.cos(0.27) * np.cos(lon - 1.1)
        rgb += np.exp(-np.maximum(0, 1 - dot) * 9000)[..., None] * np.array([18, 11, 5])
    else:
        rand = np.random.default_rng(17)
        stars = rand.random((h, w)) > 0.99915
        rgb += stars[..., None] * 3.8
    rgba = np.ones((h, w, 4), np.float32)
    rgba[:, :, :3] = rgb
    im = bpy.data.images.new(name, w, h, float_buffer=True)
    im.pixels.foreach_set(rgba.ravel())
    im.file_format = "OPEN_EXR"
    im.filepath_raw = str(dest / "himmel.exr")
    im.save()
    im.pack()
    nt = s.world.node_tree
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = im
    nt.links.new(env.outputs[0], next(n for n in nt.nodes if n.type == "BACKGROUND").inputs["Color"])


def blades(material, count, wood, forest):
    vs = []
    fs = []
    for i in range(count):
        x = rng.uniform(-5, 5)
        y = rng.uniform(-1, 8)
        h = rng.uniform(0.14, 0.64)
        w = 0.032
        if forest and i < 26:
            height = rng.uniform(2.2, 4.3)
            rad = 0.11 + height * 0.025
            trunk = block("Trunk", (x, y, height / 2), (rad, rad, height), wood, 0.03)
            for j in range(3):
                bpy.ops.mesh.primitive_cone_add(
                    vertices=12,
                    radius1=0.75 - j * 0.14,
                    radius2=0,
                    depth=1.65,
                    location=(x, y, height - 0.95 + j * 0.44),
                )
                finish("Conifer crown", material)
        k = len(vs)
        vs.extend(
            [
                (x - w, y, 0),
                (x + w, y, 0),
                (x + w * 0.6 + 0.08, y + 0.03, h * 0.66),
                (x + 0.14, y + 0.09, h),
                (x - w * 0.6 + 0.08, y + 0.03, h * 0.66),
            ]
        )
        fs.extend([(k, k + 1, k + 2, k + 4), (k + 4, k + 2, k + 3)])
    mesh("Grass field", vs, fs, material)


def ocean(water, foam):
    n = 105
    vs = []
    fs = []
    fv = []
    ff = []
    length = float(welt.get("wellenlaenge_m", 2.6))
    amplitude = float(welt.get("amplitude_m", 0.18))
    if length <= 0.7 or amplitude <= 0:
        raise ValueError("For this grid, use a wavelength above 0.7 m and a positive amplitude.")
    for j in range(n):
        for i in range(n):
            x = (i / n - 0.5) * 18
            y = (j / n - 0.25) * 18
            phase = tau * (x + 0.28 * y) / length
            z = amplitude * math.cos(phase) + 0.06 * math.sin(tau * y / 1.8)
            vs.append((x, y, z))
            if i < n - 1 and j < n - 1:
                k = j * n + i
                fs.append((k, k + 1, k + n + 1, k + n))
                if math.cos(phase) > 0.94 and rng.random() < 0.27:
                    k = len(fv)
                    fv.extend(
                        [
                            (x, y, z + 0.024),
                            (x + 0.025, y + 0.10, z + 0.024),
                            (x + 0.013, y + 0.19, z + 0.02),
                        ]
                    )
                    ff.append((k, k + 1, k + 2))
    wave = mesh("Open sea", vs, fs, water)
    wave["wellenlaenge_x_m"] = length
    wave["amplitude_hauptwelle_m"] = amplitude
    row = vs[n * (n // 2) : n * (n // 2 + 1)]
    peaks = [row[i][0] for i in range(1, n - 1) if row[i - 1][2] < row[i][2] > row[i + 1][2]]
    meta.update(
        wellenlaenge_soll_m=length,
        wellenlaenge_am_netz_m=(peaks[-1] - peaks[0]) / (len(peaks) - 1) if len(peaks) > 1 else None,
        amplitude_soll_m=amplitude,
        amplitude_am_netz_m=(max(v[2] for v in row) - min(v[2] for v in row)) / 2,
        anzahl_gischt_polygone=len(ff),
    )
    spray = mesh("Spray crests", fv, ff, foam)
    for o in (wave, spray):
        o.location.x = -0.25
        o.keyframe_insert("location", frame=1)
        o.location.x = 0.25
        o.keyframe_insert("location", frame=48)
    for f in wave.data.polygons:
        f.use_smooth = True


def stages():
    s.world = bpy.data.worlds.new("Sky")
    s.world.use_nodes = True
    sky_map("Local sky", look in ("nacht", "orbital"))
    s.render.engine = engine
    s.cycles.samples = 6
    s.cycles.use_denoising = True
    s.render.resolution_x = 480
    s.render.resolution_y = 270
    s.render.resolution_percentage = 100
    s.render.fps = 24
    s.frame_start = 1
    s.frame_end = 48
    metal = wear(surface("Bronze", (0.57, 0.255, 0.072), 0.8), 45, 0.008)
    slate = wear(surface("Rock", (0.17, 0.21, 0.25)), 4, 0.035)
    leaf = wear(surface("Foliage", (0.065, 0.24, 0.047), rough=0.67), 19, 0.008)
    wood = wear(surface("Wood", (0.32, 0.14, 0.055)), 14, 0.009)
    water = surface("Water", (0.035, 0.19, 0.26), 0.22, 0.16, transmission=0.28)
    glow = surface("Glowing seam", (0.98, 0.42, 0.09), rough=0.35, emission=3)
    fabric = wear(surface("Fabric", (0.35, 0.12, 0.07), rough=0.79), 180, 0.003)
    if look not in ("orbital", "meer", "makro", "optikvergleich"):
        block("Ground", (0, 2, -0.10), (150, 150, 0.2), leaf if look in ("wald", "wiese") else slate)
    if look == "nacht":
        s.view_settings.exposure = -1.9
    if look in ("zimmer", "nacht", "material"):
        block("Back wall", (0, 3, 1.75), (8, 0.12, 3.5), slate)
        block("Worktop", (0, 0.35, 0.60), (3.2, 1.9, 0.14), wood, 0.035)
        for x in [-1.25, 1.25]:
            for y in [-0.36, 0.99]:
                block("Table leg", (x, y, 0.30), (0.12, 0.12, 0.6), metal, 0.016)
        ball("Front sample", (-0.55, -0.28, 0.95), 0.28, metal)
        ball(
            "Rear sample",
            (0.65, 0.7, 1.03),
            0.36,
            surface("Glass", (0.83, 0.94, 0.99), 0.0, 0.10, transmission=0.94),
        )
        for i in range(7):
            block("Window mullion", (-2.1, 0.05 + i * 0.38, 2.0), (0.10, 0.055, 2.0), wood)
        light("Window projection", (-3.8, -0.5, 3.3), (0, 1, 0.3), 2000, (1, 0.81, 0.56), 0.95, "SPOT")
        volume()
        if look == "material":
            for x in [-0.88, -0.5, -0.12, 0.26, 0.64, 1.02]:
                block("Panel", (x, 0.8, 1.45), (0.34, 0.09, 0.58), metal, 0.025)
                block("Light strip", (x, 0.742, 1.53), (0.22, 0.009, 0.019), glow, 0.004)
            bpy.ops.object.text_add(location=(-1.1, 0.73, 1.68), rotation=(math.pi / 2, 0, 0))
            label = finish("Label", glow)
            label.data.body = "ATELIER  /  04"
            label.data.size = 0.14
            block("Fabric swatch", (0.98, -0.36, 0.70), (0.6, 0.45, 0.04), fabric, 0.015)
    if look in ("wald", "wiese"):
        blades(leaf, 1100, wood, look == "wald")
        for i in range(8):
            ball(
                "Scale reference stone",
                (rng.uniform(-3, 3), rng.uniform(0, 5), 0.15),
                0.32,
                slate,
                (1.3, 0.75, 0.62),
            )
    if look == "meer":
        ocean(water, surface("Foam", (0.88, 0.92, 0.94), rough=0.67))
        for i in range(5):
            ball("Cliff", (i * 0.7 - 2, 1 + i * 0.35, 0.08), 0.8, slate, (0.7, 0.85, 1.1 - i * 0.12))
        bolt = light("Lightning", (2, 2, 5), (0, 2, 0), 0, (0.67, 0.79, 1), 4)
        for f, v in [(1, 0), (22, 0), (23, 6500), (24, 600), (25, 0)]:
            bolt.data.energy = v
            bolt.data.keyframe_insert("energy", frame=f)
    if look == "orbital":
        start_objects = set(s.objects)
        ball("Reactor core", (0, 0, 1.6), 0.49, glow)
        for j in range(4):
            rotor = ring(
                "Gimbal ring",
                (0, 0, 1.6),
                0.83 + j * 0.23,
                0.037,
                metal,
                (0.7 + j * 0.32, 0.3 * j, 0.22 * j),
            )
            rotor.keyframe_insert("rotation_euler", frame=1)
            rotor.rotation_euler.z += 0.65
            rotor.keyframe_insert("rotation_euler", frame=48)
        for j in range(32):
            a = j * tau / 32
            tile = block(
                "Shell segment",
                (2.15 * math.cos(a), 2.15 * math.sin(a), 1.57),
                (0.10, 0.38, 0.47),
                slate,
                0.024,
            )
            tile.rotation_euler.z = a
        for i in range(5):
            block("Gallery", (-1.9, 0.3 + i * 0.49, 1.15), (0.25, 0.42, 0.08), metal)
        radius = float(welt.get("stationsradius_m", 2.15))
        if radius <= 0:
            raise ValueError("Station radius must be positive.")
        ratio = radius / 2.15
        for obj in set(s.objects) - start_objects:
            obj.location *= ratio
            obj.scale *= ratio
        if welt.get("massstab", False):
            x, y, z = radius * 0.6, -radius * 0.8, 1.57 * ratio
            for k in (-0.5, 0.5):
                block("Door post", (x + k, y, z + 1.05), (0.10, 0.18, 2.1), glow)
            block("Door lintel", (x, y, z + 2.05), (1.1, 0.18, 0.10), glow)
            block("Service platform", (x, y - 0.4, z - 0.1), (4, 2, 0.2), slate)
            block("Figure body", (x + 1, y - 0.5, z + 0.78), (0.42, 0.3, 1.55), fabric, 0.08)
            ball("Figure head", (x + 1, y - 0.5, z + 1.615), 0.145, fabric)
            meta.update(tuerhoehe_m=2.1, figurhoehe_m=1.76)
        meta["stationsradius_m"] = radius
    light("Key light", (-2, -3, 5), (0, 1, 0.9), 480 if look == "nacht" else 830, (1, 0.83, 0.61), 3.5)
    light("Rim light", (2, 2, 4), (0, 0, 1), 550, (0.57, 0.73, 1), 2.5)
    bpy.ops.object.camera_add(location=(3.8, -5.2, 2.8))
    camera = bpy.context.object
    camera.name = "Film camera"
    s.camera = camera
    look_at(camera, (0, 0.65, 1.1))
    camera.data.lens = 37
    if look in ("wald", "wiese", "meer"):
        look_at(camera, (0, 2, 0.6))
    if look == "orbital":
        camera.location *= ratio
        look_at(camera, (0, 0, 1.55 * ratio))
        camera.data.clip_end = max(100, 20 * radius)
        for lamp in (o for o in s.objects if o.type == "LIGHT"):
            lamp.location *= ratio
            lamp.data.energy *= ratio**2
            lamp.data.size *= ratio
    if look in ("zimmer", "material", "nacht"):
        near = Vector((-0.55, -0.28, 0.95))
        far = Vector((0.65, 0.7, 1.03))
        camera.location = (0.12, -2.65, 1.37)
        look_at(camera, (0.02, 0.44, 1.08))
        camera.data.lens = 46
        dof = camera.data.dof
        dof.use_dof = True
        dof.aperture_fstop = 1.4
        for f, pt in [(1, near), (12, near), (36, far), (48, far)]:
            distance = (pt - camera.location).dot(
                camera.rotation_euler.to_quaternion() @ Vector((0, 0, -1))
            )
            dof.focus_distance = distance
            dof.keyframe_insert("focus_distance", frame=f)
    if look == "makro":
        camera.location = (0, 0, 0)
        look_at(camera, (0, 1, 0))
        camera.data.lens = 46
        camera.data.sensor_width = 36
        dof = camera.data.dof
        dof.use_dof = True
        dof.aperture_fstop = 1.4
        white = surface("Macro white", (0.9, 0.9, 0.9), emission=1)
        black = surface("Macro black", (0.004, 0.004, 0.004))
        for idx, (distance, lateral) in enumerate(((0.4, -0.068), (0.54, 0.094))):
            block("Test field", (lateral, distance, 0), (0.116, 0.004, 0.095), black)
            for j in range(11):
                block(
                    "Test line",
                    (lateral - 0.05 + j * 0.010, distance - 0.003, 0),
                    (0.004, 0.003, 0.083),
                    white,
                )
            for frame in (1, 10) if idx == 0 else (38, 48):
                dof.focus_distance = distance
                dof.keyframe_insert("focus_distance", frame=frame)
        s.cycles.samples = 20
    if look == "optikvergleich":
        # Physical dimensions and angular frequency match web/focus.js.
        camera.location = (0, 0, 0)
        look_at(camera, (0, 1, 0))
        camera.data.lens = 46
        camera.data.sensor_width = 36
        camera.data.dof.use_dof = True
        camera.data.dof.aperture_fstop = 1.8
        chart = bpy.data.materials.new("Checkerboard")
        chart.use_nodes = True
        nt = chart.node_tree
        coords = nt.nodes.new("ShaderNodeTexCoord")
        check = nt.nodes.new("ShaderNodeTexChecker")
        nt.links.new(coords.outputs["UV"], check.inputs["Vector"])
        check.inputs["Scale"].default_value = 32
        for k, lum in [("Color1", 24 / 255), ("Color2", 232 / 255)]:
            check.inputs[k].default_value = (lum, lum, lum, 1)
        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(check.outputs["Color"], em.inputs["Color"])
        nt.links.new(
            em.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"]
        )
        for i, (side, depth) in enumerate(((-1, 0.26), (1, 0.43))):
            bpy.ops.mesh.primitive_plane_add(
                size=0.28 * depth, location=(side * 0.17 * depth, depth, 0), rotation=(math.pi / 2, 0, 0)
            )
            finish("Test chart", chart)
            camera.data.dof.focus_distance = depth
            camera.data.dof.keyframe_insert("focus_distance", frame=1 + 24 * i)
        s.render.resolution_x = 960
        s.render.resolution_y = 540
        s.view_settings.view_transform = "Standard"
        s.cycles.samples = 64
        s.cycles.use_denoising = False
    s.frame_set(1)


def shots(path):
    config = json.loads(Path(path).read_text("utf-8-sig"))
    if "fps" in config:
        rate = float(config["fps"])
        if not 0.01 <= rate <= 240:
            raise ValueError("Invalid frame rate in the shot list.")
        s.render.fps = math.ceil(rate)
        s.render.fps_base = s.render.fps / rate
    last = None
    for item in config["shots"]:
        numbers = [key["frame"] for key in item["keys"]]
        if (not numbers or any(type(n) is not int for n in numbers)
            or numbers != sorted(set(numbers)) or numbers[0] != item["start"]):
            raise ValueError("Each shot needs ordered keyframes beginning at its start frame.")
        for key in item["keys"]:
            if (len(key["position"]) != 3 or len(key["target"]) != 3
                or not all(math.isfinite(v) for v in [*key["position"], *key["target"], key["lens"], key["focus"], key["ev"]])
                or min(key["lens"], key["focus"]) <= 0):
                raise ValueError(f'Invalid camera settings for frame {key["frame"]}.')
        if last is not None and item["start"] <= last:
            raise ValueError("Camera shots overlap.")
        last = numbers[-1]
    if last is None:
        raise ValueError("The shot list is empty.")
    for marker in list(s.timeline_markers):
        if marker.camera and config["shots"][0]["start"] <= marker.frame <= last:
            s.timeline_markers.remove(marker)
    for item in config["shots"]:
        cam = find(s.objects, item["camera"])
        if not cam or cam.type != "CAMERA":
            raise ValueError(item["camera"])
        item["camera"] = cam.name
        if cam.data.users > 1:
            cam.data = cam.data.copy()
        rotation_path = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(
            cam.rotation_mode, "rotation_euler"
        )
        marker = s.timeline_markers.new(item.get("name", cam.name), frame=item["start"])
        marker.camera = cam
        # Replacing a shot must remove intermediate authored keys on the same channels.
        # Keep other camera properties, objects, and keyframes outside the replacement.
        for owner, paths in ((cam, {"location", rotation_path}), (cam.data, {"lens", "dof.focus_distance"}),
                             (s, {"view_settings.exposure"})):
            anim = owner.animation_data
            if not anim or not anim.action or not anim.action_slot:
                continue
            if anim.action.users > 1:
                slot_id = anim.action_slot.identifier
                anim.action = anim.action.copy()
                anim.action_slot = anim.action.slots[slot_id]
            for layer in anim.action.layers:
                for strip in layer.strips:
                    channels = strip.channelbag(anim.action_slot)
                    if not channels:
                        continue
                    for curve in channels.fcurves:
                        if curve.data_path not in paths:
                            continue
                        for i in reversed(range(len(curve.keyframe_points))):
                            point = curve.keyframe_points[i]
                            if item["start"] <= point.co.x <= item["keys"][-1]["frame"]:
                                curve.keyframe_points.remove(point, fast=True)
                        curve.update()
        for key in item["keys"]:
            f = key["frame"]
            s.frame_set(f)
            origin, target = Vector(key["position"]), Vector(key["target"])
            if (target - origin).length < 1e-8:
                raise ValueError(f'Frame {f}: Camera position and target coincide.')
            world = (target - origin).to_track_quat("-Z", "Y").to_matrix().to_4x4()
            world.translation = origin
            scale = cam.scale.copy()
            cam.matrix_world = world
            cam.scale = scale
            cam.data.lens = key["lens"]
            cam.keyframe_insert("location", frame=f)
            cam.keyframe_insert(rotation_path, frame=f)
            cam.data.keyframe_insert("lens", frame=f)
            cam.data.dof.use_dof = True
            cam.data.dof.focus_object = None
            cam.data.dof.focus_distance = key["focus"]
            cam.data.dof.keyframe_insert("focus_distance", frame=f)
            s.view_settings.exposure = key["ev"]
            s.view_settings.keyframe_insert("exposure", frame=f)
    s.frame_start = min(i["start"] for i in config["shots"])
    s.frame_end = max(k["frame"] for i in config["shots"] for k in i["keys"])
    if s.frame_start != config["shots"][0]["start"] or s.frame_end != last:
        raise ValueError("Frame limits are outside the range supported by Blender.")
    for item in config["shots"]:
        for key in item["keys"]:
            s.frame_set(key["frame"])
            cam = s.camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
            pos = Vector(key["position"])
            direction = (Vector(key["target"]) - pos).normalized()
            actual = (cam.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
            if (cam.name != item["camera"] or (cam.matrix_world.translation - pos).length > 1e-4
                or actual.dot(direction) < 0.99999
                or not math.isclose(cam.data.lens, key["lens"], rel_tol=1e-5)
                or cam.data.dof.focus_object or not math.isclose(cam.data.dof.focus_distance, key["focus"], rel_tol=1e-5)
                or not math.isclose(s.view_settings.exposure, key["ev"], abs_tol=1e-5)):
                raise ValueError(f'Frame {key["frame"]}, {item["camera"]}: Camera settings, limits, drivers or constraints override the saved targets.')


if look != "shotliste":
    stages()
else:
    bpy.ops.file.make_paths_absolute()
    if engine != "beibehalten":
        s.render.engine = engine
if shot_file:
    shots(shot_file[0])
s.frame_set(s.frame_start if still == "auto" else int(still))
s.render.filepath = "//preview.png"
s.render.image_settings.file_format = "PNG"
bpy.ops.wm.save_as_mainfile(filepath=str(dest / "film.blend"), relative_remap=False, compress=True)
s.render.filepath = str(dest / "preview.png")
device = RenderDevice()
device.render(s)
(dest / "scene.json").write_text(
    json.dumps(
        dict(
            look=look,
            engine=s.render.engine,
            device=device.report,
            frame=s.frame_current,
            objects=len(s.objects),
            focus_m=s.camera.data.dof.focus_distance,
            f_stop=s.camera.data.dof.aperture_fstop,
            **meta,
        )
    ),
    encoding="utf-8",
)
