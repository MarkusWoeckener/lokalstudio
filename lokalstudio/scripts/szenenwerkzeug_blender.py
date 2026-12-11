"""Blender side of szenenwerkzeug.py."""

import json
import math
from pathlib import Path
import sys
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_fields import plan_fields
from mesh_topology import ring_segments
from scene_names import resolve

mode, folder, *args = sys.argv[sys.argv.index("--") + 1 :]
out = Path(folder)


def write(name, info):
    (out / name).write_text(json.dumps(info, ensure_ascii=False, indent=2, allow_nan=False), "utf8")


def sky():
    scene = bpy.context.scene
    if not scene.world:
        raise ValueError("The scene has no World.")
    scene.frame_set(scene.frame_current if args[1] == "aktuell" else int(args[1]))
    location = scene.camera.matrix_world.translation.copy() if scene.camera else Vector((0, 0, 0))
    for obj in scene.objects:
        obj.hide_render = True
    cam = bpy.data.cameras.new("EXR-Panorama")
    cam.type = "PANO"
    cam.panorama_type = "EQUIRECTANGULAR"
    obj = bpy.data.objects.new(cam.name, cam)
    scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (math.pi / 2, 0, -math.pi / 2)
    scene.camera = obj
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 4
    scene.cycles.use_denoising = False
    scene.render.film_transparent = False
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.render.use_border = False
    scene.render.use_multiview = False
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.render.resolution_x = int(args[0])
    scene.render.resolution_y = int(args[0]) // 2
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "32"
    scene.render.filepath = str(out / "welt.exr")
    bpy.ops.render.render(write_still=True)
    import numpy as np

    im = bpy.data.images.load(scene.render.filepath)
    pixels = np.empty(len(im.pixels), dtype=np.float32)
    im.pixels.foreach_get(pixels)
    rgb = pixels.reshape(-1, 4)[:, :3]
    write(
        "himmel.json",
        dict(
            world=scene.world.name,
            bild=scene.frame_current,
            groesse=list(im.size),
            rgb_mittel=rgb.mean(axis=0).tolist(),
            linear_min=float(rgb.min()),
            linear_max=float(rgb.max()),
        ),
    )


def render_collections(scene):
    """Collect paths eligible for direct rendering through any enabled view layer."""
    layers = (
        (bpy.context.view_layer,)
        if scene.render.use_single_layer
        else (layer for layer in scene.view_layers if layer.use)
    )
    pending = [layer.layer_collection for layer in layers]
    visible = set()
    while pending:
        path = pending.pop()
        if path.exclude or path.collection.hide_render:
            continue
        visible.add(path.collection.as_pointer())
        pending.extend(path.children)
    return visible


