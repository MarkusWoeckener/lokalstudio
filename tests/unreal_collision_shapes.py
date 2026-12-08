"""Check the installed skill's Godot export and both Unreal game probes in a new project."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", type=Path)
    parser.add_argument("editor", type=Path)
    parser.add_argument("project", type=Path)
    args = parser.parse_args()
    skill = args.skill.resolve(strict=True)
    root = args.project.resolve()
    root.mkdir(parents=True, exist_ok=False)
    example = skill / "references/examples/collision"
    model = root / "arch.glb"
    plan = root / "arch.json"
    shutil.copyfile(example / "arch.glb", model)
    shutil.copyfile(example / "arch.json", plan)
    tool = skill / "scripts/collision_shapes.py"
    command = [sys.executable, str(tool)]
    subprocess.run([*command, "godot", model, plan, "godot"], cwd=root, check=True)
    scene = (root / "godot/collision.tscn").read_text()
    assert (root / "godot/model.glb").read_bytes() == model.read_bytes()
    assert 'path="res://model.glb"' in scene and 'type="StaticBody3D"' in scene
    assert scene.count('type="CollisionShape3D" parent="Boxes"') == 2

    intent = json.loads(plan.read_text())
    for name in ("open", "obstructed"):
        if name == "obstructed":
            intent["boxes"].append(dict(name="Barrier", center=[0, 0.7, 0], size=[2.5, 1.4, 0.3]))
            plan.write_text(json.dumps(intent), encoding="utf-8")
        result = subprocess.run([*command, "unreal", model, plan, name, "--editor", args.editor.resolve()],
                                cwd=root, capture_output=True, text=True)
        print(result.stdout, result.stderr, flush=True)
        assert result.returncode == (0 if name == "open" else 2), result.returncode
        report = json.loads((root / name / "probes.json").read_text())
        doorway, left, right = report["probes"]
        assert left["actual"] == "LeftPillar" and right["actual"] == "RightPillar"
        assert left["passed"] and right["passed"]
        assert all(abs(row["distance_cm"] - 133) < 1 for row in (left, right))
        if name == "open":
            assert doorway["passed"] and doorway["actual"] is None
        else:
            assert not doorway["passed"] and doorway["actual"] == "Barrier"
            assert "Doorway" in result.stdout and "Barrier" in result.stdout


if __name__ == "__main__":
    main()
