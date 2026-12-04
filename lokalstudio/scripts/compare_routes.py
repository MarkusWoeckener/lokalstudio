"""Compare two gameplay captures at the reported frame and throughout the movement."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import tempfile

from PIL import Image
from studio import digest, ffmpeg, new_path


def read_capture(folder):
    data = json.loads((folder / "capture.json").read_text("utf8"))
    frames = data["frames"]
    if len(frames) != 1 + sum(leg["frames"] for leg in data["route"]["legs"]):
        raise ValueError(f"Incomplete replay in {folder}.")
    for i, row in enumerate(frames):
        expected = f"frame-{i:05}.png"
        if (row["frame"] != i or row["image"] != expected or
                not row["camera"].startswith(data["route"]["map"] + ".") or
                digest(folder / expected) != row["sha256"]):
            raise ValueError(f"Frame {i} differs from the recorded gameplay capture in {folder}.")
    start = 0
    for leg in data["route"]["legs"]:
        end = start + leg["frames"]
        if any(leg["move"]) and all(math.dist(frames[start]["position"], f["position"]) < 0.0001
                                    for f in frames[start+1:end+1]):
            raise ValueError(f"No player movement recorded in frames {start}–{end} of {folder}.")
        start = end
    return data


def compare(before, after, output, frame):
    left, right = (read_capture(folder) for folder in (before, after))
    if left["route"] != right["route"] or left["size"] != right["size"]:
        raise ValueError("The route or viewport size differs between captures.")
    if not 0 <= frame < len(left["frames"]):
        raise ValueError("Select the previously failing frame within the recorded sequence.")
    for a, b in zip(left["frames"], right["frames"]):
        angle = max(abs((x - y + 180) % 360 - 180) for x, y in zip(a["rotation"], b["rotation"]))
        rays_match = all(math.dist(x["origin"], y["origin"]) <= 1 and
                         math.dist(x["direction"], y["direction"]) <= 2 * math.sin(math.radians(0.05))
                         for x, y in zip(a["viewport_rays"], b["viewport_rays"], strict=True))
        if (max(math.dist(a[k], b[k]) for k in ("position", "camera_position")) > 1 or
                angle > 0.1 or abs(a["fov"] - b["fov"]) > 0.1 or not rays_match):
            raise ValueError(f"Gameplay viewpoint differs at frame {a['frame']}. Inspect the two captures.")
    target = new_path(output)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        dest = Path(tmp) / "comparison"
        dest.mkdir()
        write_comparison(before, after, left, right, dest, frame)
        dest.rename(target)
    print(target)


def write_comparison(before, after, left, right, dest, frame):
    width, height = left["size"]
    pair = Image.new("RGB", (width * 2, height))
    inputs = []
    for i, folder in enumerate((before, after)):
        with Image.open(folder / left["frames"][frame]["image"]) as image:
            pair.paste(image, (width*i, 0))
        inputs.extend(["-framerate", str(left["route"]["fps"]), "-i", str(folder / "frame-%05d.png")])
    checkpoint = dest / f"checkpoint-{frame:05}.png"
    pair.save(checkpoint)
    subprocess.run([ffmpeg(), "-loglevel", "error", "-nostdin", *inputs, "-filter_complex",
                    "hstack,pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-frames:v", str(len(left["frames"])), str(dest / "comparison.mp4")], check=True)
    record = dict(frame=frame, fps=left["route"]["fps"], frames=len(left["frames"]),
                  checkpoint_sha256=digest(checkpoint), clip_sha256=digest(dest / "comparison.mp4"), sides=[])
    for data, folder in ((left, before), (right, after)):
        record["sides"].append(dict(revision=data["revision"], map_sha256=data["map_sha256"],
                                    capture_sha256=digest(folder / "capture.json"), checkpoint=data["frames"][frame]))
    (dest / "comparison.json").write_text(json.dumps(record, indent=2), "utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("output")
    parser.add_argument("--frame", type=int, required=True)
    args = parser.parse_args()
    compare(args.before, args.after, args.output, args.frame)
