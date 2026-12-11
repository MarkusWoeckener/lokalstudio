"""Import and verify a project GLB in a fresh Godot 4 project without a display."""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess

from studio import program

HERE = Path(__file__).resolve().parent


def read_glb(path):
    data = path.read_bytes()
    magic, version, _ = struct.unpack_from("<4sII", data)
    if magic != b"glTF" or version != 2:
        raise ValueError("Choose a binary glTF 2.0 file (.glb).")
    length, kind = struct.unpack_from("<I4s", data, 12)
    if kind != b"JSON":
        raise ValueError("The GLB has no JSON chunk.")
    return json.loads(data[20:20 + length])


def node_matrix(node):
    if "matrix" in node:
        m = node["matrix"]
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    sx, sy, sz = node.get("scale", [1, 1, 1])
    tx, ty, tz = node.get("translation", [0, 0, 0])
    rot = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
           [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
           [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [[rot[r][0] * sx, rot[r][1] * sy, rot[r][2] * sz, (tx, ty, tz)[r]] for r in range(3)] + [[0, 0, 0, 1]]


def multiply(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def expected(gltf):
    """Mesh instances, triangles, materials and world bounds as the GLB itself declares them."""
    nodes, meshes, accessors = gltf.get("nodes", []), gltf.get("meshes", []), gltf.get("accessors", [])
    materials = gltf.get("materials", [])
    scene = gltf.get("scenes", [{}])[gltf.get("scene", 0)] if gltf.get("scenes") else {"nodes": []}
    found = dict(meshes=0, triangles=0, materials={}, lo=[math.inf] * 3, hi=[-math.inf] * 3)

    def visit(index, parent):
        node = nodes[index]
        world = multiply(parent, node_matrix(node))
        if "mesh" in node:
            found["meshes"] += 1
            for primitive in meshes[node["mesh"]]["primitives"]:
                if primitive.get("mode", 4) != 4:
                    continue
                position = accessors[primitive["attributes"]["POSITION"]]
                count = accessors[primitive["indices"]]["count"] if "indices" in primitive else position["count"]
                found["triangles"] += count // 3
                if "material" in primitive:
                    material = materials[primitive["material"]]
                    textured = "baseColorTexture" in material.get("pbrMetallicRoughness", {})
                    found["materials"][material.get("name", "")] = textured
                lo, hi = position["min"], position["max"]
                for corner in range(8):
                    p = [(hi if corner >> axis & 1 else lo)[axis] for axis in range(3)] + [1]
                    q = [sum(world[r][k] * p[k] for k in range(4)) for r in range(3)]
                    found["lo"] = [min(a, b) for a, b in zip(found["lo"], q)]
                    found["hi"] = [max(a, b) for a, b in zip(found["hi"], q)]
        for child in node.get("children", []):
            visit(child, world)

    identity = [[float(r == c) for c in range(4)] for r in range(4)]
    for root in scene.get("nodes", []):
        visit(root, identity)
    return found


def camera_transform(lo, hi):
    """Godot Transform3D text for a camera that looks at the model from the front right."""
    centre = [(a + b) / 2 for a, b in zip(lo, hi)]
    radius = max(1e-3, math.dist(lo, hi) / 2)
    eye = [centre[0] + radius * 1.6, centre[1] + radius * 1.0, centre[2] + radius * 2.2]
    z = [e - c for e, c in zip(eye, centre)]
    length = math.hypot(*z)
    z = [v / length for v in z]
    x = [z[2], 0.0, -z[0]]
    length = math.hypot(*x)
    x = [v / length for v in x]
    y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]]
    rows = [(x[r], y[r], z[r]) for r in range(3)]
    values = [v for row in rows for v in row] + eye
    return "Transform3D(" + ", ".join(f"{v:.6g}" for v in values) + ")", radius


def write_project(project, model, lo, hi):
    project.mkdir(parents=True, exist_ok=False)
    shutil.copy2(model, project / "model.glb")
    shutil.copy2(HERE / "engine-godot/studio_verify.gd", project / "studio_verify.gd")
    (project / "project.godot").write_text(
        "config_version=5\n\n[application]\n\n"
        f'config/name="{model.stem}"\nrun/main_scene="res://main.tscn"\n', encoding="utf-8")
    camera, radius = camera_transform(lo, hi)
    (project / "main.tscn").write_text(f"""[gd_scene load_steps=2 format=3]

[ext_resource type="PackedScene" path="res://model.glb" id="1"]

[node name="Main" type="Node3D"]

[node name="Model" parent="." instance=ExtResource("1")]

[node name="Sun" type="DirectionalLight3D" parent="."]
transform = Transform3D(0.866025, -0.25, 0.433013, 0, 0.866025, 0.5, -0.5, -0.433013, 0.75, 0, 0, 0)
shadow_enabled = true

[node name="Camera" type="Camera3D" parent="."]
transform = {camera}
far = {max(100.0, radius * 20):.6g}
current = true
""", encoding="utf-8")


def compare(found, result, size, tolerance):
    problems = []
    if result.get("error"):
        return [result["error"]]
    if len(result["meshes"]) != found["meshes"]:
        problems.append(f"Godot shows {len(result['meshes'])} mesh instances, the GLB declares {found['meshes']}.")
    if result["triangles"] != found["triangles"]:
        problems.append(f"Godot shows {result['triangles']} triangles, the GLB declares {found['triangles']}.")
    for name, textured in found["materials"].items():
        if name not in result["materials"]:
            problems.append(f"Material missing in Godot: {name or '(unnamed)'}")
        elif textured and not result["materials"][name]:
            problems.append(f"Material lost its base color texture in Godot: {name}")
    for axis, a, b in zip("XYZXYZ", found["lo"] + found["hi"], result["bounds_min"] + result["bounds_max"]):
        if abs(a - b) > tolerance:
            problems.append(f"Bounds differ on {axis} by {abs(a - b):.4f} m.")
            break
    if size:
        extent = [b - a for a, b in zip(result["bounds_min"], result["bounds_max"])]
        for axis, want, got in zip("XYZ", size, extent):
            if abs(want - got) > tolerance:
                problems.append(f"Size along {axis} is {got:.4f} m in Godot, expected {want:.4f} m.")
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path, help="GLB with embedded textures")
    parser.add_argument("project", type=Path, help="new local Godot project directory")
    parser.add_argument("--size", type=float, nargs=3, metavar=("X", "Y", "Z"),
                        help="expected overall size in metres along glTF X, Y (up) and Z")
    parser.add_argument("--tolerance", type=float, default=0.001, help="allowed difference in metres")
    args = parser.parse_args()
    model = args.model.resolve(strict=True)
    if model.suffix.lower() != ".glb":
        parser.error("Export a self-contained .glb with embedded textures.")
    found = expected(read_glb(model))
    if not found["meshes"]:
        parser.error("The GLB contains no mesh in its default scene.")
    godot = program("godot", [])
    project = args.project.resolve()
    write_project(project, model, found["lo"], found["hi"])
    log = project / "studio-godot.log"
    report = project / "studio-result.json"
    print(f"Godot import: {project}\nLog: {log}", flush=True)
    flags = dict(creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), env={**os.environ})
    with log.open("w", encoding="utf-8") as stream:
        for command in ([godot, "--headless", "--path", str(project), "--import"],
                        [godot, "--headless", "--path", str(project), "--script", "res://studio_verify.gd",
                         "--", str(report)]):
            stream.write("$ " + " ".join(command) + "\n")
            stream.flush()
            process = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, **flags)
            if process.returncode:
                break
    if process.returncode or not report.is_file():
        raise SystemExit(f"Godot import could not be verified (exit {process.returncode}). See {log}")
    result = json.loads(report.read_text(encoding="utf-8"))
    problems = compare(found, result, args.size, args.tolerance)
    result.update(passed=not problems, problems=problems, expected=dict(
        meshes=found["meshes"], triangles=found["triangles"], materials=found["materials"],
        bounds_min=found["lo"], bounds_max=found["hi"], size=args.size))
    report.write_text(json.dumps(result, indent=2), encoding="utf-8")
    size = [b - a for a, b in zip(result["bounds_min"], result["bounds_max"])]
    print(f"Godot {result['godot']}: {len(result['meshes'])} meshes, {result['triangles']} triangles, "
          f"size {size[0]:.3f} x {size[1]:.3f} x {size[2]:.3f} m")
    for problem in problems:
        print("Problem: " + problem)
    return 0 if not problems else 2


if __name__ == "__main__":
    raise SystemExit(main())
