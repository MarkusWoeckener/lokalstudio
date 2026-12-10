"""Find continuous, visually similar passages in a reference film and your own film."""

from cli_help import ArgumentParser
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from studio import digest, ffmpeg, new_path


def frames(path, rate):
    # Compare normalized image coordinates. Added padding would turn a blank frame into an edge.
    filt = f"fps={rate},scale=24:16"
    command = [
        ffmpeg(),
        "-nostdin",
        "-v",
        "error",
        "-i",
        str(path),
        "-map",
        "0:v:0",
        "-an",
        "-vf",
        filt,
        "-pix_fmt",
        "rgb24",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    proc = subprocess.run(command, capture_output=True)
    if proc.returncode:
        raise ValueError(proc.stderr.decode("utf8", "replace")[-1200:])
    return np.frombuffer(proc.stdout, np.uint8).reshape(-1, 16, 24, 3).astype("float32") / 255


def compare(ref, film, supported, rate, count, tolerance):
    # Block averages provide a lower bound to fine RMS (Jensen's inequality).
    # All nearby coarse candidates are then checked on the actual RGB raster.
    coarse = ref.reshape(-1, 4, 4, 6, 4, 3).mean(axis=(2, 4)).reshape(len(ref), 72)
    query = film.reshape(-1, 4, 4, 6, 4, 3).mean(axis=(2, 4)).reshape(len(film), 72)
    index = cKDTree(coarse)
    active = {}
    spans = []

    def finish(shift, start, end, worst):
        if end - start < count:
            return
        spans.append(
            dict(
                eigene_sekunden=[start / rate, end / rate],
                referenz_sekunden=[(start + shift) / rate, (end + shift) / rate],
                dauer_s=(end - start) / rate,
                max_rgb_rms=worst,
            )
        )

    for i, frame in enumerate(film):
        next_run = {}
        # A flat field carries too little detail to support a visual correspondence.
        if supported[1][i]:
            for j in index.query_ball_point(query[i], tolerance * math.sqrt(72) + 1e-6):
                if not supported[0][j]:
                    continue
                err = float(np.sqrt(np.mean((frame - ref[j]) ** 2)))
                if err <= tolerance:
                    shift = j - i
                    start, worst = active.get(shift, (i, 0))
                    next_run[shift] = (start, max(worst, err))
        for shift in active.keys() - next_run.keys():
            start, worst = active[shift]
            finish(shift, start, i, worst)
        active = next_run
    for shift, (start, worst) in active.items():
        finish(shift, start, len(film), worst)
    # Static shots can match at many offsets. Prefer longest and then best-aligned matches.
    unique = []
    for s in sorted(spans, key=lambda v: (-v["dauer_s"], v["max_rgb_rms"], v["referenz_sekunden"])):
        lo, hi = s["eigene_sekunden"]
        if not any(x["eigene_sekunden"][0] <= lo and x["eigene_sekunden"][1] >= hi for x in unique):
            unique.append(s)
    return sorted(unique, key=lambda v: v["eigene_sekunden"])


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("referenz", metavar="reference", type=Path)
    p.add_argument("film", type=Path)
    p.add_argument("bericht", metavar="report")
    p.add_argument("--beat", "--takt", dest="takt", type=int, default=4, help="Frame samples per second")
    p.add_argument("--min-seconds", "--min-sekunden", dest="min_sekunden", type=float, default=1)
    p.add_argument("--max-rms", type=float, default=0.06, help="Maximum RGB RMS deviation from 0 to 1")
    a = p.parse_args()
    if not (
        1 <= a.takt <= 24 and math.isfinite(a.min_sekunden) and a.min_sekunden > 0 and 0 <= a.max_rms <= 1
    ):
        p.error("Specify 1 to 24 samples per second, a positive duration and an RMS threshold from 0 to 1.")
    count = max(2, math.ceil(a.min_sekunden * a.takt))
    target = new_path(a.bericht)
    ref, film = (frames(path, a.takt) for path in (a.referenz, a.film))
    sufficient = min(len(ref), len(film)) >= count
    supported = [f.std(axis=(1, 2)).max(axis=1) >= 0.045 for f in (ref, film)]

    def has_run(mask):
        if len(mask) < count:
            return False
        seq = np.r_[False, mask, False]
        edges = np.where(seq[:-1] != seq[1:])[0].reshape(-1, 2)
        return bool(len(edges) and np.max(edges[:, 1] - edges[:, 0]) >= count)

    measurable = sufficient and all(has_run(mask) for mask in supported)
    spans = compare(ref, film, supported, a.takt, count, a.max_rms) if measurable else []
    status = (
        "Bildpassage ähnlich"
        if spans
        else ("kein Treffer" if measurable else "zu wenig auswertbares Bildmaterial")
    )
    data = dict(
        status=status,
        finding=f"Matching passages: {len(spans)}." if measurable else "Insufficient footage for comparison.",
        referenz_sha256=digest(a.referenz),
        film_sha256=digest(a.film),
        takt=a.takt,
        min_bilder=count,
        max_rgb_rms=a.max_rms,
        vergleichsraster=[24, 16],
        passagen=spans,
    )
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp) / "comparison.json"
        staged.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
        staged.rename(target)
    print(data["finding"])
    return 2 if spans or not measurable else 0


if __name__ == "__main__":
    raise SystemExit(main())
