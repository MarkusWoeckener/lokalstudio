"""Run in background Blender with --python-exit-code 1 -P THIS_FILE -- PYTHON."""

import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import bpy
from mathutils import Vector

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))
from mesh_normals import orient_faces, triangulate_for_tangents, validate_shading


def test_concave_tessellation():
    mesh = bpy.data.meshes.new("Concave texture panel")
    xy = [(0, 0), (1, 0), (1, 1), (0.55, 0.4), (0, 1)]
    mesh.from_pydata([(x, y, 0) for x, y in xy], [], [tuple(range(5))])
    uv = mesh.uv_layers.new(name="Concave UV")
    for idx, vertex in enumerate(mesh.polygons[0].vertices):
        uv.data[idx].uv = xy[vertex]
    mesh.normals_split_custom_set([(0.1 * i, 0, 1) for i in range(5)])
    normals = [n.vector.copy() for n in mesh.corner_normals]
    mesh.calc_loop_triangles()
    tessellation = {tuple(tri.vertices) for tri in mesh.loop_triangles}
    assert validate_shading(mesh, "Concave UV")["tangents"] == 9
    assert len(mesh.polygons) == 1
    triangulate_for_tangents(mesh)
    assert {tuple(tri.vertices) for tri in mesh.polygons} == tessellation
    layer = mesh.uv_layers["Concave UV"]
    for loop in mesh.loops:
        i = loop.vertex_index
        assert (layer.data[loop.index].uv - Vector(xy[i])).length < 1e-6
        assert mesh.corner_normals[loop.index].vector.dot(normals[i]) > 0.99999
    assert validate_shading(mesh, layer.name)["tangents"] == 9


def test_shells():
    cube = bpy.data.objects["Cube"].data
    vertices = [v.co.copy() for v in cube.vertices]
    outer = [tuple(f.vertices)[::-1] for f in cube.polygons]
    inner = [tuple(8 + i for i in f.vertices) for f in cube.polygons]
    outer[0] = outer[0][::-1]
    mesh = bpy.data.meshes.new("Hollow solid")
    mesh.from_pydata(vertices + [p * 0.4 for p in vertices], [], outer + inner)
    mask = mesh.uv_layers.new(name="Authored")
    for i, item in enumerate(mask.data):
        item.uv = (i / 64, 0.3)
    def corner_uvs():
        return {(face.index, mesh.loops[i].vertex_index): tuple(mask.data[i].uv)
                for face in mesh.polygons for i in face.loop_indices}
    original_uvs = corner_uvs()
    report = orient_faces(mesh)
    assert report["corrected_faces"] == 11, report
    assert [s["cavity"] for s in report["shells"]] == [False, True], report
    assert original_uvs == corner_uvs()
    assert all(f.normal.dot(f.center) * (1 if f.index < 6 else -1) > 0 for f in mesh.polygons)
    assert orient_faces(mesh)["corrected_faces"] == 0

    sheet = bpy.data.meshes.new("Sheet")
    sheet.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [],
                      [(0, 2, 1), (0, 2, 3)])
    for f in sheet.polygons:
        f.use_smooth = True
    sheet.normals_split_custom_set([(0.2, 0.1, 0.97468)] * 6)
    sheet.edges[0].use_edge_sharp = True
    old = [[sheet.corner_normals[i].vector.copy() for i in f.loop_indices] for f in sheet.polygons]
    ambiguous = orient_faces(sheet)
    assert ambiguous["corrected_faces"] == 0 and ambiguous["shells"][0]["ambiguous"]
    front = orient_faces(sheet, front=(0, 0, 1))
    assert front["corrected_faces"] == 1 and all(f.normal.z > 0.999 for f in sheet.polygons)
    assert sheet.has_custom_normals and sheet.edges[0].use_edge_sharp and all(f.use_smooth for f in sheet.polygons)
    assert all(sheet.corner_normals[i].vector.dot(old[f.index][0]) > 0.9999
               for f in sheet.polygons for i in f.loop_indices)
    assert validate_shading(sheet)["repaired_normals"] == 0


