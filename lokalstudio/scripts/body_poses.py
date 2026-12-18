"""Bind an evaluated project sculpt and measure its saved poses in project world units."""
import math

import bpy
import numpy as np
from mathutils import Quaternion, Vector
from look import studio_rig
from render_device import RenderDevice


POSES = {"Standing": 1, "Seated": 2}
SIDES = ("L", "R")


def points(mesh):
    coords = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", coords)
    return coords.reshape(-1, 3).astype(float)


def evaluated_mesh(body):
    return body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data


def joint_plan(plan):
    landmarks = {}
    for side in SIDES:
        for name in ("hip", "knee", "ankle", "toe", "shoulder", "elbow", "wrist", "hand"):
            key = f"{name}.{side}"
            value = plan["landmarks"][key]
            if len(value) != 3 or not all(math.isfinite(x) for x in value):
                raise ValueError(f"Expected a 3D world-space landmark for {key}")
            landmarks[key] = Vector(value)
    radii = {f"{name}.{side}": float(plan["joint_radii"][f"{name}.{side}"])
             for side in SIDES for name in ("hip", "knee", "shoulder")}
    if not all(math.isfinite(v) and v > 0 for v in radii.values()):
        raise ValueError("Joint radii must be positive and finite.")
    if not (math.isfinite(plan["neutral_tolerance"]) and plan["neutral_tolerance"] >= 0
            and 0 < plan["min_face_area_ratio"] < 1 and 0 <= plan["volume_tolerance"] < 1):
        raise ValueError("Check neutral_tolerance, min_face_area_ratio and volume_tolerance.")
    return landmarks, radii


def skeleton(scene, landmarks, top):
    data = bpy.data.armatures.new("Body skeleton")
    rig = bpy.data.objects.new("Body rig", data)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    def bone(name, start, end, parent=None):
        if (end - start).length < 1e-8:
            raise ValueError(f"Coincident landmarks for bone {name}")
        edit = data.edit_bones.new(name)
        edit.head, edit.tail = start, end
        if parent:
            edit.parent = data.edit_bones[parent]

    hip = (landmarks["hip.L"] + landmarks["hip.R"]) / 2
    chest = (landmarks["shoulder.L"] + landmarks["shoulder.R"]) / 2
    waist = hip.lerp(chest, .35)
    bone("Pelvis", hip, waist)
    bone("Spine", waist, chest, "Pelvis")
    bone("Head", chest, Vector((chest.x, chest.y, top)), "Spine")
    for side in SIDES:
        for names, parent, root in [(("hip", "knee", "ankle", "toe"), "Pelvis", hip),
                                    (("shoulder", "elbow", "wrist", "hand"), "Spine", chest)]:
            link = f"{names[0]} socket.{side}"
            bone(link, root, landmarks[f"{names[0]}.{side}"], parent)
            for start, end in zip(names, names[1:]):
                name = f"{start}.{side}"
                bone(name, landmarks[name], landmarks[f"{end}.{side}"], link)
                link = name
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def bind(body, rig, coords):
    bones = list(rig.data.bones)
    weights = np.empty((len(coords), len(bones)), dtype=np.float32)
    for index, bone in enumerate(bones):
        start = np.array(bone.head_local)
        span = np.array(bone.tail_local) - start
        # Inset segment ends so adjacent bones blend across their shared joint.
        fraction = np.clip(((coords - start) @ span) / (span @ span), .18, .82)
        offset = coords - start - fraction[:, None] * span
        weights[:, index] = np.einsum("ij,ij->i", offset, offset)
    np.maximum(weights, 1e-24, out=weights)
    np.divide(weights.min(axis=1, keepdims=True), weights, out=weights)
    weights **= 2.5
    weights /= weights.sum(axis=1, keepdims=True)
    # Smooth along the sculpt surface to avoid pinching over a single edge.
    edges = np.empty(len(body.data.edges) * 2, dtype=np.int32)
    body.data.edges.foreach_get("vertices", edges)
    degree = np.maximum(1, np.bincount(edges, minlength=len(coords)))[:, None]
    edges = edges.reshape(-1, 2)
    for _ in range(4):
        adjacent = np.zeros_like(weights)
        for start in range(0, len(edges), 32768):
            a, b = edges[start:start + 32768].T
            np.add.at(adjacent, a, weights[b])
            np.add.at(adjacent, b, weights[a])
        adjacent /= degree
        weights += adjacent
        weights *= .5
    weights[weights < .001] = 0
    weights /= weights.sum(axis=1, keepdims=True)
    groups = [body.vertex_groups.new(name=b.name) for b in bones]
    for i, row in enumerate(weights):
        for index in np.flatnonzero(row):
            groups[index].add([i], row[index], "REPLACE")
    body.parent = rig
    modifier = body.modifiers.new("Body articulation", "ARMATURE")
    modifier.object = rig
    modifier.use_deform_preserve_volume = True


