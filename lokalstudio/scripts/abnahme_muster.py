"""Erzeugt eine editierbare, bewegte Prüfszene samt Beispielgrenzen."""
import json
import math
import sys
from pathlib import Path

import bpy


def empty(name, location, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = location
    return obj


def cube(name, location, dimensions):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj


def garment(name, radius, folds, height):
    sides = 64
    rings = [(0,0),(.5,0),(1,0),(1,-.014),(.5,-.014),(0,-.014)]
    vs, faces = [], []
    for z, thickness in rings:
        for j in range(sides):
            angle = j*math.tau/sides
            r = radius + .08*(1-z) + folds*(1.2-.7*z)*math.sin(8*angle + .3*z) + thickness
            vs.append((r*math.cos(angle), r*math.sin(angle), z*height))
    for i in range(len(rings)):
        for j in range(sides):
            k = (j+1)%sides
            next_ring = (i+1)%len(rings)
            faces.append((i*sides+j,i*sides+k,next_ring*sides+k,next_ring*sides+j))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vs, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    uv = obj.data.uv_layers.new()
    for face in mesh.polygons:
        i,j = divmod(face.index,sides)
        for loop,(u,v) in zip(face.loop_indices,((j,i),(j+1,i),(j+1,i+1),(j,i+1))):
            uv.data[loop].uv = (u/sides,v/len(rings))
    return obj


def lean(obj, amplitude):
    obj.shape_key_add(name="Ruhe")
    pose = obj.shape_key_add(name="Neigung")
    for point in pose.data:
        point.co.x += amplitude*point.co.z**2
    for frame, weight in ((1,0),(12,1),(24,.45)):
        pose.value = weight
        pose.keyframe_insert("value", frame=frame)


def main():
    dst = Path(sys.argv[sys.argv.index("--")+1])
    group = bpy.data.collections.new("Prüfmuster")
    bpy.context.scene.collection.children.link(group)
    bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children[group.name]
    bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.27, depth=.96,location=(0,0,.48))
    body = bpy.context.object
    body.name = "Körper"
    inner = garment("Unterrock",.36,.016,.79)
    outer = garment("Faltenrock",.46,.031,.85)
    for obj in (body, inner, outer):
        lean(obj,.15)
    housing = []
    for name,x in (("Gehäuse links",1.6),("Gehäuse rechts",2.01)):
        obj = cube(name,(x,0,.3),(.4,.38,.48))
        bevel = obj.modifiers.new("Kantenfase","BEVEL")
        bevel.width,bevel.segments = .018,3
        housing.append(obj.name)
    mount = empty("Drehpunkt",(1.8,.22,.50))
    lid = cube("Klappe",(0,0,0),(.75,.36,.04))
    lid.parent = mount
    lid.location = (0,-.18,.06)
    pin = empty("Lagerachse",(0,0,0),mount)
    fixed = empty("Gegenlager",(1.8,.22,.50))
    hand = empty("Handgelenk",(-1,0,.68))
    palm = cube("Handfläche",(0,0,0),(.14,.12,.20))
    palm.parent = hand
    socket = empty("Handgriff",(.10,0,.04),hand)
    bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=.035,depth=.52)
    handle = bpy.context.object
    handle.name = "Messstab"
    handle.parent = hand
    handle.location = (.10,0,.19)
    grip = empty("Stabgriff",(0,0,-.15),handle)
    for frame, tilt, open_angle in ((1,0,0),(12,.7,.9),(24,-.3,.35)):
        hand.rotation_euler.y = tilt
        hand.keyframe_insert("rotation_euler",frame=frame)
        mount.rotation_euler.x = -open_angle
        mount.keyframe_insert("rotation_euler",frame=frame)
    bpy.context.scene.frame_set(1)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dst/"pruefmuster.blend"))
    data = dict(assets=[group.name],frames=[1,12,24],
        budget=dict(max_triangles=10000,min_uv_layers=1,max_invalid_uv=0),
        collisions=[dict(outside=a,obstacle=b,closed_obstacle=True,min_clearance=.002)
                    for a,b in ((inner.name,body.name),(outer.name,inner.name))],
        stacks=[dict(object=n,types=["BEVEL"],closed_oriented=True) for n in housing],
        alignments=[dict(name=name,first=a.name,second=b.name,axis=axis,distance_range=[0,.0001],max_degrees=.1)
                    for name,a,b,axis in (("Drehachse",pin,fixed,[1,0,0]),("Griff und Stabachse",socket,grip,[0,0,1]))],
        segments=[dict(name="Offene Taille und offener Saum",start=[0,0,-.1],end=[0,0,1.1],
                       objects=[inner.name,outer.name],expect_hit=False),
                  dict(name="Stoffflanke vorhanden",start=[0,0,.35],end=[.8,0,.35],
                       objects=[outer.name],expect_hit=True),
                  dict(name="Offene Paneelfuge",start=[1.805,-.3,.33],end=[1.805,.3,.33],
                       objects=housing,expect_hit=False),
                  dict(name="Paneel neben Fuge",start=[1.77,-.3,.33],end=[1.77,.3,.33],
                       objects=housing,expect_hit=True)])
    (dst/"rezept.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")


main()
