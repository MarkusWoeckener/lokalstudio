"""Bereitet gewählte Originalframes mit ihren tatsächlichen Präsentationszeiten für eine Blindprüfung auf."""

import math
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageStat, ImageChops
from abnahme import visible_rgb
from studio import ffmpeg


def filmstreifen(path, frames, region):
    if (
        not isinstance(frames, list)
        or not 2 <= len(frames) <= 8
        or any(type(i) is not int or i < 0 for i in frames)
    ):
        raise ValueError("Für eine Filmprüfung zwei bis acht nichtnegative Frameindizes angeben.")
    if frames != sorted(set(frames)):
        raise ValueError("Frameindizes müssen eindeutig und chronologisch sein.")
    if len(region) != 4 or not all(math.isfinite(v) for v in region):
        raise ValueError("Filmregion als x,y,Breite,Höhe in Bildanteilen angeben.")
    x, y, w, h = region
    if min(x, y) < 0 or min(w, h) <= 0 or max(x + w, y + h) > 1.000001:
        raise ValueError("Filmregion liegt außerhalb des Bildes.")
    expr = "+".join(f"eq(n\\,{i})" for i in frames)
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        p = subprocess.run(
            [
                ffmpeg(),
                "-nostdin",
                "-hide_banner",
                "-nostats",
                "-i",
                str(path),
                "-map",
                "0:v:0",
                "-vf",
                f"select={expr},showinfo",
                "-fps_mode",
                "passthrough",
                "-frames:v",
                str(len(frames)),
                str(folder / "%03d.png"),
            ],
            capture_output=True,
            encoding="utf8",
            errors="replace",
        )
        if p.returncode:
            raise ValueError("Videobilder konnten nicht dekodiert werden: " + p.stderr[-800:])
        stamps = [
            float(t)
            for t in re.findall(
                r"Parsed_showinfo_[^\n]+?\bn:\s*\d+[^\n]*?pts_time:\s*([-+.\deE]+)", p.stderr
            )
        ]
        files = sorted(folder.glob("*.png"))
        if len(files) != len(frames) or len(stamps) != len(files):
            raise ValueError(
                "Die angeforderte Bildfolge liegt außerhalb des Films oder hat keine lesbaren Zeitstempel."
            )
        thumbs = []
        for file in files:
            with Image.open(file) as img:
                iw, ih = img.size
                bounds = (round(x * iw), round(y * ih), round((x + w) * iw), round((y + h) * ih))
                if bounds[0] >= bounds[2] or bounds[1] >= bounds[3]:
                    raise ValueError("Filmregion umfasst keinen Bildpunkt.")
                crop = visible_rgb(img).crop(bounds)
                crop.thumbnail((320, 210))
                thumbs.append(crop)
    columns = 2
    tw, th = max(im.width for im in thumbs), max(im.height for im in thumbs)
    sheet = Image.new("RGB", (columns * tw, ((len(thumbs) + 1) // 2) * (th + 25)), "#181818")
    draw = ImageDraw.Draw(sheet)
    for i, (thumb, frame, pts) in enumerate(zip(thumbs, frames, stamps)):
        left, top = (i % columns) * tw, (i // columns) * (th + 25)
        sheet.paste(thumb, (left, top))
        draw.text((left + 3, top + th + 3), f"#{frame}   {pts:.3f} s", fill="white")
    evidence = []
    for i, (frame, pts, thumb) in enumerate(zip(frames, stamps, thumbs)):
        delta = None
        if i and thumb.size == thumbs[i - 1].size:
            delta = sum(ImageStat.Stat(ImageChops.difference(thumb, thumbs[i - 1])).mean) / 3
        evidence.append(
            {
                "frame": frame,
                "zeit_s": pts,
                "grauwert": round(ImageStat.Stat(thumb.convert("L")).mean[0], 2),
                "rgb_aenderung": None if delta is None else round(delta, 2),
            }
        )
    return sheet, evidence