def pose_frames(scene, rig, body, floor):
    root = rig.pose.bones["Pelvis"]
    for label, frame in POSES.items():
        scene.frame_set(frame)
        for side in SIDES:
            for joint, angle in (("hip", -85), ("knee", 85), ("shoulder", -20), ("elbow", -12)):
                bone = rig.pose.bones[f"{joint}.{side}"]
                axis = bone.bone.matrix_local.to_quaternion().inverted() @ Vector((1, 0, 0))
                bone.rotation_quaternion = Quaternion(axis, math.radians(angle if label == "Seated" else 0))
                if joint == "shoulder" and label == "Seated":
                    inward = bone.bone.matrix_local.to_quaternion().inverted() @ Vector((0, 1, 0))
                    bone.rotation_quaternion @= Quaternion(inward, math.radians(28 if side == "L" else -28))
                bone.keyframe_insert(data_path="rotation_quaternion", frame=frame, group=bone.name)
        bpy.context.view_layer.update()
        dz = floor - points(evaluated_mesh(body))[:, 2].min()
        root.location = root.bone.matrix_local.to_quaternion().inverted() @ Vector((0, 0, dz))
        root.keyframe_insert(data_path="location", frame=frame, group=root.name)
        scene.timeline_markers.new(label, frame=frame)
    scene.frame_start, scene.frame_end = POSES.values()
    scene.frame_set(POSES["Standing"])


