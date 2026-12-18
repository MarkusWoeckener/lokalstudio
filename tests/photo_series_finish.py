"""Finish a synthetic scan in Blender, check scale, crop and cameras, then run the game handoff.

Needs Blender but no photogrammetry software: python tests/photo_series_finish.py
"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_photo_series import SIZE, mark, ps, ring
from studio import blender

TOOL = Path(ps.__file__)
PROBE = """
import bpy, json, sys
from bpy_extras.object_utils import world_to_camera_view as view
from mathutils import Vector
bpy.context.view_layer.update()
corner = min((v.co for v in bpy.data.objects["Photo model"].data.vertices), key=lambda c: (round(c.x, 4), round(c.y, 4), -c.z))
scene, rows = bpy.context.scene, {}
for o in bpy.data.objects:
    if o.type == "CAMERA":
        seen = view(scene, o, corner)
        assert o.data.clip_start < seen.z < o.data.clip_end, (o.name, seen.z)
        rows[o.data.name] = list(seen)
print("PROBE" + json.dumps(rows))
"""


def box(center, half, first):
    corners = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * half + center
    quads = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))
    lines = ["v %f %f %f" % tuple(c) for c in corners]
    return lines, ["f " + " ".join(f"{first + i}/{n + 1}" for n, i in enumerate(q)) for q in quads]


def main():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        scan = root / "build/scan"
        (scan / "photos").mkdir(parents=True)
        (scan / "mesh").mkdir()
        cameras = ring(8, (0, 25, 50))
        for row in cameras:  # slightly non-square pixels, like some calibrated lenses
            row["focal"] = [1500.0, 1470.0]
            row["center"] = [810.0, 585.0]
        for row in cameras:
            Image.new("RGB", SIZE, "gray").save(scan / "photos" / row["photo"])
        # The subject, surroundings that only a crop removes, and a floating fragment.
        parts = [box([0, 0, 0], [.5, .25, .5], 1), box([1.5, 0, 0], [.3, .3, .3], 9), box([0, -1.5, 0], [.02] * 3, 17)]
        Image.new("RGB", (64, 64), "orange").save(scan / "mesh/model.png")
        (scan / "mesh/model.mtl").write_text("newmtl skin\nmap_Kd model.png\n")
        (scan / "mesh/model.obj").write_text("\n".join(
            ["mtllib model.mtl", "vt 0 0", "vt 1 0", "vt 1 1", "vt 0 1",
             *(v for p in parts for v in p[0]), "usemtl skin", *(f for p in parts for f in p[1])]) + "\n")
        (scan / "scan.json").write_text(json.dumps(
            {"mesh": "mesh/model.obj", "mesh_axes": np.eye(3).tolist(), "cameras": cameras}))
        report = {"software": "test", "unplaced": [], "coverage": ps.coverage(24, cameras, np.zeros((1, 3)))}
        ends = [-.5, -.25, -.5], [.5, -.25, -.5]
        (root / "scale.json").write_text(json.dumps({"distances": [{"meters": 0.2, **{
            key: {cameras[i]["photo"]: mark(cameras[i], point) for i in (8, 9)}
            for key, point in zip(("from", "to"), ends)}}]}))

        def finish(source, output, *options):
            subprocess.run([sys.executable, str(TOOL), "finish", str(root / source), str(root / output),
                            *map(str, options)], check=True)
            return json.loads((root / output / "report.json").read_text("utf-8"))

        ps.finish(root / "build", scan, report)
        assert not report["scale"]["known"] and abs(max(report["model"]["size"]) - 1) < 1e-6, report["model"]
        scaled = finish("build", "scaled", "--scale", root / "scale.json")
        assert np.allclose(scaled["model"]["size"], [.46, .2, .12], atol=1e-5), scaled["model"]
        cropped = finish("scaled", "cropped", "--crop", -.24, -.2, -.01, -.02, .2, .2)
        assert np.allclose(cropped["model"]["size"], [.2, .2, .1], atol=1e-5), cropped["model"]
        assert cropped["model"]["triangles"] == 12 and cropped["model"]["open_edges"] == 0

        # The upper front left corner must appear where the photo cameras saw it.
        shown = subprocess.run([blender(), "--background", "--factory-startup", str(root / "cropped/model.blend"),
                                "--python-expr", PROBE], capture_output=True, text=True, check=True).stdout
        rows = json.loads(shown.split("PROBE", 1)[1].splitlines()[0])
        for row in cameras:
            x, y, _ = rows[row["photo"]]
            error = np.linalg.norm(np.array([x * SIZE[0], (1 - y) * SIZE[1]]) - mark(row, ends[0]))
            assert error < 0.1, (row["photo"], error)

        subprocess.run([sys.executable, str(TOOL.with_name("game_asset.py")), str(root / "cropped/model.blend"),
                        "Photo model", str(root / "game"), "--triangles", "100", "--size", "64"], check=True)
        print("Scale, crop, loose parts, camera match and game handoff passed.")


if __name__ == "__main__":
    main()
