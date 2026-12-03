"""Construct and verify the editable meshes for formstudie.py inside background Blender."""
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


sys.path.insert(0, str(Path(__file__).resolve().parent))
from mesh_topology import preserve_deformation, ring_segments
from mesh_normals import orient_faces
from model_surface import finish_surface


def object_from_mesh(name, vertices, faces, color):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color,1)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color,1)
    shader.inputs["Roughness"].default_value = .68
    obj.data.materials.append(material)
    for face in obj.data.polygons:
        face.use_smooth = True
    return obj


def describe(obj):
    deps = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(deps)
    mesh = evaluated.to_mesh()
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.transform(evaluated.matrix_world)
        verts = list(bm.verts)
        return {"name":obj.name, "punkte":len(verts), "flaechen":len(bm.faces),
                "nicht_mannigfaltige_kanten":sum(not e.is_manifold for e in bm.edges),
                "flaechen_ohne_inhalt":sum(f.calc_area()<1e-14 for f in bm.faces),
                "abmessungen_blender_einheiten":[max(v.co[i] for v in verts)-min(v.co[i] for v in verts)
                                                 for i in range(3)]}
    finally:
        bm.free()
        evaluated.to_mesh_clear()


def spool(data):
    radius, h, bore, contour_error = map(float, data)
    bevel = min(radius*.055, h*.035)
    profile = [(bore+bevel,0),(radius-bevel,0),(radius,bevel),(radius,h*.11-bevel),
               (radius-bevel,h*.11),(.54*radius,h*.11),(.50*radius,h*.11+bevel),
               (.50*radius,h*.89-bevel),(.54*radius,h*.89),(radius-bevel,h*.89),
               (radius,h*.89+bevel),(radius,h-bevel),(radius-bevel,h),(bore+bevel,h),
               (bore,h-bevel),(bore,bevel)]
    sides = ring_segments(radius, contour_error)
    vertices = [(r*math.cos(2*math.pi*j/sides), r*math.sin(2*math.pi*j/sides), z)
                for r,z in profile for j in range(sides)]
    rings = len(profile)
    quads = [[i*sides+j, i*sides+(j+1)%sides, ((i+1)%rings)*sides+(j+1)%sides,
              ((i+1)%rings)*sides+j] for i in range(rings) for j in range(sides)]
    obj = object_from_mesh("Spule",vertices,quads,(.27,.115,.052))
    orientation = orient_faces(obj.data)
    uv = obj.data.uv_layers.new(name="Abwicklung")
    lengths = [0]
    for i in range(rings):
        lengths.append(lengths[-1]+math.dist(profile[i],profile[(i+1)%rings]))
    for poly in obj.data.polygons:
        i,j = divmod(poly.index,sides)
        s,t = lengths[i]/lengths[-1],lengths[i+1]/lengths[-1]
        for loop, coord in zip(poly.loop_indices, [(j/sides,s),((j+1)/sides,s),((j+1)/sides,t),(j/sides,t)]):
            uv.data[loop].uv = coord
    triangles = 2*rings*sides
    # Cardinal vertices preserve all three dimensions. Radial sagitta bounds the
    # distance to the ideal lathe surface and its orthographic projection.
    sagitta = 2*radius*math.sin(math.pi/(2*sides))**2
    return obj, {"bohrungsdurchmesser_m":bore*2, "umfangssegmente":sides, "orientierung":orientation,
                 "topologie":{"entscheidung":"profil_generiert", "dreiecke_nach":triangles,
                              "konturvorgabe_m":contour_error, "oberflaechen_schranke_m":sagitta,
                              "silhouetten_schranke_m":sagitta, "mass_m":0}}


def torso_band(bm, low, high):
    levels = [v.co.z for v in bm.verts]
    zmin,zmax = min(levels),max(levels)
    for f,lower in [(low,True),(high,False)]:
        z = zmin+(zmax-zmin)*f
        geom = list(bm.faces)+list(bm.edges)+list(bm.verts)
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0,0,z), plane_no=(0,0,1),
                              clear_inner=lower, clear_outer=not lower, dist=1e-7)
    pending = set(bm.faces)
    components = []
    while pending:
        stack = [pending.pop()]
        group = set(stack)
        while stack:
            face = stack.pop()
            next_faces = {other for edge in face.edges for other in edge.link_faces} & pending
            pending.difference_update(next_faces)
            group.update(next_faces)
            stack.extend(next_faces)
        components.append(group)
    if not components:
        raise ValueError("The height range contains no body faces.")
    largest = max(components,key=lambda group: sum(face.calc_area() for face in group))
    bmesh.ops.delete(bm,geom=[face for face in bm.faces if face not in largest],context="FACES")
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context="VERTS")


