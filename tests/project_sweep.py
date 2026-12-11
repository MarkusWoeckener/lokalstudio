"""Run with Python and the installed skill folder to exercise plain and ornamented sweeps."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def inspect_result(root, folder):
    import bpy

    name, count = ("Rail", 0) if folder == "plain" else ("Molding", 4)
    bpy.ops.wm.open_mainfile(filepath=str(root / folder / "model.blend"))
    path = bpy.context.scene.objects[name]
    graph = bpy.context.evaluated_depsgraph_get()
    body = path.evaluated_get(graph).to_mesh()
    body_size = len(body.vertices)
    path.evaluated_get(graph).to_mesh_clear()
    # Blender also exposes the swept body itself as a dependency graph instance.
    instances = [item.matrix_world.translation.copy() for item in graph.object_instances
                 if item.is_instance and item.parent.original == path
                 and len(item.object.data.vertices) != body_size]
    assert len(instances) == count, (name, instances)
    if count:
        # Trim stations on this straight, 120 mm path span 25% to 75%.
        stations = sorted(p.z * 1000 for p in instances)
        assert all(abs(z - expected) < .01 for z, expected in
                   zip(stations, (30, 50, 70, 90))), stations
        source = path.modifiers[0].node_group.nodes["Instance on Points"]
        master = source.inputs["Instance"].links[0].from_node.inputs["Object"].default_value
        assert master == bpy.context.scene.objects["Project ornament"]
        assert "Rail" in bpy.context.scene.objects
        image = bpy.data.images["Project finish"]
        assert image.filepath.startswith("//")
        assert Path(bpy.path.abspath(image.filepath)).resolve(strict=True) == root / "finish.png"
    else:
        assert {o.name for o in bpy.context.scene.objects} == {"Rail", "Rail - Profile"}
        bpy.ops.mesh.primitive_ico_sphere_add(radius=.008, location=(.2, 0, 0))
        bpy.context.object.name = "Project ornament"
        image = bpy.data.images.new("Project finish", width=1, height=1)
        image.filepath_raw = str(root / "finish.png")
        image.save()
        image.filepath = "//../finish.png"
        image.use_fake_user = True
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.wm.save_as_mainfile(filepath=str(root / "project.blend"))


def exercise(skill):
    scripts = skill / "scripts"
    sys.path.insert(0, str(scripts))
    from studio import blender

    with TemporaryDirectory() as temp:
        root = Path(temp)
        plan = {"name": "Rail", "pfad_mm": [[0, 0, 0], [0, 0, 120]],
                "profil_mm": [[-3, -1], [3, -1], [2, 2], [-3, 1]]}
        for folder in ("plain", "trim"):
            args = []
            if folder == "trim":
                plan.update(name="Molding", zier={"objekt": "Project ornament", "anzahl": 4,
                                                  "bereich": [.25, .75]})
                args = ["--szene", str(root / "project.blend")]
            recipe = root / (folder + ".json")
            recipe.write_text(json.dumps(plan), encoding="utf8")
            subprocess.run([sys.executable, str(scripts / "model_builder.py"), "profilpfad",
                            str(recipe), str(root / folder), *args], check=True)
            subprocess.run([blender(), "--background", "--factory-startup", "--disable-autoexec",
                            "--python-exit-code", "1", "--python", __file__, "--", str(root), folder],
                           check=True)


if __name__ == "__main__":
    if "--" in sys.argv:
        inspect_result(Path(sys.argv[-2]), sys.argv[-1])
    else:
        exercise(Path(sys.argv[1]).resolve(strict=True))