def motion(cfg):
    s = bpy.context.scene
    first = cfg.get("von", s.frame_start)
    last = cfg.get("bis", s.frame_end)
    if first > last or not s.camera:
        raise ValueError("Check the frame range and camera.")
    rules = {resolve(s.objects, k): v for k, v in cfg.get("regeln", {}).items()}
    names = [resolve(s.objects, n) for n in cfg.get("objekte", [])]
    if len(set(names)) != len(names) or any(s.objects.get(n) is None for n in names):
        raise ValueError("Check object names.")
    measurement_layer = bpy.context.view_layer
    if any(name not in measurement_layer.objects for name in names):
        measurement_layer = next(
            (layer for layer in s.view_layers if all(name in layer.objects for name in names)), None
        )
        if measurement_layer is None:
            # Excluded objects still need evaluated world transforms in this background copy.
            measurement_layer = s.view_layers.new("Lokalstudio motion measurement")
            measurement_layer.use = False
    previous = {}
    rows = []
    findings = []
    travel = {n: 0.0 for n in ["@kamera", *names]}
    angles = travel.copy()
    accepted = {
        "im_bild",
        "max_schritt_m",
        "max_drehung_grad",
        "max_bildschritt_px",
        "min_weg_m",
        "min_drehung_grad",
    }
    for label, rule in rules.items():
        if label not in travel or set(rule) - accepted:
            raise ValueError("Unknown motion rule: " + label)
        if any(not math.isfinite(v) or v < 0 for k, v in rule.items() if k != "im_bild"):
            raise ValueError("Limits must be finite and nonnegative.")
    unit = s.unit_settings.scale_length if s.unit_settings.system != "NONE" else 1

    def issue(f, n, t):
        findings.append(dict(bild=f, objekt=n, befund=t))

    for f in range(first, last + 1):
        s.frame_set(f)
        with bpy.context.temp_override(view_layer=measurement_layer):
            dg = bpy.context.evaluated_depsgraph_get()
        camera = s.camera.evaluated_get(dg)
        collections = render_collections(s)
        row = {"bild": f, "kamera": camera.name, "werte": {}}
        for name in travel:
            ob = camera if name == "@kamera" else s.objects[name].evaluated_get(dg)
            mat = ob.matrix_world
            pos = mat.translation.copy()
            rot = mat.to_quaternion()
            pixel = None
            visible = None
            if name != "@kamera":
                v = world_to_camera_view(s, camera, pos)
                pixel = [
                    v.x * s.render.resolution_x * s.render.resolution_percentage / 100,
                    (1 - v.y) * s.render.resolution_y * s.render.resolution_percentage / 100,
                ]
                visible = bool(
                    camera.data.clip_start <= v.z <= camera.data.clip_end
                    and 0 <= v.x <= 1
                    and 0 <= v.y <= 1
                    and not ob.hide_render
                    and any(c.as_pointer() in collections for c in s.objects[name].users_collection)
                )
            limits = rules.get(name, {})
            old = previous.get(name)
            record = dict(welt=list(pos), ursprung_px=pixel, ursprung_im_bild=visible)
            if visible is False and limits.get("im_bild"):
                issue(f, name, "Origin outside the camera frame or object hidden")
            if old:
                delta = (pos - old[0]).length * unit
                deg = math.degrees(2 * math.acos(min(1, abs(rot.dot(old[1])))))
                cut = camera.name != old[3] or f in cfg.get("schnitte", [])
                if not (name == "@kamera" and cut):
                    travel[name] += delta
                    angles[name] += deg
                    record.update(schritt_m=delta, drehung_grad=deg)
                    if delta > limits.get("max_schritt_m", math.inf):
                        issue(f, name, "Abrupt change in position")
                    if deg > limits.get("max_drehung_grad", math.inf):
                        issue(f, name, "Abrupt rotation")
                if pixel and not cut and old[2]:
                    jump = math.dist(pixel, old[2])
                    record["bildschritt_px"] = jump
                    if jump > limits.get("max_bildschritt_px", math.inf):
                        issue(f, name, "Abrupt change in image position")
            previous[name] = (pos, rot, pixel, camera.name)
            row["werte"][name] = record
        rows.append(row)
    for n, total in travel.items():
        if total < rules.get(n, {}).get("min_weg_m", 0):
            issue(last, n, "Motion below the minimum")
        if angles[n] < rules.get(n, {}).get("min_drehung_grad", 0):
            issue(last, n, "Rotation below the minimum")
    write(
        "motion.json",
        dict(
            bestanden=not findings,
            befunde=findings,
            weg_m=travel,
            drehung_grad=angles,
            metres_per_blender_unit=unit,
            bilder=rows,
        ),
    )


def mesh(name, verts, faces):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def gear(teeth, module, width, hole, name):
    # Involute flank of a 20-degree, standard full-depth external spur gear.
    pitch = teeth * module / 2
    root = pitch - 1.25 * module
    tip = pitch + module
    if teeth < 18 or not 0 < hole < root:
        raise ValueError("Use at least 18 teeth and a bore inside the root circle.")
    alpha = math.radians(20)
    base = pitch * math.cos(alpha)

    def offset(r):
        a = math.acos(min(1, base / r))
        return math.pi / (2 * teeth) + math.tan(alpha) - alpha - (math.tan(a) - a)

    flank = [max(base, root) + (tip - max(base, root)) * j / 5 for j in range(6)]
    outline = []
    for i in range(teeth):
        mid = math.tau * i / teeth
        outline.extend([(mid - math.pi / teeth, root), (mid - offset(flank[0]), root)])
        outline.extend((mid - offset(rad), rad) for rad in flank if rad > root + 1e-9)
        outline.extend((mid + offset(rad), rad) for rad in reversed(flank) if rad > root + 1e-9)
        outline.append((mid + offset(flank[0]), root))
    n = len(outline)
    verts = []
    faces = []
    for z in (-width / 2, width / 2):
        for inner in (False, True):
            verts.extend(
                ((hole if inner else r) * math.cos(a), (hole if inner else r) * math.sin(a), z)
                for a, r in outline
            )
    for i in range(n):
        j = (i + 1) % n
        faces.extend(
            [
                (i, j, 2 * n + j, 2 * n + i),
                (n + j, n + i, 3 * n + i, 3 * n + j),
                (i, n + i, n + j, j),
                (2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i),
            ]
        )
    return mesh(name, verts, faces)


