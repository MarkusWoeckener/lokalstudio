"""Build a Godot collision scene or verify the same model and boxes in a saved Unreal map."""
import argparse
import json
import math
from pathlib import Path
import re
import shutil
import sys


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def vector(value):
    return isinstance(value, list) and len(value) == 3 and all(finite(n) for n in value)


def read_plan(path):
    plan = json.loads(path.read_text(encoding="utf-8"))
    names = set()
    for box in plan["boxes"]:
        name = box["name"]
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name) or name in names:
            raise ValueError(f"Invalid or duplicate box name: {name}")
        names.add(name)
        if not vector(box["center"]) or not vector(box["size"]) or min(box["size"]) <= 0:
            raise ValueError(f"{name}: expected a finite center and positive full box sizes")
    if not names or not plan["probes"]:
        raise ValueError("Provide collision boxes and probes.")
    probe_names = set()
    for probe in plan["probes"]:
        name = probe["name"]
        if not isinstance(name, str) or not name.strip() or name in probe_names:
            raise ValueError(f"Invalid or duplicate probe name: {name}")
        probe_names.add(name)
        if not vector(probe["start"]) or not vector(probe["end"]) or probe["start"] == probe["end"]:
            raise ValueError(f"{name}: expected distinct finite start and end points")
        if not finite(probe["radius"]) or probe["radius"] <= 0:
            raise ValueError(f"{name}: expected a positive sphere radius")
        if probe["hit"] is not None and probe["hit"] not in names:
            raise ValueError(f"{name}: unknown expected box {probe['hit']}")
    return plan


def godot(target, boxes):
    def vec(numbers):
        return "Vector3(" + ", ".join(map(str, numbers)) + ")"

    resources = ['[gd_scene format=3]', '',
                 '[ext_resource type="PackedScene" path="res://model.glb" id="Model"]', '']
    nodes = ['[node name="CollisionModel" type="Node3D"]', '',
             '[node name="Visual" parent="." instance=ExtResource("Model")]', '',
             '[node name="Boxes" type="StaticBody3D" parent="."]', '']
    for box in boxes:
        name = box["name"]
        resources.extend([f'[sub_resource type="BoxShape3D" id="{name}"]',
                          'size = ' + vec(box["size"]), ''])
        nodes.extend([f'[node name="{name}" type="CollisionShape3D" parent="Boxes"]',
                      'position = ' + vec(box["center"]), f'shape = SubResource("{name}")', ''])
    (target / "collision.tscn").write_text("\n".join(resources + nodes), encoding="utf-8")
    (target / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="Collision study"\n'
        'run/main_scene="res://collision.tscn"\n', encoding="utf-8")


def verify_unreal(target, editor):
    from unreal_render import private_run

    project = target / "CollisionStudy.uproject"
    project.write_text(json.dumps({"FileVersion": 3, "Plugins": [
        {"Name": p, "Enabled": True} for p in ("PythonScriptPlugin", "EditorScriptingUtilities")
    ]}), encoding="utf-8")
    script = Path(__file__).with_name("unreal_collision.py")
    bootstrap = target / "Content/Python"
    bootstrap.mkdir(parents=True)
    shutil.copyfile(script, bootstrap / "collision_study.py")
    (bootstrap / "init_unreal.py").write_text(
        'import unreal\nif unreal.SystemLibrary.parse_param(unreal.SystemLibrary.get_command_line(), "collisionprobe"):\n'
        '    import collision_study\n', encoding="utf-8")
    def run(phase, flags):
        log = target / f"{phase}.log"
        if private_run(editor, flags, project, log):
            raise RuntimeError(f"Unreal {phase} failed. See {log}")
    run("build", ["-run=pythonscript", "-script=" + str(script), "-nullrhi", "-collisionbuild"])
    run("probe", ["/Game/CollisionStudy/Model", "-game", "-RenderOffscreen", "-windowed",
                  "-ResX=320", "-ResY=180", "-ForceEnablePython", "-deterministic", "-fps=30",
                  "-seconds=20", "-collisionprobe"])
    if not (target / "probes.json").is_file():
        raise RuntimeError(f"No physics report from the saved game map. See {target / 'probe.log'}")
    report = json.loads((target / "probes.json").read_text(encoding="utf-8"))
    for row in report["probes"]:
        if not row["passed"]:
            print(f"{row['name']}: expected {row['expected']!r}, hit {row['actual']!r}")
    return 0 if all(row["passed"] for row in report["probes"]) else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=("godot", "unreal"))
    parser.add_argument("model", type=Path, help="Self-contained, static GLB in the plan's coordinate system")
    parser.add_argument("plan", type=Path)
    parser.add_argument("output", type=Path, help="New project directory")
    parser.add_argument("--editor", type=Path, help="UnrealEditor-Cmd.exe for the Windows physics check")
    args = parser.parse_args()
    model = args.model.resolve(strict=True)
    if model.suffix.lower() != ".glb":
        parser.error("Provide a GLB model.")
    if args.engine == "unreal" and (not args.editor or not args.editor.is_file()):
        parser.error("Pass --editor with the installed UnrealEditor-Cmd.exe.")
    plan = read_plan(args.plan)
    target = args.output.resolve()
    target.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(model, target / "model.glb")
    (target / "intent.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    if args.engine == "godot":
        godot(target, plan["boxes"])
        return 0
    return verify_unreal(target, args.editor.resolve())


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as error:
        sys.exit(str(error))
