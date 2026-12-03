"""Choose economical modeling meshes and measure candidates in world-space metres."""
import math

import bmesh
import bpy
from mathutils import Vector, kdtree
from mathutils.bvhtree import BVHTree


def ring_segments(radius, error, arc=math.tau):
    """Bound the sagitta of each circular chord. Keep cardinal axes on full rings."""
    if not all(math.isfinite(x) and x > 0 for x in (radius, error, arc)):
        raise ValueError("Radius, contour error and arc must be finite and positive.")
    # 1 - cos(t) = 2 sin(t/2)^2; this remains accurate for small error/radius.
    angle = 4 * math.asin(math.sqrt(min(1, error / radius) / 2))
    count = max(3, math.ceil(arc / angle))
    if arc == math.tau:
        count = (count + 3) // 4 * 4
    if count > 65536:
        raise ValueError("The requested contour tolerance requires more than 65536 segments.")
    return count


def _world_mesh(obj, mesh):
    scale = bpy.context.scene.unit_settings.scale_length if bpy.context.scene.unit_settings.system != "NONE" else 1
    vertices = [(obj.matrix_world @ v.co) * scale for v in mesh.vertices]
    mesh.calc_loop_triangles()
    faces = [tuple(t.vertices) for t in mesh.loop_triangles]
    bounds = [(min(v[i] for v in vertices), max(v[i] for v in vertices)) for i in range(3)]
    return vertices, faces, bounds


def _features(mesh):
    """Protect topology and the exact marked/geometric boundaries of an editable mesh."""
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.normal_update()
        pending = set(bm.verts)
        components = 0
        while pending:
            queue = [pending.pop()]
            components += 1
            while queue:
                v = queue.pop()
                adjacent = {e.other_vert(v) for e in v.link_edges} & pending
                pending.difference_update(adjacent)
                queue.extend(adjacent)
        protected = set()
        weights = [(name, bm.edges.layers.float.get(name)) for name in ("bevel_weight_edge", "crease_edge")]
        for edge in bm.edges:
            labels = []
            if edge.is_boundary:
                labels.append("open")
            if not edge.smooth:
                labels.append("sharp")
            if edge.seam:
                labels.append("seam")
            labels.extend((name, edge[layer]) for name,layer in weights if layer and edge[layer] != 0)
            if edge.is_manifold:
                a, b = edge.link_loops
                if a.face.smooth != b.face.smooth:
                    labels.append("flat_smooth_boundary")
                if a.face.material_index != b.face.material_index:
                    labels.append(("materials", *sorted((a.face.material_index, b.face.material_index))))
                if a.face.normal.dot(b.face.normal) < math.cos(math.radians(30)):
                    labels.append("corner")
                for key, layer in bm.loops.layers.uv.items():
                    uv_a = {loop.vert.index: tuple(loop[layer].uv) for loop in (a, a.link_loop_next)}
                    uv_b = {loop.vert.index: tuple(loop[layer].uv) for loop in (b, b.link_loop_next)}
                    if uv_a != uv_b:
                        labels.append(("uv", key))
            if labels:
                protected.add((tuple(sorted(tuple(v.co) for v in edge.verts)), tuple(labels)))
        return (components, len(bm.verts)-len(bm.edges)+len(bm.faces),
                sum(not e.is_manifold and not e.is_boundary for e in bm.edges),
                sum(f.calc_area() <= 1e-15 for f in bm.faces)), protected
    finally:
        bm.free()


def _preserved(original, candidate, epsilon):
    """A retained straight feature may span several old collinear edges."""
    missing = original - candidate
    if not missing:
        return True
    if not candidate:
        return False
    segments = [(Vector(a), Vector(b), label) for (a,b), label in candidate]
    tree = kdtree.KDTree(len(segments))
    radius = 0
    for i, (a,b,_) in enumerate(segments):
        tree.insert((a+b)*.5, i)
        radius = max(radius, (b-a).length*.5)
    tree.balance()
    for (p,q), label in missing:
        a, b = Vector(p), Vector(q)
        for _, index, _ in tree.find_range((a+b)*.5, radius + epsilon):
            x, y, marks = segments[index]
            edge = y-x
            length = edge.length
            if marks != label or length <= epsilon:
                continue
            axis = edge/length
            if all(-epsilon <= (point-x).dot(axis) <= length+epsilon and
                   (point-x).cross(axis).length <= epsilon for point in (a,b)):
                break
        else:
            return False
    return True


