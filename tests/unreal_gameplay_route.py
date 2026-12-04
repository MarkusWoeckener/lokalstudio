"""Windows acceptance: python tests/unreal_gameplay_route.py EDITOR NEW_OUTPUT [--skill INSTALLED_SKILL]."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

TESTS = Path(__file__).resolve().parent


def red_pixels(image):
    with Image.open(image) as src:
        return sum(r > 80 and r > 1.6*g and r > 1.6*b for r, g, b in src.convert("RGB").getdata())


def check_rejections(compare, before, after, root):
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        replaced = Path(tmp) / "replaced"
        shutil.copytree(before, replaced)
        manifest = replaced / "capture.json"
        original = manifest.read_text()
        def reject(reason):
            try:
                compare(replaced, after, root / "invalid", 7)
            except ValueError as error:
                assert reason in str(error), error
            else:
                raise AssertionError(f"Accepted invalid capture: {reason}")
        data = json.loads(original)
        for f in data["frames"]:
            f["position"] = data["route"]["start"]
        manifest.write_text(json.dumps(data))
        reject("No player movement")
        data = json.loads(original)
        data["frames"][7]["viewport_rays"][1]["origin"][0] += 10
        manifest.write_text(json.dumps(data))
        reject("viewpoint differs at frame 7")
        manifest.write_text(original)
        shutil.copyfile(root / "editor.png", replaced / data["frames"][7]["image"])
        reject("Frame 7 differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("editor", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--skill", type=Path, default=TESTS.parent / "lokalstudio")
    args = parser.parse_args()
    skill = args.skill.resolve()
    scripts = skill / "scripts"
    sys.path.insert(0, str(scripts))
    from unreal_render import private_run
    from compare_routes import compare
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    editor = args.editor.resolve(strict=True)
    project = root / "RouteStudy.uproject"
    project.write_text(json.dumps(dict(FileVersion=3, Plugins=[
        dict(Name=p, Enabled=True) for p in ("PythonScriptPlugin", "EditorScriptingUtilities")])))
    route = skill / "references/examples/gameplay-route/route.json"
    for revision in ("before", "after"):
        (root / ".route-test").write_text(revision)
        flags = ["-run=pythonscript", "-script=" + str(TESTS / "unreal_route_scene.py"), "-nullrhi"]
        assert private_run(editor, flags, project, root / (revision + "-setup.log")) == 0
        subprocess.run([sys.executable, str(scripts / "unreal_route.py"), str(project), str(route),
                        str(root / revision), "--editor", str(editor), "--revision", revision,
                        "--width", "320", "--height", "180"], check=True)
        if revision == "before":
            flags = ["/Game/Review/Corridor", "-RenderOffscreen", "-windowed", "-seconds=45",
                     "-ExecutePythonScript=" + str(TESTS / "unreal_route_editor.py")]
            assert private_run(editor, flags, project, root / "editor.log") == 0
            assert red_pixels(root / "editor.png") == 0
    before, after = root / "before", root / "after"
    compare(before, after, root / "comparison", 7)
    data = json.loads((before / "capture.json").read_text())
    assert len(data["frames"]) == 55
    assert data["map_sha256"] != json.loads((after / "capture.json").read_text())["map_sha256"]
    for i in (0, 20, 54):
        assert red_pixels(before / data["frames"][i]["image"]) == 0
    for i in (7, 37):
        assert red_pixels(before / data["frames"][i]["image"]) > 500
    assert all(red_pixels(p) == 0 for p in after.glob("frame-*.png"))
    check_rejections(compare, before, after, root)
    print("Paired 55 gameplay frames, found the defect on both passes, rejected the editor substitution.")


if __name__ == "__main__":
    main()
