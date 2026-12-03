"""Exercise UV selection, atlas measurements and texture placement in the actual GLB."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy
from mathutils import Vector, geometry

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lokalstudio/scripts"))
from uv_atlas import build_atlas, measure_layout


def curved_model():
    bpy.ops.mesh.primitive_cylinder_add(vertices=48)
    obj = bpy.context.object
    mesh = obj.data
    source_name = mesh.uv_layers.active.name
    mesh.uv_layers.active = mesh.uv_layers.new(name="Unused editor mapping", do_init=False)
    mesh.uv_layers[source_name].active_render = True
    for edge in mesh.edges:
        edge.use_seam = False
    report = build_atlas(obj, 256, pixels_per_meter=16)
    minimum = next(c for c in report["candidates"] if c["method"] == "minimum_stretch")
    assert minimum["seam_uv"] == source_name and minimum["seam_edges"] == 97, minimum
    assert not any(e.use_seam for e in mesh.edges)
    assert report["selected"] in {"minimum_stretch", "smart_project"}, report
    winner = next(c for c in report["candidates"] if c["method"] == report["selected"])
    assert winner["minimum_gap_px"] >= report["required_gap_px"] - 0.02, report
    assert abs(winner["pixels_per_meter"] - 16) < 0.02, report
    assert winner["occupied_fraction"] > 0 and len(report["candidates"]) == 2
    print("Curved model:", json.dumps(report))


def reject_overlap():
    mesh = bpy.data.meshes.new("overlap")
    mesh.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0), (2, 0, 0), (3, 0, 0), (2, 1, 0)],
                     [], [(0, 1, 2), (3, 4, 5)])
    obj = bpy.data.objects.new("overlap", mesh)
    bpy.context.collection.objects.link(obj)
    layer = mesh.uv_layers.new()
    for corner, uv in zip(layer.uv, [(0, 0), (.5, 0), (0, .5)] * 2):
        corner.vector = uv
    measured = measure_layout(obj, layer, 128)
    assert measured["overlap_pairs"] == 1, measured
    layer.uv[0].vector = (-0.25, 0)
    assert "outside" in measure_layout(obj, layer, 128)["invalid"]
    layer.uv[0].vector = layer.uv[1].vector
    assert "collapsed" in measure_layout(obj, layer, 128)["invalid"]


def baked_glb():
    bpy.ops.mesh.primitive_cube_add()
    obj = bpy.context.object
    source = obj.data.uv_layers.active
    source.name = "Inscription UV"
    for loop, corner in zip(obj.data.loops, source.uv):
        v = obj.data.vertices[loop.vertex_index].co
        corner.vector = ((v.x + 1) / 2, (v.y + 1) / 2)
    # Blender's render UV may differ from the editor's active layer.
    ignored = obj.data.uv_layers.new(name="Editor UV", do_init=False)
    obj.data.uv_layers.active = ignored
    source.active_render = True
    bevel = obj.modifiers.new("rim", "BEVEL")
    bevel.width, bevel.segments = 0.12, 2
    mat = bpy.data.materials.new("Paint")
    mat.use_nodes = True
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    group = bpy.data.node_groups.new("Paint sampling", "ShaderNodeTree")
    group.interface.new_socket(name="Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    group_out = group.nodes.new("NodeGroupOutput")
    tex = group.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.new("Inscription", 4, 4)
    tex.image.pixels[:] = [v for y in range(4) for x in range(4)
                           for v in ((1, 0, 0, 1) if x < 2 else (0, 0, 1, 1))]
    tex.interpolation = "Closest"
    shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    group.links.new(tex.outputs["Color"], group_out.inputs["Color"])
    instance = mat.node_tree.nodes.new("ShaderNodeGroup")
    instance.node_tree = group
    mat.node_tree.links.new(instance.outputs["Color"], shader.inputs["Base Color"])
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        folder = root / "export"
        tex.image.pack()
        source_file = root / "textured.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(source_file))
        script = Path(__file__).resolve().parents[1] / "lokalstudio/scripts/bake_asset.py"
        subprocess.run(["python", str(script), str(source_file), obj.name, str(folder), "--size", "128"],
                       env=dict(os.environ, LOKALSTUDIO_BLENDER=bpy.app.binary_path), check=True)
        report = json.loads((folder / "asset.json").read_text())
        assert report["triangles"] > 12 and report["uv_atlas"]["selected"]
        glb = (folder / "modell.glb").read_bytes()
        json_size = int.from_bytes(glb[12:16], "little")
        descriptor = json.loads(glb[20:20 + json_size])
        assert all("TANGENT" in primitive["attributes"] for model in descriptor["meshes"]
                   for primitive in model["primitives"])
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(folder / "modell.glb"))
        result = next(o for o in bpy.context.scene.objects if o.type == "MESH")
        mesh = result.data
        assert len(mesh.uv_layers) == 1
        tree = mesh.materials[0].node_tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        image = shader.inputs["Base Color"].links[0].from_node.image
        mesh.calc_loop_triangles()
        for x, channel in [(-0.5, 0), (0.5, 2)]:
            for tri in mesh.loop_triangles:
                coords = [mesh.vertices[i].co for i in tri.vertices]
                if min(v.z for v in coords) < .999:
                    continue
                point = Vector((x, .15, 1))
                if not geometry.intersect_point_tri_2d(point.xy, *(v.xy for v in coords)):
                    continue
                uvs = [mesh.uv_layers.active.uv[i].vector.to_3d() for i in tri.loops]
                uv = geometry.barycentric_transform(point, *coords, *uvs)
                ix, iy = int(uv.x * image.size[0]), int(uv.y * image.size[1])
                offset = 4 * (iy * image.size[0] + ix)
                rgb = image.pixels[offset:offset + 3]
                assert rgb[channel] > .85 and rgb[2-channel] < .15, (x, rgb)
                print("GLB texture at", x, tuple(rgb))
                break
            else:
                raise AssertionError("Missing top surface at test point")
        print("Beveled model:", json.dumps(report["uv_atlas"]))


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    curved_model()
    reject_overlap()
    baked_glb()
