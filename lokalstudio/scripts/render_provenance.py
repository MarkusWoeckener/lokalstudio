"""Bind a Blender still to the loaded model and the geometry enabled for this render."""
import hashlib
from pathlib import Path
from statistics import median
import time

from render_device import RenderDevice


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def sequence_report(source, frames, fps, blender_version):
    times = [frame["render_seconds"] for frame in frames]
    quality = frames[-1]["qualitaet"]
    # Frames rendered by earlier versions have no device. Cycles used the processor then.
    devices = [frame["device"] for frame in frames if frame.get("device")]
    devices = [device for index, device in enumerate(devices) if device not in devices[:index]]
    return dict(source=str(source), source_sha256=frames[0]["source_sha256"],
                start=frames[0]["frame"], end=frames[-1]["frame"], fps=fps,
                engine=quality["engine"], scale=quality["skala"], blender=blender_version, devices=devices,
                frame_seconds=times, median_seconds=median(times),
                total_render_seconds=sum(times), bildbelege=frames)


class RenderProof:
    def __init__(self, images=1):
        import bpy

        model = Path(bpy.data.filepath).resolve(strict=True)
        self.source = {"source": str(model), "source_sha256": sha256(model)}
        self.device = RenderDevice(images)

    def still(self, scene):
        import bpy

        parts = set()
        captured = False

        def capture(render_scene, graph):
            nonlocal captured
            if graph.mode != "RENDER" or render_scene.name != scene.name or not graph.view_layer.use:
                return
            for instance in graph.object_instances:
                obj = instance.object
                if not instance.show_self or obj.type not in {
                    "MESH", "CURVE", "SURFACE", "META", "FONT", "VOLUME", "POINTCLOUD", "CURVES", "GREASEPENCIL"
                }:
                    continue
                if scene.render.engine == "CYCLES" and (
                    not obj.visible_camera or (instance.parent and not instance.parent.visible_camera)
                ):
                    continue
                parts.add(obj.original.name_full)
            captured = True

        bpy.app.handlers.frame_change_post.append(capture)
        try:
            start = time.perf_counter()
            self.device.render(scene)
            seconds = time.perf_counter() - start
        finally:
            bpy.app.handlers.frame_change_post.remove(capture)
        image = Path(scene.render.filepath)
        return dict(file=image.name, sha256=sha256(image), source_sha256=self.source["source_sha256"],
                    frame=scene.frame_current, render_seconds=seconds, device=self.device.report,
                    camera=scene.camera.name, active_parts=sorted(parts) if captured else None)
