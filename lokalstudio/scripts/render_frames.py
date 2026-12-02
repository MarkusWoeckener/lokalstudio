"""Run inside a headless Blender process started by studio.py."""
import argparse
import json
import struct
import sys
from statistics import median
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from renderherkunft import RenderProof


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
proof = RenderProof()
for frame in range(start, end + 1):
    scene.frame_set(frame)
    scene.render.filepath = str(args.output / f"frame-{frame:06}.png")
    record = proof.still(scene)
    durations.append(record["render_seconds"])
    with Path(scene.render.filepath).open("rb") as image:
        header = image.read(24)
        if header[:8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError("Renderausgabe ist kein PNG.")
        width, height = struct.unpack(">II", header[16:24])
    record["qualitaet"] = dict(
        engine=scene.render.engine, skala=scene.render.resolution_percentage,
        samples=scene.cycles.samples if scene.render.engine=="CYCLES" else None,
        bildgroesse=[width,height],
        farbansicht=scene.view_settings.view_transform, look=scene.view_settings.look,
        belichtung=scene.view_settings.exposure, gamma=scene.view_settings.gamma)
    evidence.append(record)
manifest = {
    **proof.source,
    "start": start, "end": end, "fps": scene.render.fps / scene.render.fps_base,
    "engine": scene.render.engine, "scale": scene.render.resolution_percentage,
    "blender": bpy.app.version_string,
    "frame_seconds": durations, "median_seconds": median(durations), "total_render_seconds": sum(durations),
    "bildbelege": evidence,
}
(args.output / "frames.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
