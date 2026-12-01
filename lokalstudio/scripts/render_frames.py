"""Run inside a headless Blender process started by studio.py."""
import argparse
import hashlib
import json
import struct
import sys
import time
from statistics import median
from pathlib import Path

import bpy


parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path)
parser.add_argument("--start", type=int)
parser.add_argument("--end", type=int)
parser.add_argument("--scale", type=int)
parser.add_argument("--samples", type=int)
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
scene = bpy.context.scene
start = scene.frame_start if args.start is None else args.start
end = scene.frame_end if args.end is None else args.end
if start > end or not scene.camera:
    parser.error("Kamera und gültigen Bildbereich prüfen")
if args.scale is not None:
    scene.render.resolution_percentage = args.scale
if args.samples is not None:
    if scene.render.engine != "CYCLES":
        parser.error("--samples wird nur für Cycles unterstützt")
    scene.cycles.samples = args.samples
scene.render.image_settings.file_format = "PNG"
scene.render.use_file_extension = True
durations=[]
evidence=[]
for frame in range(start, end + 1):
    scene.frame_set(frame)
    scene.render.filepath = str(args.output / f"frame-{frame:06}.png")
    begin=time.perf_counter()
    bpy.ops.render.render(write_still=True)
    durations.append(time.perf_counter()-begin)
    with Path(scene.render.filepath).open("rb") as image:
        header = image.read(24)
        if header[:8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError("Renderausgabe ist kein PNG.")
        width, height = struct.unpack(">II", header[16:24])
        image.seek(0)
        checksum = hashlib.file_digest(image, "sha256").hexdigest()
    evidence.append(dict(frame=frame, sha256=checksum, qualitaet=dict(
        engine=scene.render.engine, skala=scene.render.resolution_percentage,
        samples=scene.cycles.samples if scene.render.engine=="CYCLES" else None,
        bildgroesse=[width,height],
        farbansicht=scene.view_settings.view_transform, look=scene.view_settings.look,
        belichtung=scene.view_settings.exposure, gamma=scene.view_settings.gamma)))
manifest = {
    "source": bpy.data.filepath,
    "start": start, "end": end, "fps": scene.render.fps / scene.render.fps_base,
    "engine": scene.render.engine, "scale": scene.render.resolution_percentage,
    "blender": bpy.app.version_string,
    "frame_seconds": durations, "median_seconds": median(durations), "total_render_seconds": sum(durations),
    "bildbelege": evidence,
}
(args.output / "frames.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