def test_roundtrip(folder, python):
    bpy.ops.wm.read_factory_settings(use_empty=False)
    ob = bpy.data.objects["Cube"]
    ob.name = "Bevel"
    ob.scale = (-1.25, 0.85, 1.5)
    bevel = ob.modifiers.new("Round edges", "BEVEL")
    bevel.width = 0.12
    bevel.segments = 3
    for face in ob.data.polygons:
        face.use_smooth = True
    # Directly inspect a mirrored UV island to exercise tangent handedness.
    uv = ob.data.uv_layers.active
    for i in ob.data.polygons[0].loop_indices:
        uv.data[i].uv.x *= -1
    assert validate_shading(ob.data, uv.name)["tangents"] == len(ob.data.loops)
    assert {x.bitangent_sign for x in ob.data.loops} == {-1, 1}
    mat = bpy.data.materials.new("Normal mapped")
    mat.use_nodes = True
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    image = bpy.data.images.new("Flat normal", 4, 4)
    image.colorspace_settings.name = "Non-Color"
    image.pixels[:] = [0.5, 0.5, 1, 1] * 16
    image.pack()
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    normal = mat.node_tree.nodes.new("ShaderNodeNormalMap")
    shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    mat.node_tree.links.new(tex.outputs["Color"], normal.inputs["Color"])
    mat.node_tree.links.new(normal.outputs[0], shader.inputs["Normal"])
    names = ["Bevel", "BevelPanel", "BevelMorphPanel"]
    xy = [(0, 0), (1, 0), (1, 1), (0.55, 0.4), (0, 1)]
    for n, name in enumerate(names[1:], 1):
        panel_mesh = bpy.data.meshes.new(name)
        panel_mesh.from_pydata([(x, y, 0) for x, y in xy], [], [tuple(range(5))])
        panel = bpy.data.objects.new(name, panel_mesh)
        bpy.context.scene.collection.objects.link(panel)
        panel.location.x = n * 4
        layer = panel_mesh.uv_layers.new(name="UVMap")
        for loop in panel_mesh.loops:
            layer.data[loop.index].uv = xy[loop.vertex_index]
        panel_mesh.materials.append(mat)
        if n == 2:
            panel.shape_key_add(name="Basis")
            key = panel.shape_key_add(name="Bend")
            key.data[3].co.z += 0.25
            key.value = 0
            posed_normal = Vector(key.normals_polygon_get()[:3])
    source = folder / "source.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(source))
    env = {**os.environ, "LOKALSTUDIO_BLENDER": bpy.app.binary_path}
    def cli(script, args):
        return subprocess.run([python, str(SCRIPTS / script), *map(str, args)], env=env).returncode
    assert cli("studio.py", ["asset", source, folder / "export", "--prefix", "Bevel", "--glb"]) == 0
    glb = folder / "export/model.glb"
    data = bytearray(glb.read_bytes())
    size = struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20:20 + size])
    meshes = {n["name"]: gltf["meshes"][n["mesh"]] for n in gltf["nodes"] if "mesh" in n}
    assert all("TANGENT" in meshes[name]["primitives"][0]["attributes"] for name in names[:2])
    panel_primitive = meshes["BevelMorphPanel"]["primitives"][0]
    assert "TANGENT" not in panel_primitive["attributes"]
    assert "POSITION" in panel_primitive["targets"][0]
    # For a shape-keyed N-gon the GLB must retain the modeled polygon normal
    # at the bent pose. Triangulating the cage changes this morph attribute.
    access = gltf["accessors"][panel_primitive["targets"][0]["NORMAL"]]
    view = gltf["bufferViews"][access["bufferView"]]
    start = 28 + size + view.get("byteOffset", 0) + access.get("byteOffset", 0)
    expected = Vector((posed_normal.x, posed_normal.z - 1, -posed_normal.y))
    for i in range(access["count"]):
        delta = Vector(struct.unpack_from("<3f", data, start + i * view.get("byteStride", 12)))
        assert (delta - expected).length < 0.001, (delta, expected)
    primitive = meshes["Bevel"]["primitives"][0]
    def accessor_offset(name):
        accessor = gltf["accessors"][primitive["attributes"][name]]
        view = gltf["bufferViews"][accessor["bufferView"]]
        return 28 + size + view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    tan_access = gltf["accessors"][primitive["attributes"]["TANGENT"]]
    tan_start = accessor_offset("TANGENT")
    stride = gltf["bufferViews"][tan_access["bufferView"]].get("byteStride", 16)
    signs = {struct.unpack_from("<4f", data, tan_start + i * stride)[3]
             for i in range(tan_access["count"])}
    assert signs == {-1, 1}, signs
    node = next(n for n in gltf["nodes"] if n.get("name") == "Bevel")
    scale = Vector(node["scale"])
    assert scale.x * scale.y * scale.z < 0
    def compare(file, name, code):
        dest = folder / name
        objects = [part for name in names for part in ("--objekt", name)]
        actual = cli("model_builder.py", ["rueckimport", source, file, dest, *objects])
        report = json.loads((dest / "findings.json").read_text(encoding="utf8"))
        assert actual == code, report
        return report["pruefung"][0]
    good = compare(glb, "good", 0)
    # Alter only a NORMAL accessor in the actual GLB, retaining topology, UVs and material.
    offset = accessor_offset("NORMAL")
    n = Vector(struct.unpack_from("<3f", data, offset))
    struct.pack_into("<3f", data, offset, *n.orthogonal().normalized())
    bad = folder / "wrong-normal.glb"
    bad.write_bytes(data)
    failed = compare(bad, "bad", 2)
    assert max(good["max_ecknormalen_winkel_grad"]) <= 1
    assert min(failed["max_ecknormalen_winkel_grad"]) > 45, failed
    print("GLB corner angles (degrees)", good["max_ecknormalen_winkel_grad"],
          "corrupted", failed["max_ecknormalen_winkel_grad"])

    # Blender's exporter calculates one default tangent frame for the selection.
    # A material using a second, rotated UV channel must derive its frame there.
    panel = bpy.data.objects["BevelPanel"]
    panel_mat = mat.copy()
    panel.data.materials[0] = panel_mat
    uv1 = panel.data.uv_layers.new(name="Rotated normal UV")
    uv0 = panel.data.uv_layers[0]
    for i in range(len(panel.data.loops)):
        x, y = uv0.data[i].uv
        uv1.data[i].uv = (1 - y, x)
    uv0.active_render = True
    panel.data.uv_layers.active = uv0
    tex = next(n for n in panel_mat.node_tree.nodes if n.type == "TEX_IMAGE")
    normal = next(n for n in panel_mat.node_tree.nodes if n.type == "NORMAL_MAP")
    uv_node = panel_mat.node_tree.nodes.new("ShaderNodeUVMap")
    uv_node.uv_map = normal.uv_map = uv1.name
    panel_mat.node_tree.links.new(uv_node.outputs["UV"], tex.inputs["Vector"])
    second = folder / "two-uv.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(second))
    dest = folder / "two-uv-export"
    assert cli("studio.py", ["asset", second, dest, "--prefix", "Bevel", "--glb"]) == 0
    result = (dest / "model.glb").read_bytes()
    gltf = json.loads(result[20:20 + struct.unpack_from("<I", result, 12)[0]])
    meshes = {n["name"]: gltf["meshes"][n["mesh"]] for n in gltf["nodes"] if "mesh" in n}
    primitive = meshes[panel.name]["primitives"][0]
    assert gltf["materials"][primitive["material"]]["normalTexture"]["texCoord"] == 1
    assert "TEXCOORD_1" in primitive["attributes"]
    assert all("TANGENT" not in p["attributes"] for m in meshes.values() for p in m["primitives"])
    report = json.loads((dest / "model.json").read_text(encoding="utf8"))
    assert panel.name in report["tangent_export"]["reasons"]
    print("Verified rotated normalTexture.texCoord = 1, runtime tangents in mixed GLB.")


if __name__ == "__main__":
    test_concave_tessellation()
    test_shells()
    with tempfile.TemporaryDirectory() as directory:
        test_roundtrip(Path(directory), sys.argv[sys.argv.index("--") + 1])