def _surface_error(source, target):
    v, triangles, _ = source
    tree = BVHTree.FromPolygons(target[0], target[1], all_triangles=True)
    distance = max(tree.find_nearest(p)[3] for p in v)
    for face in triangles:
        a, b, c = (v[i] for i in face)
        for sample in ((a+b+c)/3, (a+b)/2, (a+c)/2, (b+c)/2):
            distance = max(distance, tree.find_nearest(sample)[3])
    return distance


def _outline(mesh, x, y, lines):
    """Intersect the filled orthographic projection with parallel scan lines, including holes."""
    from bisect import bisect_left, bisect_right
    vertices, triangles, _ = mesh
    rows = [[] for _ in lines]
    for tri in triangles:
        pts = [(vertices[i][x], vertices[i][y]) for i in tri]
        start = bisect_right(lines, min(p[1] for p in pts))
        end = bisect_left(lines, max(p[1] for p in pts))
        for row in range(start, end):
            level = lines[row]
            crossings = [a+(b-a)*(level-c)/(d-c) for (a,c),(b,d) in zip(pts, pts[1:]+pts[:1])
                         if min(c,d) <= level < max(c,d)]
            if crossings:
                rows[row].append((min(crossings), max(crossings)))
    outlines = []
    for row in rows:
        merged = []
        for a, b in sorted(row):
            if merged and a <= merged[-1] + 1e-10:
                merged[-1] = max(merged[-1], b)
            else:
                merged.extend((a, b))
        outlines.append(merged)
    return outlines


def _silhouette_error(source, target):
    deviation = 0.0
    for x, y in ((0,1),(1,0),(0,2),(2,0),(1,2),(2,1)):
        low = min(source[2][y][0], target[2][y][0])
        high = max(source[2][y][1], target[2][y][1])
        if high == low:
            continue
        lines = [low + (high-low)*(i+.5)/64 for i in range(64)]
        for a, b in zip(_outline(source,x,y,lines), _outline(target,x,y,lines)):
            if len(a) != len(b):
                return None  # An outline interval or opening disappeared on this section.
            deviation = max(deviation, max((abs(p-q) for p,q in zip(a,b)), default=0.0))
    return deviation


def _assess(obj, candidate, reference, features, limits):
    if not len(candidate.vertices):
        return dict(dreiecke=0, entscheidung="schutzmerkmal_verloren")
    mesh = _world_mesh(obj, candidate)
    triangles = len(mesh[1])
    result = {"dreiecke": triangles}
    if not triangles or triangles >= len(reference[1]):
        return dict(result, entscheidung="keine_reduktion")
    if any(t.area == 0 for t in candidate.loop_triangles):
        return dict(result, entscheidung="dreieck_ohne_flaeche")
    topology, protected = _features(candidate)
    epsilon = max(max(v.co[i] for v in obj.data.vertices)-min(v.co[i] for v in obj.data.vertices)
                  for i in range(3)) * 1e-7
    if topology != features[0] or not _preserved(features[1], protected, epsilon):
        return dict(result, entscheidung="schutzmerkmal_verloren")
    result["mass_m"] = max(abs((b-a)-(d-c)) for (a,b),(c,d) in zip(reference[2], mesh[2]))
    result["oberflaeche_m"] = max(_surface_error(reference, mesh), _surface_error(mesh, reference))
    result["silhouette_m"] = _silhouette_error(reference, mesh)
    passed = all(result[k] is not None and result[k] <= limit for k, limit in limits.items())
    return dict(result, entscheidung="geeignet" if passed else "toleranz_ueberschritten")


