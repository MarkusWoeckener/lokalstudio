"""End-to-end regression using the installed Blender in background mode."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio" / "scripts"


def fixture(root):
    import bpy

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 1
    scene.render.resolution_x = scene.render.resolution_y = 48
    scene.frame_end = 2
    cube = scene.objects["Cube"]
    cube.hide_viewport = True  # Still enabled for rendering.
    variant = cube.copy()
    variant.name = "Alt"
    variant.location.x = 1.2
    scene.collection.objects.link(variant)
    for frame, hidden in [(1, True), (2, False)]:
        variant.hide_render = hidden
        variant.keyframe_insert(data_path="hide_render", frame=frame)
    hidden = bpy.data.collections.new("Ausgeblendet")
    scene.collection.children.link(hidden)
    hidden.hide_render = True
    hidden.objects.link(bpy.data.objects.new("Verdeckt", cube.data))
    prototype = bpy.data.collections.new("Vorlage")
    prototype.objects.link(bpy.data.objects.new("Instanzteil", cube.data))
    instance = bpy.data.objects.new("Träger", None)
    instance.instance_type = "COLLECTION"
    instance.instance_collection = prototype
    instance.visible_camera = False
    scene.collection.objects.link(instance)
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "modell.blend"))
    cube.scale.x = 0.5
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "anderes.blend"))


class HerkunftTest(unittest.TestCase):
    def test_render_und_abnahme(self):
        sys.path.insert(0, str(SCRIPTS))
        from studio import blender

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def run(cmd, *errors):
                result = subprocess.run(cmd, cwd=root, capture_output=True, env={**os.environ, "PYTHONUTF8": "1"})
                log = result.stderr.decode("utf-8", "replace") + result.stdout.decode("utf-8", "replace")
                if errors:
                    self.assertNotEqual(result.returncode, 0, log)
                    for excerpt in errors:
                        self.assertIn(excerpt, log)
                    self.assertFalse((root / "abgelehnt").exists())
                else:
                    self.assertEqual(result.returncode, 0, log)

            studio = [sys.executable, str(SCRIPTS / "studio.py")]
            acceptance = [sys.executable, str(SCRIPTS / "abnahme.py")]
            run([blender(), "-b", "--factory-startup", "--disable-autoexec", "-t", "2",
                 "--python-exit-code", "1", "-P", str(Path(__file__).resolve()), "--", str(root)])
            run(studio + ["render", "modell.blend", "bilder"])
            run(studio + ["render", "anderes.blend", "fremd", "--end", "1"])
            run(studio + ["views", "modell.blend", "kamera", "--camera", "Camera"])
            run(acceptance + ["rundblick", "modell.blend", "Collection", "rundum", "--anzahl", "4"])
            self.assertTrue((root / "rundum/Rundblick.jpg").is_file())
            run(acceptance + ["rendersatz", "rundum/render-set.json", "rundum-erneut"])
            first = {"name": "Hauptfassung", "render": "bilder/frame-000001.png",
                     "required_parts": ["Cube"], "excluded_parts": ["Alt", "Verdeckt", "Instanzteil"]}
            second = {"name": "Variante", "render": "bilder/frame-000002.png", "required_parts": ["Alt"]}

            worker = [sys.executable, str(SCRIPTS / "renderauftrag.py")]
            run(worker + ["neu", "modell.blend", "job", "--von", "1", "--bis", "2"])
            run(worker + ["arbeiter", "job"])
            job_model = dict(model="job/szene.blend", views=[
                {**view, "camera": "Camera", "render": "job/" + view["render"]} for view in (first, second)])
            (root / "job.json").write_text(json.dumps(job_model))
            run(acceptance + ["rendersatz", "job.json", "job-ok"])
            manifest = root / "job/bilder/frames.json"
            report = json.loads(manifest.read_text())
            self.assertEqual([r["camera"] for r in report["bildbelege"]], ["Camera", "Camera"])
            (root / "schnitt.json").write_text(json.dumps(dict(fps=report["fps"], shots=[dict(frames="job/bilder")])))
            run(studio + ["cut", "schnitt.json", "worker.mp4"])
            legacy = {**report, "bildbelege": [
                {"frame": r["frame"], "sha256": r["sha256"]} for r in report["bildbelege"]]}
            manifest.write_text(json.dumps(legacy))
            run(studio + ["cut", "schnitt.json", "legacy.mp4"])
            manifest.write_text(json.dumps(report))
            (root / "kamera-falsch.json").write_text(json.dumps({**job_model, "views": [
                {**job_model["views"][0], "camera": "Other Camera"}]}))
            run(acceptance + ["rendersatz", "kamera-falsch.json", "abgelehnt"], "Render camera")
            (root / "job/bilder/frame-000001.png").write_bytes((root / "job/bilder/frame-000002.png").read_bytes())
            run(studio + ["cut", "schnitt.json", "wrong.mp4"], "no longer matches")
            run(worker + ["ersetzen", "job", "--von", "1", "--bis", "1"])
            self.assertFalse(manifest.exists())
            run(worker + ["arbeiter", "job"])
            run(acceptance + ["rendersatz", "job.json", "job-erneut"])

            points = [dict(name=str(i), xyz=[x, y, 0], px=[23.5 + 5*x, 23.5 - 5*y],
                           role="fit" if i < 4 else "check")
                      for i, (x, y) in enumerate([(-1,-1), (-1,1), (1,-1), (1,1), (0,0)])]
            (root / "punkte.json").write_text(json.dumps(dict(points=points)))
            run([sys.executable, str(SCRIPTS / "fotokamera.py"), "modell.blend", first["render"],
                 "punkte.json", "--brennweite-px", "50", "--ausgabe", "foto"])
            registered = {**first, "photo": first["render"], "render": "foto/modell.png",
                          "camera": "foto/camera.json", "maximum_rms_px": 1, "observations": []}
            (root / "register.json").write_text(json.dumps(dict(model="modell.blend",
                required=[first["name"]], views=[registered])))
            run(acceptance + ["ansichten", "register.json", "vergleich.json", "--verbindlich"])

            def check(views, destination, *errors):
                (root / "auftrag.json").write_text(json.dumps(dict(model="modell.blend", views=views)))
                run(acceptance + ["rendersatz", "auftrag.json", destination, "--tafel"], *errors)

            check([first, second, {**first, "name": "Kamera", "render": "kamera/ansicht-01.png"}], "ok")
            self.assertTrue((root / "ok/Tafel.jpg").is_file())
            run(acceptance + ["rendersatz", "ok/render-set.json", "erneut"])
            check([first, {**second, "excluded_parts": ["Alt"], "required_parts": []}], "abgelehnt",
                  "frame-000002.png", "Alt")
            check([{**first, "required_parts": ["Verdeckt"]}], "abgelehnt", "frame-000001.png", "Verdeckt")
            check([first, {**second, "render": "fremd/frame-000001.png"}], "abgelehnt",
                  "frame-000001.png", "Model file")
            (root / first["render"]).write_bytes((root / second["render"]).read_bytes())
            check([first], "abgelehnt", "frame-000001.png", "Image checksum")
            # Mixing an image together with its authentic row into another report must also fail.
            (root / first["render"]).write_bytes((root / "fremd/frame-000001.png").read_bytes())
            report = json.loads((root / "bilder/frames.json").read_text())
            foreign = json.loads((root / "fremd/frames.json").read_text())
            report["bildbelege"][0] = foreign["bildbelege"][0]
            (root / "bilder/frames.json").write_text(json.dumps(report))
            check([first, second], "abgelehnt", "frame-000001.png", "model revision")


if __name__ == "__main__":
    if "--" in sys.argv:
        fixture(Path(sys.argv[-1]))
    else:
        unittest.main()
