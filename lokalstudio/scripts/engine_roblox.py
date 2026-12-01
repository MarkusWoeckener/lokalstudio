"""Export native Roblox Block Parts from Blender through the offline Rojo compiler."""
import argparse
from itertools import product
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import bpy
from mathutils import Matrix, Vector


AXES = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))


def mesh_bounds(mesh):
    if not mesh.vertices:
        raise ValueError("Leeres Mesh")
    minimum = Vector([min(v.co[i] for v in mesh.vertices) for i in range(3)])
    maximum = Vector([max(v.co[i] for v in mesh.vertices) for i in range(3)])
    dims = maximum - minimum
    if min(dims) <= 1e-8:
        raise ValueError("Flaches Mesh ohne räumliche Abmessungen")
    corners = []
    for v in mesh.vertices:
        p = tuple((v.co[i] - minimum[i]) / dims[i] for i in range(3))
        corners.append(tuple(round(x) for x in p))
        if any(abs(x - round(x)) > 1e-5 for x in p):
            return minimum, maximum, False
    if set(corners) != set(product((0, 1), repeat=3)):
        return minimum, maximum, False
    # Require a complete rectangular surface, including triangulated six-sided boxes.
    area = [[0.0, 0.0] for _ in range(3)]
    mesh.calc_loop_triangles()
    for tri in mesh.loop_triangles:
        a, b, c = [Vector(corners[idx]) for idx in tri.vertices]
        sides = [i for i in range(3) if a[i] == b[i] == c[i]]
        if len(sides) != 1:
            return minimum, maximum, False
        axis = sides[0]
        area[axis][int(a[axis])] += abs((b - a).cross(c - a)[axis]) / 2
    return minimum, maximum, all(abs(a - 1) < 1e-5 for pair in area for a in pair)


def part(obj, graph, scale, bounds_allowed):
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh()
    try:
        lo, hi, is_box = mesh_bounds(mesh)
    finally:
        evaluated.to_mesh_clear()
    transform = evaluated.matrix_world
    basis = transform.to_3x3()
    lengths = [column.length for column in basis.col]
    if min(lengths) < 1e-8:
        raise ValueError("Objekt mit Nullskalierung")
    rotation = Matrix([c.normalized() for c in basis.col]).transposed()
    shear = any(abs(rotation.col[a].dot(rotation.col[b])) > 1e-5 for a, b in [(0,1),(1,2),(0,2)])
    if (not is_box or shear) and not bounds_allowed:
        raise ValueError("Keine orthogonale Quadergeometrie. Für bewusst vereinfachte Kollisionshüllen --bounds verwenden.")
    if shear:
        corners = [transform @ Vector(p) for p in product(*zip(lo, hi))]
        lo = Vector([min(p[i] for p in corners) for i in range(3)])
        hi = Vector([max(p[i] for p in corners) for i in range(3)])
        center = (lo + hi) / 2
        dims = hi - lo
        rotation = Matrix.Identity(3)
    else:
        center = transform @ ((lo + hi) / 2)
        dims = Vector([(hi[i] - lo[i]) * lengths[i] for i in range(3)])
        if rotation.determinant() < 0:
            rotation.col[0] = -rotation.col[0]
    roblox = AXES @ rotation @ AXES.transposed()
    position = AXES @ center * scale
    properties = {"Anchored": True, "Size": [dims.x * scale, dims.z * scale, dims.y * scale],
                  "CFrame": [*position, *(value for row in roblox for value in row)]}
    material = obj.active_material
    if material:
        # Roblox Color3 expects display RGB. Blender material values are scene-linear.
        rgb = material.diffuse_color[:3]
        properties["Color"] = [max(0, min(1, 12.92*x if x <= .0031308 else 1.055*x**(1/2.4)-.055)) for x in rgb]
    return {"$className":"Part", "$properties":properties}, not is_box or shear


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--selected", action="store_true")
    parser.add_argument("--bounds", action="store_true", help="Export labelled bounding boxes for unsupported meshes")
    parser.add_argument("--metres-per-stud", type=float, default=0.28)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    out = args.output.resolve()
    if out.suffix.lower() not in (".rbxmx", ".rbxm") or out.exists():
        parser.error("Neues Ziel mit Endung .rbxmx oder .rbxm wählen.")
    if not math.isfinite(args.metres_per_stud) or args.metres_per_stud <= 0:
        parser.error("Metres per stud must be finite and positive.")
    rojo = os.environ.get("LOKALSTUDIO_ROJO") or shutil.which("rojo")
    if not rojo:
        parser.error("Rojo über PATH oder LOKALSTUDIO_ROJO angeben.")
    graph = bpy.context.evaluated_depsgraph_get()
    tree = {"$className":"Model"}
    proxies = []
    scale = bpy.context.scene.unit_settings.scale_length / args.metres_per_stud
    objects = bpy.context.selected_objects if args.selected else bpy.context.scene.objects
    for obj in objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        try:
            data, proxy = part(obj, graph, scale, args.bounds)
        except ValueError as error:
            raise ValueError(f"{obj.name}: {error}") from error
        name = ("Hülle " if proxy else "") + obj.name
        if name.startswith("$") or name in tree:
            raise ValueError(f"Für Rojo unzulässiger oder doppelter Name: {name}")
        tree[name] = data
        if proxy:
            proxies.append(name)
    if len(tree) == 1:
        raise ValueError("Keine sichtbaren Meshes zum Export")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        directory = Path(tmp)
        project = directory / "default.project.json"
        project.write_text(json.dumps({"name": out.stem, "tree":tree}), encoding="utf-8")
        result = directory / ("result" + out.suffix)
        subprocess.run([rojo, "build", str(project), "--output", str(result)], check=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        with result.open("rb") as src, out.open("xb") as dest:
            shutil.copyfileobj(src, dest)
    print(json.dumps({"output":str(out), "parts":len(tree)-1, "proxies":proxies,
                      "metres_per_stud":args.metres_per_stud}, ensure_ascii=False))


if __name__ == "__main__":
    main()