def optimize_static(obj, tolerances=None):
    """Test a planar dissolve and, for dense bodies, successive collapse ratios on copies."""
    if obj.vertex_groups or obj.data.shape_keys or obj.modifiers:
        return preserve_deformation(obj)
    source = _world_mesh(obj, obj.data)
    default = max(b-a for a,b in source[2]) * .001
    limits = dict.fromkeys(("mass_m","oberflaeche_m","silhouette_m"), default)
    for key, value in (tolerances or {}).items():
        if key not in limits or not math.isfinite(value) or value < 0:
            raise ValueError("Expected nonnegative metre tolerances: mass_m, oberflaeche_m, silhouette_m.")
        limits[key] = value
    count = len(source[1])
    report = dict(dreiecke_vor=count, dreiecke_nach=count, entscheidung="original", toleranzen=limits,
                  kandidaten=[], mass_m=0.0, oberflaeche_m=0.0, silhouette_m=0.0)
    reference_features = _features(obj.data)
    methods = [("DISSOLVE", 1.0)]
    if count >= 96:
        methods += [("COLLAPSE", r) for r in (.5, .8)]
    old = obj.data
    best = None
    temporary = bpy.data.objects.new("Topology candidate", old)
    bpy.context.scene.collection.objects.link(temporary)
    try:
        for mode, ratio in methods:
            mod = temporary.modifiers.new("Candidate", "DECIMATE")
            mod.decimate_type = mode
            if mode == "DISSOLVE":
                mod.angle_limit = math.radians(.05)
                mod.use_dissolve_boundaries = True
                mod.delimit = {"NORMAL","MATERIAL","SEAM","SHARP","UV"}
            else:
                mod.ratio = ratio
            bpy.context.view_layer.update()
            graph = bpy.context.evaluated_depsgraph_get()
            mesh = bpy.data.meshes.new_from_object(temporary.evaluated_get(graph),
                                                  preserve_all_data_layers=True, depsgraph=graph)
            temporary.modifiers.remove(mod)
            try:
                check = _assess(obj, mesh, source, reference_features, limits)
                report["kandidaten"].append(dict(verfahren=mode, anteil=ratio, **check))
                if check["entscheidung"] == "geeignet" and check["dreiecke"] < report["dreiecke_nach"]:
                    if best is not None:
                        bpy.data.meshes.remove(best)
                    best, mesh = mesh, None
                    report.update(dreiecke_nach=check["dreiecke"], entscheidung="optimiert",
                                  verfahren=mode, anteil=ratio, **{k:check[k] for k in limits})
            finally:
                if mesh is not None:
                    bpy.data.meshes.remove(mesh)
        if best is not None:
            obj.data = best
            best = None
    finally:
        bpy.data.objects.remove(temporary, do_unlink=True)
        if old.users == 0:
            bpy.data.meshes.remove(old)
        if best is not None:
            bpy.data.meshes.remove(best)
    return report


def preserve_deformation(obj, frames=None):
    """Preserve vertex order, loops, modifiers, weights and keys; measure evaluated poses."""
    scene = bpy.context.scene
    original, subframe = scene.frame_current, scene.frame_subframe
    if frames is None:
        frames = [original]
        owners = [obj, obj.data.shape_keys]
        owners.extend(mod.object for mod in obj.modifiers if mod.type == "ARMATURE")
        for owner in owners:
            animation = owner.animation_data if owner is not None else None
            if animation and animation.action:
                start, end = animation.action.frame_range
                frames.extend((round(start), round((start+end)/2), round(end)))
    if not isinstance(frames,(tuple,list)) or not frames or any(type(f) is not int for f in frames):
        raise ValueError("Specify one or more integer frame numbers for pruefframes.")
    poses = []
    try:
        for frame in dict.fromkeys(frames):
            scene.frame_set(frame)
            evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
            mesh = evaluated.to_mesh()
            try:
                vertices, faces, bounds = _world_mesh(evaluated, mesh)
                if not faces or not all(math.isfinite(c) for p in vertices for c in p):
                    raise ValueError(f"Invalid deformed surface at frame {frame}.")
                if any((vertices[b]-vertices[a]).cross(vertices[c]-vertices[a]).length_squared == 0
                       for a,b,c in faces):
                    raise ValueError(f"Collapsed deformed triangle at frame {frame}.")
                poses.append(dict(frame=frame, dreiecke=len(faces), grenzen_m=bounds))
            finally:
                evaluated.to_mesh_clear()
    finally:
        scene.frame_set(original, subframe=subframe)
    obj.data.calc_loop_triangles()
    count = len(obj.data.loop_triangles)
    return dict(dreiecke_vor=count, dreiecke_nach=count, entscheidung="schleifen_erhalten", posen=poses,
                gewichtsgruppen=len(obj.vertex_groups), formschluessel=(
                    len(obj.data.shape_keys.key_blocks) if obj.data.shape_keys else 0))
