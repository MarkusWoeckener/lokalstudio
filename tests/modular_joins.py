"""Exercise the installed modeling command from a project directory."""
import json
import math
from pathlib import Path
import subprocess
import sys

from PIL import Image


def check_modular_joins(skill, project, blender):
    project.mkdir()
    tests = Path(__file__).resolve().parent
    subprocess.run([blender, "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code",
                    "1", "-P", tests / "blender_modular_project.py", "--", "kit.blend"], cwd=project, check=True)
    plan = json.loads((tests / "evidence/issue-86/joins.json").read_text())
    for case, offset_mm in (("assembly", 0), ("offset", 6)):
        plan["parts"]["Doorway"]["position_m"][1] = 1 + offset_mm / 1000
        (project / "joins.json").write_text(json.dumps(plan))
        cmd = [sys.executable, skill / "scripts/run_tool.py", "model-builder", "modular-joins",
               "kit.blend", "joins.json", case]
        result = subprocess.run(cmd, cwd=project)
        assert result.returncode == (2 if offset_mm else 0), result.returncode
        output = project / case
        report = json.loads((output / "findings.json").read_text())
        assert report["bestanden"] == (offset_mm == 0) and report["tolerance_mm"] == .5, report
        first, second = report["joins"]
        assert first["passed"] and first["max_deviation_mm"] < .001, first
        assert second["parts"] == ["Corner", "Doorway"] and second["passed"] == (offset_mm == 0), second
        assert math.isclose(second["max_deviation_mm"], offset_mm, abs_tol=.001), second
        if offset_mm == 0:
            for join, aligned in ((first, True), (second, False)):
                with Image.open(output / join["image"]) as image:
                    assert image.size == (800, 500)
                    rgb = image.convert("RGB")
                    # Light mortar spans the horizontal scan on each side of the seam.
                    def courses(x):
                        return {y for y in range(500) if sum(
                            rgb.getpixel((i, y))[1] > 150 for i in range(x, x + 80)) > 65}
                    left, right = courses(265), courses(455)
                    assert left and right and (len(left & right) > len(left) * .9) == aligned, join


if __name__ == "__main__":
    skill, project = (Path(arg).resolve() for arg in sys.argv[1:])
    sys.path.insert(0, str(skill / "scripts"))
    from studio import blender
    check_modular_joins(skill, project, blender())
