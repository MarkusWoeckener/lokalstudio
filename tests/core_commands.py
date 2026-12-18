"""Run the core modeling, material and render commands from the release ZIP on any operating system.

Blender must be in a standard installation folder. LOKALSTUDIO_BLENDER stays unset, so the search is tested too.
"""
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from PIL import Image

from modeling_pipeline import check_model


def check(archive, project):
    with ZipFile(archive) as package:
        package.extractall(project / "extracted")
    skill = project / "installed skill" / "lokalstudio"
    subprocess.run([sys.executable, "install.py", "--target", skill], cwd=project / "extracted", check=True)
    scripts = skill / "scripts"

    def tool(script, *args):
        subprocess.run([sys.executable, str(scripts / script), *map(str, args)], cwd=project, check=True)

    def image(path, size):
        with Image.open(project / path) as picture:
            picture.load()
            assert (picture.format, picture.size) == ("PNG", size), (path, picture.format, picture.size)

    check_model(scripts)
    tool("studio.py", "example", "arch.blend")
    tool("studio.py", "asset", "arch.blend", "asset", "--glb", "--views")
    tool("look.py", "swatches", "materials.blend")
    tool("look.py", "apply", "arch.blend", "bronze.blend", "--object", "Wedge*", "--material", "bronze")
    tool("studio.py", "render", "bronze.blend", "frames", "--start", "1", "--end", "2", "--scale", "25",
         "--samples", "2")
    for frame in (1, 2):
        image(f"frames/frame-{frame:06}.png", (320, 180))
    tool("studio.py", "compare", "frames/frame-000001.png", "frames/frame-000001.png", "comparison")
    assert json.loads((project / "comparison/comparison.json").read_text())["identical"]
    tool("run_tool.py", "render-job", "new", "bronze.blend", "job", "--start", "1", "--end", "3", "--scale", "25")
    tool("run_tool.py", "render-job", "worker", "job", "--max", "1")
    tool("run_tool.py", "render-job", "worker", "job")
    report = json.loads((project / "job/images/frames.json").read_text(encoding="utf-8"))
    assert [row["frame"] for row in report["bildbelege"]] == [1, 2, 3]
    # Above the size limit for small jobs, so a supported card is tested and used here.
    tool("studio.py", "render", "bronze.blend", "large", "--start", "1", "--end", "1", "--scale", "50",
         "--samples", "16")
    report = json.loads((project / "large/frames.json").read_text(encoding="utf-8"))
    sys.path.insert(0, str(scripts))
    from blender_launch import blender
    subprocess.run([blender(), "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1", "-P",
                    str(Path(__file__).with_name("blender_render_device.py")), "--", str(skill)], check=True)
    print(f"Blender {report['blender']} at {blender()}\nDevice for the large image: {report['devices']}")


if __name__ == "__main__":
    print(platform.platform(), sys.version, flush=True)
    assert "LOKALSTUDIO_BLENDER" not in os.environ, "Unset LOKALSTUDIO_BLENDER to test the search."
    with tempfile.TemporaryDirectory() as folder:
        check(Path(sys.argv[1]).resolve(strict=True), Path(folder).resolve())