def triangles(mesh):
    mesh.calc_loop_triangles()
    indices = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
    polygons = np.empty(len(mesh.loop_triangles), dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", indices)
    mesh.loop_triangles.foreach_get("polygon_index", polygons)
    return indices.reshape(-1, 3), polygons


def triangle_areas(vertices):
    return .5 * np.linalg.norm(np.cross(vertices[:, 1] - vertices[:, 0],
                                         vertices[:, 2] - vertices[:, 0]), axis=1)


def sector_volume(vertices, pivot):
    # Cap each oriented boundary edge to the joint pivot. Internal edge caps cancel.
    a, b, c = (vertices - pivot).transpose(1, 0, 2)
    return float(abs(np.einsum("ij,ij->", a, np.cross(b, c))) / 6)


def check_pose(rest, body, regions, rig, plan):
    mesh = evaluated_mesh(body)
    current = points(mesh)
    topology, polygons = triangles(mesh)
    rest_topology, rest_polygons = triangles(body.data)
    centers = np.empty(len(body.data.polygons) * 3, dtype=np.float32)
    body.data.polygons.foreach_get("center", centers)
    centers = centers.reshape(-1, 3)
    # A nonplanar quad can switch diagonals when bent. Measure the triangles
    # present in this pose against the same three vertices on the sculpt.
    area_floor = triangle_areas(rest[topology]) * plan["min_face_area_ratio"]
    collapsed = np.unique(polygons[triangle_areas(current[topology]) <= area_floor])
    claimed = np.zeros(len(centers), dtype=bool)
    report = {}
    for key, radius in regions.items():
        joint = rig.pose.bones[key]
        pivot = np.array(joint.bone.head_local)
        mask = np.linalg.norm(centers - pivot, axis=1) <= radius
        volume = sector_volume(rest[rest_topology[mask[rest_polygons]]], pivot)
        if volume <= radius ** 3 * 1e-8:
            raise ValueError(f"{key}: no measurable rest volume; check the landmark and radius.")
        posed_volume = sector_volume(current[topology[mask[polygons]]], np.array(joint.head))
        retained = posed_volume / volume
        claimed |= mask
        report[key] = dict(faces=int(mask.sum()), rest_volume=volume,
                           posed_volume=posed_volume, volume_ratio=retained,
                           collapsed_faces=collapsed[mask[collapsed]].tolist(),
                           volume_passed=abs(1 - retained) <= plan["volume_tolerance"])
    other = collapsed[~claimed[collapsed]].tolist()
    return dict(regions=report, other_collapsed_faces=other, passed=not other and all(
        r["volume_passed"] and not r["collapsed_faces"] for r in report.values()))


def render_views(scene, body, poses, dest):
    bounds = np.concatenate(list(poses.values()))
    low, high = bounds.min(axis=0), bounds.max(axis=0)
    center, size = Vector((low + high) / 2), np.linalg.norm(high - low)
    camera = bpy.data.cameras.new("Pose comparison")
    obj = bpy.data.objects.new(camera.name, camera)
    scene.collection.objects.link(obj)
    scene.camera = obj
    camera.type = "ORTHO"
    camera.ortho_scale = size
    camera.clip_start, camera.clip_end = size / 1000, size * 5
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = True
    scene.view_layers[0].material_override = bpy.data.materials.new("Neutral clay")
    scene.render.resolution_x = scene.render.resolution_y = 768
    scene.render.resolution_percentage = 100
    device = RenderDevice(images=2 * len(POSES))
    for view, direction in (("front", (0, -1, 0)), ("oblique", (1, -.65, .15))):
        ray = Vector(direction).normalized()
        obj.location = center + ray * size * 2
        obj.rotation_euler = (-ray).to_track_quat("-Z", "Y").to_euler()
        scene.frame_set(POSES["Standing"])
        studio_rig(scene, [body], "weich")
        for label, frame in POSES.items():
            scene.frame_set(frame)
            scene.render.filepath = str(dest / f"{label.lower()}-{view}.png")
            device.render(scene)


def body_poses(plan, dest):
    landmarks, radii = joint_plan(plan)
    original_scene = bpy.context.scene
    source = original_scene.objects.get(plan["body"])
    if not source or source.type != "MESH":
        raise ValueError("Choose a mesh body in the active project scene.")
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    graph = bpy.context.evaluated_depsgraph_get()
    source_eval = source.evaluated_get(graph)
    mesh = bpy.data.meshes.new_from_object(source_eval, preserve_all_data_layers=True, depsgraph=graph)
    rest = points(mesh) @ np.array(source_eval.matrix_world.to_3x3()).T + np.array(source_eval.matrix_world.translation)
    mesh.transform(source_eval.matrix_world)
    if source_eval.matrix_world.to_3x3().determinant() < 0:
        mesh.flip_normals()
    if not len(rest) or not len(mesh.polygons):
        raise ValueError("The evaluated body surface is empty.")
    scene = bpy.data.scenes.new("Body poses")
    scene.unit_settings.system = original_scene.unit_settings.system
    scene.unit_settings.scale_length = original_scene.unit_settings.scale_length
    bpy.context.window.scene = scene
    body = bpy.data.objects.new("Deformable body", mesh)
    scene.collection.objects.link(body)
    # Discard copied deform weights before assigning groups for this skeleton.
    for group in source.vertex_groups:
        body.vertex_groups.new(name=group.name)
    body.vertex_groups.clear()
    rig = skeleton(scene, landmarks, rest[:, 2].max())
    bind(body, rig, points(mesh))
    pose_frames(scene, rig, body, rest[:, 2].min())
    rig.show_in_front = True
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            view = area.spaces.active.region_3d
            view.view_location = Vector((rest.min(axis=0) + rest.max(axis=0)) / 2)
            view.view_distance = float(np.linalg.norm(np.ptp(rest, axis=0))) * 1.3
            view.view_rotation = Vector((-.8, 1.2, -.15)).to_track_quat("-Z", "Y")
    body_name, rig_name = body.name, rig.name
    path = str(dest / "model.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    bpy.ops.wm.open_mainfile(filepath=path)
    scene = bpy.context.scene
    body, rig = scene.objects[body_name], scene.objects[rig_name]
    poses, results = {}, {}
    for label, frame in POSES.items():
        scene.frame_set(frame)
        poses[label] = points(evaluated_mesh(body))
        results[label] = check_pose(rest, body, radii, rig, plan)
    deviation = float(np.linalg.norm(poses["Standing"] - rest, axis=1).max())
    render_views(scene, body, poses, dest)
    return dict(bestanden=deviation <= plan["neutral_tolerance"] and all(r["passed"] for r in results.values()),
                body=body_name, rig=rig_name, neutral_max_distance=deviation, poses=results,
                neutral_tolerance=plan["neutral_tolerance"], volume_tolerance=plan["volume_tolerance"],
                min_face_area_ratio=plan["min_face_area_ratio"])
