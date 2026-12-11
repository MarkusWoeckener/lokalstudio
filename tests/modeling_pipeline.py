"""Exercise generated bevels and an enclosed cavity through the installed modeling commands."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def box(name, radius, bottom, top):
    return {"name": name, "kontur": [[-radius, -radius], [radius, -radius],
                                     [radius, radius], [-radius, radius]],
            "ringe": [{"z": bottom}, {"z": top}]}


def check_model(scripts):
    def run(script, *args):
        subprocess.run([sys.executable, str(scripts / script), *map(str, args)], check=True)

    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        cavity = box("Cavity", 0.2, 0.2, 0.8)
        cavity["operation"] = "abziehen"
        plan = {"name": "Case", "fase": 0.035, "teile": [box("Case", 0.5, 0, 1), cavity]}
        recipe = root / "case.json"
        recipe.write_text(json.dumps(plan), encoding="utf8")
        model = root / "model"
        run("model_builder.py", "querschnitte", recipe, model)
        report = json.loads((model / "findings.json").read_text(encoding="utf8"))
        assert report["bestanden"] and report["uv_atlas"]["selected"], report
        assert sorted(shell["cavity"] for shell in report["orientierung"]["shells"]) == [False, True]
        source = model / "model.blend"
        export = root / "export"
        run("studio.py", "asset", source, export, "--glb")
        objects = json.loads((export / "model.json").read_text(encoding="utf8"))["objects"]
        assert len(objects) == 1 and objects[0]["uv_layers"] == [report["uv_atlas"]["layer"]], objects
        run("model_builder.py", "rueckimport", source, export / "model.glb", root / "roundtrip",
            "--objekt", "Case")
        # Matching two equally collapsed UV sets would also pass a round trip. Inspect the
        # reloaded editable file directly to catch a lost reference mesh after save.
        sys.path.insert(0, str(scripts))
        from studio import blender
        subprocess.run([blender(), "-b", "--factory-startup", "--disable-autoexec", "-t", "2", str(source),
                        "--python-exit-code", "1", "-P", __file__, "--", str(scripts)], check=True)
        print("Editable beveled case with enclosed cavity passed modeling, reload, export and reimport.")


def check_reloaded():
    import bpy
    from model_surface import finish_surface

    obj = bpy.context.scene.objects["Case"]
    assert any(m.type == "BEVEL" for m in obj.modifiers)
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    mesh.calc_loop_triangles()
    uv = mesh.uv_layers.active.data
    assert all(abs((uv[b].uv - uv[a].uv).cross(uv[c].uv - uv[a].uv)) > 1e-12
               for a, b, c in (t.loops for t in mesh.loop_triangles))
    original = obj.data.uv_layers.active.name
    references = len(bpy.data.objects)
    assert finish_surface(obj)["uv_atlas"]["layer"] == original
    assert len(obj.data.uv_layers) == 1 and sum(m.type == "DATA_TRANSFER" for m in obj.modifiers) == 1
    assert len(bpy.data.objects) == references, "The previous atlas reference was orphaned."
    # An atlas later used for painting becomes an authored source UV.
    tex = obj.active_material.node_tree.nodes.new("ShaderNodeUVMap")
    tex.uv_map = original
    replacement = finish_surface(obj)["uv_atlas"]["layer"]
    assert replacement != original and obj.data.uv_layers.active.name == original
    assert finish_surface(obj)["uv_atlas"]["layer"] == replacement
    assert len(obj.data.uv_layers) == 2


if __name__ == "__main__":
    if "--" in sys.argv:
        sys.path.insert(0, sys.argv[sys.argv.index("--") + 1])
        check_reloaded()
    else:
        check_model(Path(__file__).resolve().parents[1] / "lokalstudio" / "scripts")