def garment(data):
    name, low, high, gap, thickness = data
    original = bpy.data.objects.get(name)
    if original is None or original.type != "MESH":
        raise ValueError(f"Missing body mesh: {name}")
    low,high,gap,thickness = map(float,(low,high,gap,thickness))
    meters = bpy.context.scene.unit_settings.scale_length
    evaluated = original.evaluated_get(bpy.context.evaluated_depsgraph_get())
    base = bmesh.new()
    temp_mesh = evaluated.to_mesh()
    try:
        base.from_mesh(temp_mesh)
    finally:
        evaluated.to_mesh_clear()
    base.transform(evaluated.matrix_world)
    bmesh.ops.recalc_face_normals(base,faces=list(base.faces))
    base.normal_update()
    skin = BVHTree.FromBMesh(base)
    band = base.copy()
    base.free()
    try:
        torso_band(band,low,high)
        for v in band.verts:
            _, normal, _, _ = skin.find_nearest(v.co)
            v.co += normal*(gap/meters)
        # Keep only this derived shell's geometry, not the source material assignments.
        vertices = [tuple(v.co) for v in band.verts]
        band.verts.index_update()
        faces = [[v.index for v in f.verts] for f in band.faces]
        boundary = sum(e.is_boundary for e in band.edges)
    finally:
        band.free()
    if not boundary:
        raise ValueError("The fabric section has no open hems. Check the height range.")
    cloth = object_from_mesh("Kleidungsband", vertices, faces, (.12,.24,.36))
    wall = cloth.modifiers.new("Materialstärke","SOLIDIFY")
    wall.thickness = thickness/meters
    wall.offset = 1.0
    bpy.context.view_layer.update()
    visible = cloth.evaluated_get(bpy.context.evaluated_depsgraph_get())
    shell = bmesh.new()
    mesh = visible.to_mesh()
    try:
        shell.from_mesh(mesh)
        overlaps = len(skin.overlap(BVHTree.FromBMesh(shell)))
        distances = []
        for v in shell.verts:
            p,n,_,d = skin.find_nearest(v.co)
            distances.append(math.copysign(d*meters,(v.co-p).dot(n)))
    finally:
        shell.free()
        visible.to_mesh_clear()
    clear = not overlaps and min(distances) > 0
    return cloth, {"koerper":name, "vorgabe_abstand_m":gap, "staerke_m":thickness,
                   "kleinster_signierter_punktabstand_m":min(distances),
                   "ueberlappende_flaechenpaare":overlaps, "saumkanten_vor_solidify":boundary,
                   "statische_passform":"durchdringungsfrei" if clear else "überarbeiten",
                   "finding":"The garment clears the body." if clear else "Revise the garment fit at the contact points."}


def main():
    operation, directory, *data = sys.argv[sys.argv.index("--")+1:]
    out = Path(directory)
    if operation in ("figur","requisite"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.unit_settings.system = "METRIC"
        bpy.context.scene.unit_settings.scale_length = 1
    if operation == "figur":
        with np.load(data[0], allow_pickle=False) as mesh:
            obj = object_from_mesh("Figur",mesh["vertices"].tolist(),mesh["faces"].tolist(),(.46,.31,.20))
        extra = {}
    elif operation == "requisite":
        obj,extra = spool(data)
    else:
        obj,extra = garment(data)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.context.view_layer.update()
    if "topologie" not in extra:
        extra["topologie"] = preserve_deformation(obj)
    if "orientierung" not in extra:
        extra["orientierung"] = orient_faces(obj.data)
    extra.update(finish_surface(obj))
    report = {**describe(obj), **extra, "blender":bpy.app.version_string}
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"modell.blend"),copy=True)
    (out/"modellpruefung.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")


main()
