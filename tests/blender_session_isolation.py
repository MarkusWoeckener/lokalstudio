"""Run with Blender: blender -b --factory-startup --python-exit-code 1 -P THIS_FILE -- PYTHON.

PYTHON is an absolute path to the Python interpreter used for the Lokalstudio CLI.
"""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import bpy


def main():
    python, = sys.argv[sys.argv.index("--") + 1:]
    studio = Path(__file__).resolve().parents[1] / "lokalstudio/scripts/studio.py"
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source = folder / "asset.blend"
        unrelated = folder / "unrelated.blend"
        cube = bpy.data.objects["Cube"]
        cube.name = "Export target"
        bpy.ops.wm.save_as_mainfile(filepath=str(source))
        cube.name = "Unrelated object"
        bpy.ops.wm.save_as_mainfile(filepath=str(unrelated))
        saved_bytes = unrelated.read_bytes()
        cube.location.x = 17
        bpy.context.view_layer.update()

        dest = folder / "export"
        subprocess.run(
            [python, str(studio), "asset", str(source), str(dest), "--glb"],
            env={**os.environ, "LOKALSTUDIO_BLENDER": bpy.app.binary_path}, check=True,
        )

        with (dest / "modell.glb").open("rb") as glb:
            assert glb.read(4) == b"glTF"
            glb.seek(12)
            size, kind = struct.unpack("<I4s", glb.read(8))
            assert kind == b"JSON"
            mesh_nodes = {node["name"] for node in json.loads(glb.read(size))["nodes"]
                          if "mesh" in node}
        assert mesh_nodes == {"Export target"}, mesh_nodes
        assert Path(bpy.data.filepath).resolve() == unrelated.resolve()
        assert bpy.data.objects["Unrelated object"].location.x == 17
        assert unrelated.read_bytes() == saved_bytes
        bpy.ops.wm.open_mainfile(filepath=str(unrelated))
        assert bpy.data.objects["Unrelated object"].location.x == 0
        print("Verified target GLB, unrelated live edit, and saved scene.")


if __name__ == "__main__":
    main()
