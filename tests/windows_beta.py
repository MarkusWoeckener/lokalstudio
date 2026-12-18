"""Exercise the extracted Windows ZIP on a fresh runner with Blender and Edge."""
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from zipfile import ZipFile

from PIL import Image
from playwright.sync_api import sync_playwright
from modeling_pipeline import check_model
from modular_joins import check_modular_joins
from reflection_sweep import check_sweep


def check_viewer(web):
    handler = partial(SimpleHTTPRequestHandler, directory=str(web))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = pw.chromium.launch(channel="msedge", headless=True,
                                         args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
            page = browser.new_page()
            page.goto(f"http://127.0.0.1:{server.server_port}/?model=model.glb")
            page.get_by_text("Model loaded.", exact=True).wait_for()
            triangles = page.evaluate("window.studioStats.triangles")
            assert triangles > 2, triangles  # The viewer's ground plane alone has two.
            print(f"Edge {browser.version}: Model loaded. Rendered {triangles} triangles.")
            browser.close()
        finally:
            server.shutdown()


def check_package(archive, project):
    extracted = project / "extracted"
    with ZipFile(archive) as package:
        package.extractall(extracted)
    print((extracted / "CHANGELOG.md").read_text(encoding="utf-8"), flush=True)
    skill = project / "installed skill" / "lokalstudio"
    subprocess.run([sys.executable, "install.py", "--target", skill], cwd=extracted, check=True)
    assert (skill / "SKILL.md").is_file()

    def studio(*args):
        subprocess.run([sys.executable, "scripts/studio.py", *args], cwd=skill, check=True)

    studio("--help")
    poster = "web/interior-poster.jpg"
    studio("compare", poster, poster, project / "comparison")
    comparison = json.loads((project / "comparison/comparison.json").read_text())
    assert comparison["identical"] is True
    scene = project / "arch.blend"
    frames = project / "frames"
    studio("example", scene)
    studio("render", scene, frames, "--start", "1", "--end", "1", "--scale", "25", "--samples", "2")
    with Image.open(frames / "frame-000001.png") as frame:
        frame.load()
        assert (frame.format, frame.size) == ("PNG", (320, 180))
    report = json.loads((frames / "frames.json").read_text(encoding="utf-8"))
    print(f"Blender {report['blender']}: frame 1 decoded, PNG 320 x 180. Identical image comparison passed.")

    studio("asset", scene, project / "asset", "--glb")
    check_model(skill / "scripts")
    sys.path.insert(0, str(skill / "scripts"))
    from studio import blender
    check_modular_joins(skill, project / "modular", blender())
    check_sweep(skill, project / "backrest review", blender())
    railing_plan = Path(__file__).with_name("evidence") / "issue-85" / "railing.json"
    subprocess.run([sys.executable, skill / "scripts/run_tool.py", "model-builder", "railing",
                    railing_plan, project / "railing"], cwd=project, check=True)
    example = skill / "references/examples/body-poses"
    subprocess.run([sys.executable, skill / "scripts/run_tool.py", "model-builder", "body-poses",
                    example / "standing.blend", example / "plan.json", project / "body poses"],
                   cwd=project, check=True)
    for script, args in (("blender_profile_revision.py", [sys.executable, str(skill)]),
                         ("blender_packed_material.py", [sys.executable, str(skill), str(project / "material import")]),
                         ("blender_material_recipe.py", [sys.executable, str(skill), str(project / "recipe material")]),
                         ("blender_region_views.py", [sys.executable, str(skill)]),
                         ("blender_edge_control.py", [str(skill)]),
                         ("blender_assembly_fit.py", [str(skill)]),
                         ("blender_print_export.py", [sys.executable, str(skill), str(project / "print project")]),
                         ("blender_cloth_drape.py", [sys.executable, str(skill)]),
                         ("blender_render_device.py", [str(skill)]),
                         ("blender_body_poses.py", [str(skill), str(project / "body poses")]),
                         ("blender_guide_hair.py", [sys.executable, str(skill)]),
                         ("blender_railing.py", [str(project / "railing/model.blend")])):
        subprocess.run([blender(), "-b", "--factory-startup", "--disable-autoexec", "-t", "2",
                        "--python-exit-code", "1", "-P", str(Path(__file__).with_name(script)),
                        "--", *args], check=True)
    web = project / "viewer"
    shutil.copytree(skill / "web", web)
    shutil.copy2(project / "asset/model.glb", web)
    check_viewer(web)


if __name__ == "__main__":
    print(platform.platform(), sys.version, flush=True)
    with tempfile.TemporaryDirectory() as project:
        check_package(Path(sys.argv[1]).resolve(strict=True), Path(project))
