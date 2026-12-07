"""Regenerate game meshes from three construction plans and hand them off (#80).

Run with the project's Python; Blender comes from LOKALSTUDIO_BLENDER or the usual
install. An optional directory argument keeps the builds and reports.

- Storage jar (revolved body, swept handles): about a tenth of the detailed triangles,
  outside skin within tolerance, matching dimensions, lower outside deviation than a
  reduction at the same budget; a coarse sweep path with a short lead-in tilts the
  handle ends into the cavity and fails by part name.
- Profile sweep (curved molding) and profile ledge (subdivision casing): the same
  tolerance inputs regenerate them without builder-specific flags.
"""

import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))
from studio import blender  # noqa: E402


def handoff(blend, source, folder, *args):
    result = subprocess.run([sys.executable, str(SCRIPTS / "game_asset.py"), str(blend), source, str(folder),
                             "--size", "64", *args], capture_output=True, text=True)
    print(result.stdout[-600:], result.stderr[-1500:])
    return result, json.loads((folder / "report.json").read_text("utf-8"))


def worst(entry):
    return max(entry[k]["max_m"] for k in ("source_to_game", "game_to_source"))


def region(report, name, deviation=None):
    regions = (deviation or report["deviation"])["regions"]
    return worst(next(r for r in regions if r["name"] == name))


def jar(folder):
    plan = json.loads((ROOT / "lokalstudio/references/en/storage-jar/jar.json").read_text("utf-8"))
    plan["reference"] = "reference.png"
    (folder / "jar.json").write_text(json.dumps(plan), "utf-8")
    shutil.copy(ROOT / "lokalstudio/references/en/storage-jar/reference.png", folder)
    subprocess.run([blender(), "--background", "--factory-startup", "--python-exit-code", "1", "--python",
                    str(SCRIPTS / "storage_jar.py"), "--", str(folder / "jar.json"), str(folder / "jar")],
                   check=True, capture_output=True)
    blend = folder / "jar/jar.blend"

    result, report = handoff(blend, "Storage jar", folder / "jar-game", "--plan", str(folder / "jar.json"),
                             "--outside", "0.0015")
    assert result.returncode == 0 and report["passed"], report["failures"]
    ratio = report["game_triangles"] / report["source_triangles"]
    print("jar triangles", report["game_triangles"], "of", report["source_triangles"], f"({ratio:.3f})")
    assert ratio < 0.13, ratio
    assert region(report, "outside surface") <= 0.0015
    dims = report["dimensions"]
    assert max(abs(a - b) for a, b in zip(dims["source_m"], dims["game_m"])) <= 0.0015, dims
    assert not report["intrusions"]
    reduced = report["reduction_at_budget"]
    assert abs(reduced["triangles"] - report["game_triangles"]) <= 0.05 * report["game_triangles"], reduced
    ours = region(report, "outside surface", report["prepared_deviation"])
    theirs = region(report, "outside surface", reduced["deviation"])
    print(f"outside skin at equal budget: regenerated {ours * 1000:.2f} mm, reduced {theirs * 1000:.2f} mm")
    assert ours < theirs
    handles = [p for p in report["regeneration"]["parts"] if "handle" in p["part"]]
    assert all(abs(p["lead_in_m"] - 0.013) < 1e-9 for p in handles), handles

    # A deliberately bad setting: the path may straighten by 3 cm and the lead-in keeps
    # only 1 mm, so the handle chord cuts through the shoulder into the cavity.
    result, report = handoff(blend, "Storage jar", folder / "jar-bad", "--plan", str(folder / "jar.json"),
                             "--outside", "0.0015", "--sweep-path", "0.03", "--lead-in", "0.001")
    assert result.returncode == 1
    named = {f["part"] for f in report["intrusions"]}
    assert "Right handle" in named and "Right handle" in result.stderr, (named, result.stderr)
    assert all(f["host"] == "Jar body" and f["surface"] == "inside" for f in report["intrusions"])


def build(kind, plan, folder):
    recipe = folder / f"{kind}.json"
    recipe.write_text(json.dumps(plan), "utf-8")
    subprocess.run([sys.executable, str(SCRIPTS / "modellbau.py"), kind, str(recipe), str(folder / kind)],
                   check=True, capture_output=True)
    return recipe, folder / kind / "modell.blend"


def sweep(folder):
    # A curved molding: a flat back with a quarter-round face sampled every 7.5 degrees.
    arc = [[6 * math.cos(math.radians(a / 2)), 6 * math.sin(math.radians(a / 2))] for a in range(0, 181, 15)]
    plan ={"name": "Molding", "path_mm": [[0, 0, 0], [60, 0, 30], [120, 0, 30], [180, 0, 0]],
            "profile_mm": [[-2, 0]] + arc + [[-2, 6]]}
    recipe, blend = build("profilpfad", plan, folder)
    result, report = handoff(blend, "Molding", folder / "sweep-game", "--plan", str(recipe), "--outside", "0.0005")
    assert result.returncode == 0 and report["passed"], report["failures"]
    part, = report["regeneration"]["parts"]
    print("sweep triangles", report["game_triangles"], "of", report["source_triangles"], part)
    assert report["regeneration"]["kind"] == "profile sweep"
    assert report["game_triangles"] < report["source_triangles"] / 3
    assert part["section_corners"] < len(plan["profile_mm"])
    assert region(report, "outside surface") <= 0.0005


def ledge(folder):
    plan = json.loads((ROOT / "lokalstudio/references/examples/profile-ledge/casing.json").read_text("utf-8"))
    recipe, blend = build("profilkante", plan, folder)
    result, report = handoff(blend, plan["name"], folder / "ledge-game", "--plan", str(recipe),
                             "--outside", "0.0005")
    assert result.returncode == 0 and report["passed"], report["failures"]
    part, = report["regeneration"]["parts"]
    print("ledge triangles", report["game_triangles"], "of", report["source_triangles"], part)
    assert report["regeneration"]["kind"] == "profile ledge"
    assert part["subdivision_level"] < 3
    assert report["game_triangles"] < report["source_triangles"]


def main(folder):
    os.environ.setdefault("LOKALSTUDIO_BLENDER", blender())
    for check in (jar, sweep, ledge):
        check(folder)
    print("plan regeneration: all checks passed")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        keep = Path(sys.argv[1]).resolve()
        keep.mkdir(parents=True, exist_ok=False)
        main(keep)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            main(Path(tmp))