def mechanism(cfg):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    report = {}
    if "getriebe" in cfg:
        p = cfg["getriebe"]
        nums = p["zaehne"]
        mod = p["modul_m"]
        width = p["breite_m"]
        if len(nums) < 2 or mod <= 0 or width <= 0:
            raise ValueError("Check gear dimensions.")
        wheels = []
        x = 0
        phase = 0
        for i, z in enumerate(nums):
            if i:
                x += mod * (nums[i - 1] + z) / 2
                phase = math.pi - (math.pi + nums[i - 1] * phase) / z
            wheel = gear(z, mod, width, p.get("bohrung_radius_m", mod), f"Gear_{i + 1}")
            wheel.location.x = x
            wheel.rotation_euler.z = phase
            if i:
                drv = wheel.driver_add("rotation_euler", 2).driver
                var = drv.variables.new()
                var.name = "winkel"
                var.type = "SINGLE_PROP"
                var.targets[0].id = wheels[0]
                var.targets[0].data_path = "rotation_euler[2]"
                drv.expression = f"{phase:.12f}+winkel*{(-1) ** i * nums[0] / z:.12f}"
            else:
                for f, angle in ((1, 0), (25, math.tau)):
                    wheel.rotation_euler.z = angle
                    wheel.keyframe_insert("rotation_euler", index=2, frame=f)
            wheels.append(wheel)
        rotations = []
        for frame in [1, 13, 25]:
            s.frame_set(frame)
            rotations.append(
                [
                    w.evaluated_get(bpy.context.evaluated_depsgraph_get()).rotation_euler.z
                    for w in wheels
                ]
            )
        report["getriebe"] = dict(
            zaehne=nums, achsen_m=[w.location.x for w in wheels], winkel_rad=rotations
        )
    if "schale" in cfg:
        p = cfg["schale"]
        radius = p["radius_m"]
        t = p["wand_m"]
        gap = p.get("oeffnung_grad", 70)
        error = p.get("konturfehler_m", .002 * radius)
        # The latitudes also define measured fracture landmarks; retain their sequence.
        n = p["segmente"] if "segmente" in p else ring_segments(radius, error, math.radians(360-gap))
        height = p.get("ringe", 12)
        if not 0 < t < radius or not 0 < gap < 360 or n < 3 or height < 2:
            raise ValueError("Check shell dimensions.")
        verts = []
        faces = []
        step = n + 1
        layer = step * (height + 1)
        for rad in (radius, radius - t):
            for j in range(height + 1):
                lat = math.radians(-76 + 152 * j / height)
                # Same jagged fracture on both wall surfaces, no coincident cap faces.
                shift = math.radians(3 * math.sin(1.73 * j))
                for i in range(n + 1):
                    lon = math.radians(gap / 2 + (360 - gap) * i / n) + shift
                    verts.append(
                        (
                            rad * math.cos(lat) * math.cos(lon),
                            rad * math.cos(lat) * math.sin(lon),
                            rad * math.sin(lat),
                        )
                    )
        for j in range(height):
            for i in range(n):
                k = j * step + i
                face = (k, k + 1, k + step + 1, k + step)
                faces.extend([face, tuple(v + layer for v in reversed(face))])
        # Close the actual shell wall around every free boundary.
        boundary = [
            *range(step),
            *[j * step + n for j in range(1, height + 1)],
            *[height * step + i for i in range(n - 1, -1, -1)],
            *[j * step for j in range(height - 1, 0, -1)],
        ]
        for a, b in zip(boundary, boundary[1:] + boundary[:1]):
            faces.append((b, a, a + layer, b + layer))
        shell = mesh("Fracture shell", verts, faces)
        shell.location = p.get("position", [0, 0, 0])
        report["schale"] = dict(radius_m=radius, wand_m=t, oeffnung_grad=gap, polygone=len(faces),
                                umfangssegmente=n, ringintervalle=height, konturvorgabe_m=error)
    if not report:
        raise ValueError("Specify getriebe or schale in the plan.")
    s.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "mechanism.blend"), compress=True)
    write("mechanism.json", report)


if mode == "himmel":
    sky()
else:
    config = plan_fields(json.loads(Path(args[0]).read_text("utf-8-sig")), "motion" if mode == "bewegung" else "mechanism")
    if mode == "bewegung":
        motion(config)
    else:
        mechanism(config)
